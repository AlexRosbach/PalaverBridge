"""Offline check of the actual stdio handshake with an isolated fake HTTP target."""
import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import tempfile
import threading

from mcp import ClientSession, StdioServerParameters, stdio_client

SECRET = "demo" * 10
CALLS = []


class Bridge(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        CALLS.append(self.path)
        assert self.path == "/api/ask"
        assert self.headers["Authorization"] == f"Bearer {SECRET}"
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert data == {"target": "haru", "text": data["text"]}
        question = data["text"]
        self.send_response({"besetzt": 409, "redirect": 307}.get(question, 200))
        if question == "redirect":
            self.send_header("Location", "/secret")
        self.end_headers()
        result = {"error": {"message": SECRET}} if question == "besetzt" else {"answer": "Hörtest"}
        self.wfile.write(json.dumps(result).encode())


async def main():
    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Bridge) as srv:
        script = Path(temp, "haru_mcp.py")
        src = Path(__file__).with_name(script.name).read_text(encoding="utf-8")
        script.write_text(src.replace("127.0.0.1:8891", f"127.0.0.1:{srv.server_port}"),
                          encoding="utf-8")
        script.with_name("haru.key").write_text(SECRET, encoding="ascii")
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        params = StdioServerParameters(command=sys.executable, args=["-I", "-B", str(script)])
        async with stdio_client(params) as io, ClientSession(*io) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            assert len(tools) == 1 and tools[0].name == "ask_haru"
            assert set(tools[0].inputSchema["properties"]) == {"question"}
            for question, expected in [("Wie geht’s?", "Hörtest"), ("A" * 400, "Hörtest"),
                                       ("", ""), (" ", ""), ("B" * 401, ""),
                                       ("besetzt", "409"), ("redirect", "307")]:
                response = await client.call_tool("ask_haru", {"question": question})
                assert response.isError == (expected != "Hörtest")
                assert expected in response.content[0].text
                assert SECRET not in str(response)
            assert CALLS == ["/api/ask"] * 4
        srv.shutdown()
        print("OK: MCP stdio, schema, auth, limits, HTTP errors, no redirects")


if __name__ == "__main__":
    asyncio.run(main())

"""API tokens from the console, and what OpenAI clients may expect from Haru."""
import asyncio
import json
import unittest
from pathlib import Path
from unittest import mock

import test_bridge as t
from aiohttp import WSMsgType
from aiohttp.test_utils import TestClient, TestServer

from app import TOKENS, make_app
from services import Config, Problem
from tokens import ACCESS, MAX_TOKENS, Tokens

QUESTION = [{"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "What is the capital of France?"}]
TOOLS = [{"type": "function", "function": {"name": "test_function", "parameters": {"type": "object", "properties": {}}}}]


class TokenTest(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = t.TestBridge.asyncTearDown
    haru = t.TestBridge.haru
    models = t.TestBridge.models
    health = t.TestBridge.health
    stt = t.TestBridge.stt
    tts = t.TestBridge.tts
    agent = t.TestBridge.agent

    async def asyncSetUp(self):
        await t.TestBridge.asyncSetUp(self)
        r = await self.client.post("/api/setup", json={"password": "ein gutes Passwort"})
        self.assertEqual(r.status, 200)

    @property
    def file(self):
        return Path(self.env["SETTINGS_PATH"]).with_name("tokens.json")

    async def create(self, name="Hermes", access=("haru", "audio"), status=201, **options):
        r = await self.client.post("/api/tokens", json={"name": name, "access": list(access)}, **options)
        self.assertEqual(r.status, status, await r.text())
        return await r.json()

    async def list(self):
        return (await (await self.client.get("/api/tokens")).json())["tokens"]

    async def get(self, path, token):
        return await self.client.get(path, headers={"Authorization": "Bearer " + token})

    async def chat(self, token, **data):
        return await self.client.post("/v1/chat/completions", headers={"Authorization": "Bearer " + token},
                                      json={"model": "haru-4b", "messages": QUESTION, **data})

    async def test_lifecycle(self):
        made = await self.create()
        token = made["token"]
        self.assertTrue(token.startswith("pb_"))
        self.assertNotIn(token, self.file.read_text())
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)
        listed = await self.list()
        self.assertEqual([item["name"] for item in listed], ["Hermes"])
        self.assertEqual(listed[0]["last_used"], 0)
        self.assertFalse({"token", "hash"} & set(listed[0]))
        r = await self.get("/v1/models", token)
        self.assertEqual([m["id"] for m in (await r.json())["data"]], ["haru-4b", "whisper-1", "piper"])
        self.assertGreater((await self.list())[0]["last_used"], 0)
        # A restart keeps the token.
        other = TestClient(TestServer(make_app(Config(self.env))))
        await other.start_server()
        self.addAsyncCleanup(other.close)
        self.assertEqual((await other.get("/v1/models", headers={"Authorization": "Bearer " + token})).status, 200)
        self.assertEqual((await self.client.delete("/api/tokens/" + made["id"])).status, 200)
        self.assertEqual((await self.client.delete("/api/tokens/" + made["id"])).status, 404)
        self.assertEqual((await self.get("/v1/models", token)).status, 401)

    async def test_only_the_console_manages_tokens(self):
        token, unknown = (await self.create(access=list(ACCESS)))["token"], "pb_" + "x" * 43
        for key in (token, t.TOKENS["UI_API_KEY"], t.TOKENS["ADMIN_API_KEY"], unknown):
            status = 401 if key == unknown else 403
            for path in ("/api/tokens", "/admin/settings") if key != t.TOKENS["ADMIN_API_KEY"] else ("/api/tokens",):
                self.assertEqual((await self.get(path, key)).status, status, path)
            await self.create("Other", status=status, headers={"Authorization": "Bearer " + key})
        self.client.session.cookie_jar.clear()
        await self.create("Other", status=401)

    async def test_access_is_limited(self):
        token = (await self.create(access=["hermes"]))["token"]
        self.assertEqual((await self.chat(token)).status, 403)
        self.assertEqual((await self.chat(token, model="hermes")).status, 200)
        r = await self.client.post("/v1/audio/speech", json={"input": "Test"}, headers={"Authorization": "Bearer " + token})
        self.assertEqual(r.status, 403)

    async def test_invalid_input(self):
        await self.create()
        for name, access, status in (("", ["haru"], 400), ("x" * 61, ["haru"], 400), ("a\x00b", ["haru"], 400), ("A", [], 400),
                                     ("A", ["admin"], 400), ("A", ["ui"], 400), (" hermes ", ["haru"], 409)):
            with self.subTest(name=name, access=access):
                await self.create(name, access, status)
        store = self.client.app[TOKENS]
        for number in range(MAX_TOKENS - 1):
            store.create(f"Program {number}", ["haru"])
        await self.create("One more", status=409)

    async def test_storage_problems(self):
        token = (await self.create())["token"]
        # A failed write changes nothing, and noting the last use is never worth an error.
        with mock.patch("tokens.write_json", side_effect=OSError):
            await self.create("OpenClaw", status=503)
            self.assertEqual((await self.get("/v1/models", token)).status, 200)
        self.assertEqual(len(await self.list()), 1)
        self.file.write_text("[{")
        store = Tokens(self.env["SETTINGS_PATH"])
        self.assertFalse(store.scopes(token))
        with self.assertRaises(Problem):
            store.create("OpenClaw", ["haru"])
        self.assertEqual(self.file.read_text(), "[{")

    async def test_revoking_ends_the_call(self):
        made = await self.create()
        ws = await self.client.ws_connect("/v1/realtime?model=haru-4b", headers={"Authorization": "Bearer " + made["token"]})
        self.assertEqual((await ws.receive_json())["type"], "session.created")
        await ws.send_json({"type": "session.update", "session": {}})
        self.assertEqual((await ws.receive_json())["type"], "session.updated")
        self.assertEqual((await self.client.delete("/api/tokens/" + made["id"])).status, 200)
        async with asyncio.timeout(10):
            async for message in ws:
                self.assertEqual(message.type, WSMsgType.TEXT)
        self.assertTrue(ws.closed)

    async def test_haru_accepts_offered_tools(self):
        """Home Assistant checks every model with a tool definition, plain and streamed."""
        token = (await self.create("Home Assistant", ["haru"]))["token"]
        r = await self.chat(token, tools=TOOLS, max_tokens=3)
        self.assertEqual(r.status, 200, await r.text())
        choice = (await r.json())["choices"][0]
        self.assertEqual(choice["finish_reason"], "stop")
        self.assertEqual(choice["message"], {"role": "assistant", "content": "Guten Morgen!"})
        self.received.clear()
        r = await self.chat(token, tools=TOOLS, tool_choice="auto", stream=True)
        lines = [line[6:] for line in (await r.text()).split("\n\n") if line]
        self.assertEqual(lines[-1], "[DONE]")
        self.assertEqual(json.loads(lines[0])["choices"][0]["delta"]["content"], "Guten Morgen!")
        for forced in ({"tool_choice": "required"}, {"tool_choice": {"type": "function", "function": {"name": "x"}}},
                       {"response_format": {"type": "json_schema"}}):
            self.assertEqual((await self.chat(token, tools=TOOLS, **forced)).status, 400)

    async def test_realtime_without_session_update(self):
        token = (await self.create())["token"]
        async with self.client.ws_connect("/v1/realtime?model=haru-4b", headers={"Authorization": "Bearer " + token}) as ws:
            self.assertEqual((await ws.receive_json())["type"], "session.created")
            sound = t.base64.b64encode(t.TONE).decode()
            await ws.send_json({"type": "input_audio_buffer.append", "audio": sound})
            async with asyncio.timeout(10):
                self.assertEqual((await ws.receive_json())["type"], "response.created")
        self.assertEqual(self.received[0], t.TONE)

    async def test_backlog_is_kept_and_caught_up(self):
        """Audio from before Haru was ready is neither lost nor a reason to hang up."""
        token = (await self.create())["token"]
        self.silent = True
        sound = t.base64.b64encode(t.TONE * 5).decode()
        async with self.client.ws_connect("/v1/realtime?model=haru-4b", headers={"Authorization": "Bearer " + token}) as ws:
            for _ in range(6):
                await ws.send_json({"type": "input_audio_buffer.append", "audio": sound})
            started = asyncio.get_running_loop().time()
            async with asyncio.timeout(10):
                while len(self.received) < 30:  # noqa: ASYNC110
                    await asyncio.sleep(.02)
            # 30 frames are four seconds of audio.
            self.assertLess(asyncio.get_running_loop().time() - started, 3.2)
            self.assertEqual(self.received[:30], [t.TONE] * 30)
            for _ in range(20):
                await ws.send_json({"type": "input_audio_buffer.append", "audio": sound})
            async with asyncio.timeout(10):
                while (event := await ws.receive_json())["type"] != "error":
                    pass
        self.assertIn("zu schnell", event["error"]["message"])


if __name__ == "__main__":
    unittest.main()

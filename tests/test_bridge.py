"""Integration checks with real HTTP/WS sockets and deterministic local service doubles."""
import asyncio
import base64
import json
import math
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from aiohttp import FormData, WSMsgType, WSServerHandshakeError, web
from aiohttp.test_utils import TestClient, TestServer

from app import ASSETS, MAX_PENDING, make_app
from realtime import FRAME
from services import SCOPE, Config, Problem, to_pcm, wav_bytes

TOKENS = {k: "test_" + k + "X" * 32 for k in SCOPE}
UI, BRIDGE, AUDIO = ("UI_API_KEY", "BRIDGE_API_KEY", "AUDIO_API_KEY")
SIDECAR = "local-voice-test-key-000000000000"
CHUNK = struct.pack("<960h", *(int(8000*math.sin(math.tau*400*i/24000)) for i in range(960)))
TONE = (CHUNK * 4)[:FRAME]


def auth(name=BRIDGE):
    return {"Authorization": "Bearer " + TOKENS[name]}


class ConfigTest(unittest.TestCase):
    def test_scopes(self):
        for bad in ("", "short", "abc" * 7, "überschreiten"*4):
            with self.assertRaises(ValueError):
                Config({BRIDGE: bad})
        with self.assertRaises(ValueError):
            Config({**TOKENS, UI: TOKENS[BRIDGE]})
        with self.assertRaises(ValueError):
            Config({**TOKENS, "HA_URL": "http://secret:token@wrong", "HA_TOKEN": "key"})

    def test_init(self):
        with tempfile.TemporaryDirectory() as work:
            for file in ("init.sh", ".env.example"):
                shutil.copyfile(Path(__file__).resolve().parents[1] / file, Path(work)/file)
            def run(*args):
                return subprocess.run(["sh", "init.sh", *args], cwd=work, capture_output=True, check=False)
            self.assertNotEqual(run("8.8.8.8").returncode, 0)
            proc = run("192.168.10.11", "--voice")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            file = Path(work)/".env"
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
            initial = file.read_text()
            values = dict(line.split("=", 1) for line in initial.splitlines() if line and not line.startswith("#"))
            cfg = Config(values)
            self.assertEqual(cfg.bind, "192.168.10.11")
            self.assertEqual(values["COMPOSE_PROFILES"], "voice")
            self.assertEqual(len(cfg.keys), len(TOKENS))
            self.assertNotEqual(run().returncode, 0)
            self.assertEqual(initial, file.read_text())

    def test_codec(self):
        self.assertEqual(to_pcm(wav_bytes(TONE)), TONE)
        with self.assertRaises(Problem):
            to_pcm(b"wrong")


class TestBridge(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.start = None
        self.received = []
        self.hung = asyncio.Event()
        self.api = []
        self.outputs = []
        self.stt_count = 0
        self.ha_fails = self.stt_fails = self.tts_fails = False
        self.silent = False
        app = web.Application()
        app.add_routes([web.get("/v1/dialogue", self.haru),
                        web.get("/v1/models", self.models), web.get("/health", self.health),
                        web.post("/v1/audio/transcriptions", self.stt), web.post("/v1/audio/speech", self.tts),
                        web.post("/api/conversation/process", self.agent),
                        web.post("/{system}/v1/chat/completions", self.agent)])
        self.peer = TestServer(app)
        await self.peer.start_server()
        base = str(self.peer.make_url("")).rstrip("/")
        self.env = {**TOKENS, "HARU_WS_URL": base.replace("http://", "ws://") + "/v1/dialogue",
                    "VOICE_URL": base + "/v1", "VOICE_TOKEN": SIDECAR,
                    "HERMES_BASE_URL": base + "/hermes/v1", "HERMES_API_KEY": "agent-only",
                    "OPENCLAW_BASE_URL": base + "/openclaw/v1", "OPENCLAW_API_KEY": "claw-only",
                    "HA_URL": base, "HA_TOKEN": "ha-only"}
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.env["SETTINGS_PATH"] = str(Path(self.directory.name) / "settings.json")
        self.client = TestClient(TestServer(make_app(Config(self.env))))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        await self.peer.close()

    async def haru(self, r):
        ws = web.WebSocketResponse()
        await ws.prepare(r)
        self.start = await ws.receive_json()
        await ws.send_json({"type": "started", "sample_rate": 24000, "frame_samples": 3200})
        await ws.send_bytes(bytes(FRAME))
        async for message in ws:
            if message.type == WSMsgType.TEXT:
                if json.loads(message.data)["type"] == "hang_up":
                    self.hung.set()
                    await ws.send_json({"type":"end"})
                    break
            else:
                self.received.append(message.data)
                if len(self.received) == 1 and not self.silent:
                    await ws.send_json({"type":"text", "text":"Guten Morgen!"})
                    await ws.send_bytes(TONE)
                else:
                    await ws.send_bytes(bytes(FRAME))
        return ws

    async def models(self, r):
        return web.json_response({"data":[{"id":"haru-4b"}]})

    async def health(self, r):
        return web.json_response({"status":"ok"})

    async def agent(self, r):
        d = await r.json()
        self.api.append((r.path, dict(r.headers), d))
        if d.get("stream"):
            return web.Response(text='data: {"choices":[{"index":0,"delta":{"content":"OK"}}]}\n\ndata: [DONE]\n\n',
                                content_type="text/event-stream")
        if r.path == "/api/conversation/process":
            return web.json_response({"conversation_id":"safe", "response":{
                "response_type":"action_done","data":{"failed":[{"id":"x"}] if self.ha_fails else []},
                "speech":{"plain":{"speech":"Das Licht ist an."}}}})
        return web.json_response({"choices":[{"message":{"content":"Hier ist die Antwort."}}]})

    async def stt(self, r):
        self.assertEqual(r.headers.get("Authorization"), "Bearer " + SIDECAR)
        payload = await r.post()
        self.assertGreater(len(payload["file"].file.read()), 44)
        self.stt_count += 1
        if self.stt_fails:
            raise web.HTTPServiceUnavailable()
        return web.json_response({"text": "Wie spät ist es?"})

    async def tts(self, r):
        self.assertEqual(r.headers.get("Authorization"), "Bearer " + SIDECAR)
        self.outputs.append((await r.json())["input"])
        if self.tts_fails:
            raise web.HTTPServiceUnavailable()
        return web.Response(body=wav_bytes(TONE), content_type="audio/wav")

    async def ws(self, target="haru-4b", key=BRIDGE, browser=False, claw=False):
        url = "/v1/realtime?" + ("duplex=1&autostart=0" if claw else "model=" + target)
        if browser:
            sock = await self.client.ws_connect(url, origin=str(self.client.make_url("/")).rstrip("/"))
            await sock.send_json({"type":"bridge.auth","key":TOKENS[UI]})
        else:
            sock = await self.client.ws_connect(url, headers=auth(key))
        self.assertEqual((await sock.receive_json(timeout=3))["type"], "session.created")
        session = {"audio":{"input":{"format":{"type":"audio/pcm","rate":24000},
                                      "turn_detection":{"create_response":browser}}},
                   "instructions":"Diesen Text niemals an den Sprachserver senden."}
        if claw:
            session = {"model":"haru-4b","turn_detection":None,"input_audio_format":"pcm16",
                       "audio":{"input":{"sample_rate_hz":24000},"output":{"format":{"type":"pcm16","rate":24000}}}}
        await sock.send_json({"type":"session.update","session":session})
        self.assertEqual((await sock.receive_json(timeout=3))["type"], "session.updated")
        return sock

    async def send_audio(self, sock):
        for pcm in [CHUNK] * 8 + [bytes(1920)] * 18:
            await sock.send_json({"type":"input_audio_buffer.append","audio":base64.b64encode(pcm).decode()})

    async def until(self, sock, kind):
        result = []
        while len(result) < 70:
            e = await sock.receive_json(timeout=4)
            result.append(e)
            if e["type"] == kind:
                return result
            self.assertNotEqual(e["type"], "error", e)
        self.fail("Fehlendes Ereignis " + kind)

    async def test_console(self):
        for path in ASSETS:
            with self.subTest(path=path):
                resp = await self.client.get(path)
                self.assertEqual(resp.status, 200)
                self.assertTrue(await resp.read())
                self.assertEqual(resp.headers["Cache-Control"], "no-cache")
                self.assertEqual(resp.headers["X-Content-Type-Options"], "nosniff")
                self.assertNotIn("unsafe", resp.headers["Content-Security-Policy"])
                if path.endswith(".js"):
                    self.assertEqual(resp.content_type, "text/javascript")
        resp = await self.client.get("/api/status", headers=auth(UI))
        data = await resp.json()
        self.assertTrue(data["haru"] and data["voice"])
        self.assertEqual(data["targets"], dict(hermes=True,openclaw=True,homeassistant=True))
        self.assertNotIn(TOKENS[UI], str(data))

    async def test_permissions(self):
        for key, path in [(None, "/api/status"), (BRIDGE, "/api/status"),(AUDIO,"/api/status")]:
            r = await self.client.get(path, headers=auth(key) if key else {})
            self.assertEqual(r.status, 403 if key else 401)
        for key in (BRIDGE, AUDIO, "HA_TARGET_KEY"):
            r = await self.client.post("/api/ask", headers=auth(key), json={"target":"hermes","text":"hallo"})
            self.assertEqual(r.status, 403)
        for uri in ("/v1/realtime?model=hermes","/v1/realtime?model=openclaw"):
            with self.assertRaises(WSServerHandshakeError) as err:
                await self.client.ws_connect(uri, headers=auth())
            self.assertEqual(err.exception.status,403)
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect("/v1/realtime", origin="https://invalid.example")
        self.assertFalse(self.api)

    async def test_json_errors(self):
        for method, path, status in (("GET", "/v1/unknown", 404), ("GET", "/static/app.py", 404),
                                     ("DELETE", "/v1/models", 405)):
            with self.subTest(path=path):
                r = await self.client.request(method, path)
                self.assertEqual(r.status, status)
                self.assertEqual((await r.json())["error"]["code"], "http_error")
                self.assertIn("Content-Security-Policy", r.headers)
        r = await self.client.post("/api/ask", headers={**auth(UI), "Content-Type": "application/json"}, data="{")
        self.assertEqual(r.status, 400)
        self.assertEqual((await r.json())["error"]["message"], "Ungültiges JSON")

    async def test_error_language(self):
        for header, text in (("en", "Access key missing or wrong"), ("en-GB,de;q=0.5", "Access key missing or wrong"),
                             ("de", "Zugriffsschlüssel fehlt oder ist falsch"),
                             ("*", "Zugriffsschlüssel fehlt oder ist falsch")):
            r = await self.client.get("/api/status", headers={"Accept-Language": header})
            self.assertEqual((await r.json())["error"]["message"], text)
        sock = await self.client.ws_connect("/v1/realtime?model=hermes&lang=en",
                                            origin=str(self.client.make_url("/")).rstrip("/"))
        await sock.send_json({"type": "bridge.auth", "key": "wrong"})
        self.assertEqual((await sock.receive_json(timeout=3))["error"]["message"], "Invalid UI key")
        await sock.close()

    async def test_unauthenticated_sockets_do_not_block(self):
        origin = str(self.client.make_url("/")).rstrip("/")
        idle = [await self.client.ws_connect("/v1/realtime?model=hermes", origin=origin) for _ in range(MAX_PENDING)]
        with self.assertRaises(WSServerHandshakeError) as err:
            await self.client.ws_connect("/v1/realtime?model=hermes", origin=origin)
        self.assertEqual(err.exception.status, 429)
        r = await self.client.put("/admin/settings", headers=auth("ADMIN_API_KEY"), json={"values": {"VAD_RMS": "431"}})
        self.assertEqual(r.status, 200)
        sock = await self.ws("openwebui")
        for item in (sock, *idle):
            await item.close()
        # The slots are free again after the anonymous sockets are gone.
        sock = await self.ws("hermes", browser=True)
        await sock.close()

    async def test_failed_transcription_keeps_the_call(self):
        sock = await self.ws("hermes", browser=True)
        self.stt_fails = True
        await self.send_audio(sock)
        failed = (await self.until(sock, "conversation.item.input_audio_transcription.failed"))[-1]
        self.assertIn("Spracherkennung", failed["error"]["message"])
        self.assertFalse(self.api)
        self.stt_fails = False
        await self.send_audio(sock)
        self.assertEqual((await self.until(sock, "response.done"))[-1]["response"]["status"], "completed")
        await sock.close()

    async def test_failed_answers_keep_the_call(self):
        sock = await self.ws("homeassistant", browser=True)
        for flag, label in (("ha_fails", "Home Assistant"), ("tts_fails", "Sprachausgabe")):
            setattr(self, flag, True)
            await self.send_audio(sock)
            stream = await self.until(sock, "response.done")
            response = stream[-1]["response"]
            self.assertEqual(response["status"], "failed")
            self.assertIn(label, response["status_details"]["error"]["message"])
            self.assertEqual(len([e for e in stream if e["type"] == "response.created"]), 1)
            setattr(self, flag, False)
        await self.send_audio(sock)
        self.assertEqual((await self.until(sock, "response.done"))[-1]["response"]["status"], "completed")
        # One request per spoken turn. A failure never triggers an automatic retry.
        self.assertEqual(len(self.api), 3)
        await sock.close()

    async def test_discarded_transcript_reopens_the_microphone(self):
        sock = await self.ws("openwebui")
        for _ in range(2):
            await self.send_audio(sock)
            done = (await self.until(sock, "conversation.item.input_audio_transcription.completed"))[-1]
            await sock.send_json({"type": "conversation.item.delete", "item_id": done["item_id"]})
            await self.until(sock, "conversation.item.deleted")
            # Wait for a round trip, the release follows the acknowledgement.
            await sock.send_json({"type": "input_audio_buffer.clear"})
            await self.until(sock, "input_audio_buffer.cleared")
        self.assertEqual(self.stt_count, 2)
        await sock.close()

    async def test_malformed_response_request(self):
        for response in ([1], {"metadata": "x"}):
            sock = await self.ws("openwebui")
            await sock.send_json({"type": "response.create", "response": response})
            event = await sock.receive_json(timeout=2)
            self.assertEqual((event["type"], event["error"]["code"]), ("error", "invalid_request"))
            await sock.close()

    async def test_haru(self):
        sock = await self.ws()
        await sock.send_json({"type":"conversation.item.create","item":{"type":"message","role":"system","content":[]}})
        await self.send_audio(sock)
        stream = await self.until(sock,"response.done")
        self.assertNotIn("instructions", self.start)
        self.assertEqual(self.start["max_seconds"],600)
        self.assertEqual(self.received[0],TONE)
        self.assertEqual(len([s for s in stream if s["type"]=="response.created"]),1)
        self.assertFalse(any("speech_started" in e["type"] for e in stream))
        first = next(m for m in stream if m["type"] == "response.output_audio.delta")
        self.assertEqual(base64.b64decode(first["delta"]), TONE)
        self.assertEqual(first["response_id"], stream[-1]["response"]["id"])
        self.assertFalse(self.api)
        self.assertEqual(self.stt_count,0)
        await sock.close()
        await asyncio.wait_for(self.hung.wait(),2)

    async def test_openclaw_talk(self):
        sock = await self.ws(claw=True)
        await self.send_audio(sock)
        stream = await self.until(sock,"response.output_audio_transcript.done")
        self.assertEqual(stream[-1]["transcript"],"Guten Morgen!")
        await sock.close()

    async def test_no_fake_audio(self):
        self.silent = True
        sock = await self.ws()
        await sock.send_json({"type":"input_audio_buffer.clear"})
        await self.until(sock,"input_audio_buffer.cleared")
        with self.assertRaises(asyncio.TimeoutError):
            await sock.receive(timeout=.65)
        self.assertGreater(len(self.received), 0)
        self.assertEqual(self.received[0], bytes(FRAME))
        await sock.close()

    async def test_exclusive_and_cancel(self):
        first = await self.ws()
        other = await self.client.ws_connect("/v1/realtime", headers=auth())
        await other.receive_json()
        await other.send_json({"type":"session.update","session":{}})
        error = await other.receive_json(timeout=2)
        self.assertEqual(error["error"]["code"], "conversation_in_progress")
        await other.close()
        await self.send_audio(first)
        response = await self.until(first,"response.created")
        await first.send_json({"type":"response.cancel","response_id":response[-1]["response"]["id"]})
        final = await self.until(first,"response.done")
        self.assertEqual(final[-1]["response"]["status"],"cancelled")
        await first.close()

    async def test_invalid_rate(self):
        sock = await self.ws()
        await sock.send_json({"type":"session.update","session":{"input_audio_format":"g711_ulaw"}})
        self.assertEqual((await sock.receive_json(timeout=2))["type"],"error")
        await sock.close()

    async def test_delegation(self):
        sock = await self.ws("openwebui")
        await self.send_audio(sock)
        tr = (await self.until(sock,"conversation.item.input_audio_transcription.completed"))[-1]
        await sock.send_json({"type":"response.create","response":{"metadata":{"input_item_id":tr["item_id"]}}})
        stream = await self.until(sock,"response.done")
        item = stream[-1]["response"]["output"][0]
        self.assertEqual(item["name"],"generate_chat_completion")
        self.assertEqual(json.loads(item["arguments"])["request"],"Wie spät ist es?")
        await sock.send_json({"type":"conversation.item.create","item":{
            "type":"function_call_output","call_id":item["call_id"],
            "output":json.dumps({"status":"completed","answer":"Guten Tag!"})}})
        await sock.send_json({"type":"response.create","response":{"metadata":{"call_id":item["call_id"]}}})
        await self.until(sock,"response.done")
        self.assertEqual(self.outputs,["Guten Tag!"])
        self.assertFalse(self.api)
        self.assertIsNone(self.start)
        await sock.close()

    async def test_agent_audio_browser(self):
        for target in ("hermes","openclaw","homeassistant"):
            sock = await self.ws(target, browser=True)
            await self.send_audio(sock)
            result = await self.until(sock,"response.done")
            self.assertIn("response.output_audio.delta",[r["type"] for r in result])
            await sock.close()
        self.assertEqual(self.api[0][1]["Authorization"],"Bearer agent-only")
        self.assertTrue(self.api[0][1]["X-Hermes-Session-Id"].startswith("voice-"))
        self.assertEqual(self.api[1][1]["Authorization"],"Bearer claw-only")
        self.assertEqual(self.api[1][2]["model"],"openclaw:main")
        self.assertEqual(self.api[2][1]["Authorization"],"Bearer ha-only")
        self.assertEqual(self.api[2][2]["agent_id"],"conversation.home_assistant")
        self.assertEqual(self.api[2][2]["language"],"de")
        self.assertEqual(self.outputs[-1],"Das Licht ist an.")
        self.assertIsNone(self.start)

    async def test_ha_errors_and_sessions(self):
        sock = await self.ws("homeassistant",browser=True)
        for _ in range(2):
            await self.send_audio(sock)
            await self.until(sock,"response.done")
        await sock.close()
        self.assertNotIn("conversation_id",self.api[0][2])
        self.assertEqual(self.api[1][2]["conversation_id"],"safe")
        self.ha_fails = True
        resp = await self.client.post("/api/ask", headers=auth("HA_TARGET_KEY"),
                                    json={"target":"homeassistant","text":"Ist die Lampe an?"})
        self.assertEqual(resp.status,502)
        self.assertEqual(len(self.api),3)

    async def test_agent_http(self):
        for target, key in [("hermes","HERMES_TARGET_KEY"), ("openclaw","OPENCLAW_TARGET_KEY"),
                            ("homeassistant","HA_TARGET_KEY")]:
            r = await self.client.post("/api/ask",headers=auth(key),
                                       json={"target":target,"text":"Wie spät ist es?", "url":"https://invalid.example"})
            self.assertEqual(r.status,200)
            self.assertTrue((await r.json())["answer"])
        self.assertTrue(self.api[0][0].startswith("/hermes/"))

    async def test_audio_http(self):
        form = FormData()
        form.add_field("file",wav_bytes(TONE),filename="a.wav")
        resp = await self.client.post("/v1/audio/transcriptions",headers=auth(AUDIO),data=form)
        self.assertEqual((await resp.json())["text"],"Wie spät ist es?")
        for fmt in ("wav","pcm"):
            resp = await self.client.post("/v1/audio/speech",headers=auth(AUDIO),
                                          json={"input":"Test","response_format":fmt})
            sound = await resp.read()
            self.assertEqual(to_pcm(sound) if fmt=="wav" else sound,TONE)


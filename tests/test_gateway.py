"""Integration tests for runtime settings and scoped HTTP gateways."""
import asyncio
import json
import unittest
from pathlib import Path

import test_bridge as t
from aiohttp import FormData, web
from aiohttp.test_utils import TestServer

import settings

ADMIN = "ADMIN_API_KEY"
LLM = "LLM_TARGET_KEY"
HARU = "HARU_TARGET_KEY"
CHAT = "/v1/chat/completions"
SETTINGS = "/admin/settings"
MESSAGES = [{"role": "system", "content": "Kurz antworten."},
            {"role": "user", "content": "Licht an?"}]
TOOLS = [{"type": "function", "function": {"name": "light_state", "parameters": {"type": "object"}}}]


class TestGateway(unittest.IsolatedAsyncioTestCase):
    # Share the loopback fixtures, without inheriting and rerunning TestBridge tests.
    asyncSetUp = t.TestBridge.asyncSetUp
    asyncTearDown = t.TestBridge.asyncTearDown
    haru = t.TestBridge.haru
    models = t.TestBridge.models
    health = t.TestBridge.health
    stt = t.TestBridge.stt
    tts = t.TestBridge.tts
    agent = t.TestBridge.agent

    async def configure(self, status=200, **values):
        r = await self.client.put(SETTINGS, headers=t.auth(ADMIN), json={"values": values})
        self.assertEqual(r.status, status, await r.text())
        return await r.json()

    async def chat(self, key, model, **options):
        return await self.client.post(CHAT, headers=t.auth(key), json={
            "model": model, "messages": MESSAGES, **options})

    async def upstream(self, *routes):
        app = web.Application()
        app.add_routes(routes)
        server = TestServer(app)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        return str(server.make_url("")).rstrip("/")

    def llm_url(self):
        return str(self.peer.make_url("/llm/v1"))

    async def test_admin_auth_redaction_persistence(self):
        path = Path(self.env["SETTINGS_PATH"])
        for headers, status in (({}, 401), (t.auth(t.UI), 403), (t.auth(), 403)):
            self.assertEqual((await self.client.get(SETTINGS, headers=headers)).status, status)
            r = await self.client.put(SETTINGS, headers=headers, json={"values": {"HARU_RMS": "85"}})
            self.assertEqual(r.status, status)
        self.assertFalse(path.exists())
        saved = await self.configure(LLM_BASE_URL=self.llm_url(), LLM_MODEL="qwen", LLM_API_KEY="backend-only")
        self.assertIn("llm", saved["models"])
        await self.configure(HARU_RMS="85")
        response = await self.client.get(SETTINGS, headers=t.auth(ADMIN))
        self.assertEqual(response.status, 200)
        for obj in (saved, await response.json()):
            self.assertIn("LLM_API_KEY", obj["secrets"])
            self.assertFalse(set(obj["values"]) & settings.SECRETS)
            for secret in (*t.TOKENS.values(), t.SIDECAR, "backend-only", "agent-only", "claw-only", "ha-only"):
                self.assertNotIn(secret, json.dumps(obj))
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(set(json.loads(path.read_text())) & t.TOKENS.keys())
        reloaded = settings.load(self.env)
        self.assertEqual(reloaded.level, 85)
        self.assertEqual(reloaded.agents["llm"], (self.llm_url(), "backend-only", "qwen"))
        self.assertEqual(reloaded.scopes(t.TOKENS[ADMIN]), {"admin"})

    async def test_invalid_settings_and_changed_destination(self):
        await self.configure(LLM_BASE_URL=self.llm_url(), LLM_MODEL="qwen", LLM_API_KEY="private-key")
        path = Path(self.env["SETTINGS_PATH"])
        original = path.read_bytes()
        new = str(self.peer.make_url("/other/v1"))
        for bad in ({"VAD_RMS": "1"}, {"HARU_RMS": 77}, {"SETTINGS_PATH": "other"},
                    {ADMIN: "A"*32}, {"HA_TOKEN": t.TOKENS[LLM]},
                    {"VOICE_URL": new}, {"HA_URL": new}, {"LLM_BASE_URL": new},
                    {"HARU_WS_URL": "file:///oops"}, {"LLM_API_KEY": "bad\nkey"}):
            with self.subTest(field=next(iter(bad))):
                await self.configure(400, **bad)
                self.assertEqual(path.read_bytes(), original)
        self.assertEqual((await self.chat(LLM, "llm")).status, 200)
        self.assertEqual(self.api[-1][0], "/llm/v1/chat/completions")
        self.assertEqual(self.api[-1][1]["Authorization"], "Bearer private-key")
        await self.configure(LLM_BASE_URL=new, LLM_API_KEY="")
        self.assertEqual((await self.chat(LLM, "llm")).status, 200)
        self.assertEqual(self.api[-1][0], "/other/v1/chat/completions")
        self.assertNotIn("Authorization", self.api[-1][1])
        self.assertEqual(settings.load(self.env).agents["llm"], (new, "", "qwen"))

    async def test_no_reconfiguration_during_call(self):
        socket = await t.TestBridge.ws(self, target="openwebui")
        try:
            await self.configure(409, VAD_RMS="500")
            self.assertFalse(Path(self.env["SETTINGS_PATH"]).exists())
        finally:
            await socket.close()

    async def test_models_by_permission(self):
        async def ids(key):
            r = await self.client.get("/v1/models", headers=t.auth(key))
            self.assertEqual(r.status, 200)
            return {item["id"] for item in (await r.json())["data"]}

        self.assertEqual((await self.client.get("/v1/models")).status, 401)
        self.assertEqual(await ids(LLM), set())
        await self.configure(LLM_BASE_URL=self.llm_url(), LLM_MODEL="qwen")
        for key, expected in ((LLM, {"llm"}), (HARU, {"haru-4b"}), (t.AUDIO, {"whisper-1", "piper"}),
                              (t.BRIDGE, {"haru-4b", "openwebui"}), ("HA_TARGET_KEY", {"homeassistant"}),
                              ("HERMES_TARGET_KEY", {"hermes"}), ("OPENCLAW_TARGET_KEY", {"openclaw"}),
                              (t.UI, {"haru-4b", "haru-hermes", "llm", "hermes", "openclaw", "homeassistant"})):
            with self.subTest(key=key):
                self.assertEqual(await ids(key), expected)

    async def test_llm_proxy(self):
        self.assertEqual((await self.chat(LLM, "llm")).status, 503)
        self.assertEqual((await self.client.post(CHAT, json={"model": "llm"})).status, 401)
        await self.configure(LLM_BASE_URL=self.llm_url(), LLM_MODEL="qwen")
        for key in ("", "upstream-only"):
            await self.configure(LLM_API_KEY=key)
            r = await self.chat(LLM, "llm", tools=TOOLS, tool_choice="auto", temperature=0.1,
                                base_url="http://example.invalid", api_key="bogus", user="foreign")
            self.assertEqual(r.status, 200)
            data = await r.json()
            self.assertEqual(data["model"], "llm")
            self.assertEqual(data["choices"][0]["message"]["content"], "Hier ist die Antwort.")
            path, headers, body = self.api[-1]
            self.assertEqual(path, "/llm/v1/chat/completions")
            self.assertEqual(headers.get("Authorization"), "Bearer " + key if key else None)
            self.assertEqual(body, {"model": "qwen", "tools": TOOLS, "tool_choice": "auto",
                                    "messages": MESSAGES, "temperature": 0.1})

    async def test_llm_stream_arrives_before_upstream_finishes(self):
        first = b'data: {"choices":[{"index":0,"delta":{"content":"OK"}}]}\n\n'
        last = b'data: [DONE]\n\n'
        release = asyncio.Event()

        async def chunks(req):
            self.api.append((req.path, dict(req.headers), await req.json()))
            out = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
            await out.prepare(req)
            await out.write(first)
            await asyncio.wait_for(release.wait(), 5)
            await out.write(last)
            return out

        base = await self.upstream(web.post(CHAT, chunks))
        await self.configure(LLM_BASE_URL=base + "/v1", LLM_MODEL="qwen", LLM_API_KEY="sse-only")
        async with asyncio.timeout(3):
            try:
                r = await self.chat(LLM, "llm", stream=True, tools=TOOLS)
                self.assertEqual(r.status, 200)
                self.assertEqual(r.content_type, "text/event-stream")
                self.assertEqual(await r.content.readexactly(len(first)), first)
            finally:
                release.set()
            self.assertEqual(await r.content.read(), last)
        self.assertEqual(self.api[0][1]["Authorization"], "Bearer sse-only")
        self.assertEqual(self.api[0][2], {"model": "qwen", "messages": MESSAGES, "stream": True, "tools": TOOLS})

    async def test_agent_routing(self):
        for model, key, path, token in (
                ("hermes", "HERMES_TARGET_KEY", "/hermes/v1/chat/completions", "agent-only"),
                ("openclaw", "OPENCLAW_TARGET_KEY", "/openclaw/v1/chat/completions", "claw-only"),
                ("homeassistant", "HA_TARGET_KEY", "/api/conversation/process", "ha-only")):
            with self.subTest(model=model):
                r = await self.chat(key, model, user="foreign", conversation_id="foreign")
                self.assertEqual(r.status, 200)
                answer = (await r.json())["choices"][0]["message"]["content"]
                dest, headers, body = self.api[-1]
                self.assertEqual(dest, path)
                self.assertEqual(headers["Authorization"], "Bearer " + token)
                self.assertNotIn("foreign", json.dumps(body))
                if model == "homeassistant":
                    self.assertEqual(answer, "Das Licht ist an.")
                    self.assertEqual(body, {"text": "Licht an?", "language": "de",
                                            "agent_id": "conversation.home_assistant"})
                else:
                    self.assertEqual(answer, "Hier ist die Antwort.")
                    self.assertEqual(body["messages"], [MESSAGES[-1]])
                self.assertEqual((await self.chat(key, model, tools=TOOLS, tool_choice="required")).status, 400)
        self.assertEqual(len(self.api), 3)

    async def test_agent_response_format(self):
        for fmt, expected in ((None, 200), ({"type": "text"}, 200), ("text", 400),
                              ([], 400), ({"type": "json_object"}, 400)):
            with self.subTest(fmt=fmt):
                r = await self.chat("HERMES_TARGET_KEY", "hermes", response_format=fmt)
                self.assertEqual(r.status, expected)
        self.assertEqual(len(self.api), 2)

    async def test_cross_target_requests_rejected_before_forwarding(self):
        await self.configure(LLM_BASE_URL=self.llm_url(), LLM_MODEL="qwen")
        for key, model in ((t.BRIDGE, "llm"), (t.AUDIO, "haru-4b"), (ADMIN, "homeassistant"),
                           (HARU, "hermes"), ("HA_TARGET_KEY", "openclaw"), (LLM, "homeassistant"),
                           ("HERMES_TARGET_KEY", "llm"), ("OPENCLAW_TARGET_KEY", "hermes")):
            with self.subTest(key=key, model=model):
                self.assertEqual((await self.chat(key, model)).status, 403)
                target = "haru" if model == "haru-4b" else model
                r = await self.client.post("/api/ask", headers=t.auth(key), json={"target": target, "text": "Hi"})
                self.assertEqual(r.status, 403)
        self.assertFalse(self.api)
        self.assertFalse(self.outputs)
        self.assertIsNone(self.start)

    async def test_haru_ask(self):
        r = await self.client.post("/api/ask", headers=t.auth(HARU), json={"target": "haru", "text": "Hallo"})
        self.assertEqual(r.status, 200)
        self.assertEqual(await r.json(), {"answer": "Guten Morgen!"})
        self.assertEqual(self.outputs, ["Hallo"])
        self.assertEqual(self.received[0], t.TONE)
        await asyncio.wait_for(self.hung.wait(), 1)

    async def test_haru_chat(self):
        r = await self.chat(HARU, "haru-4b")
        self.assertEqual(r.status, 200)
        data = await r.json()
        self.assertEqual(data["model"], "haru-4b")
        self.assertEqual(data["choices"][0]["message"], {"role": "assistant", "content": "Guten Morgen!"})
        self.assertEqual(self.outputs, ["Licht an?"])
        self.assertEqual(self.received[0], t.TONE)
        await asyncio.wait_for(self.hung.wait(), 1)

    async def test_external_speech_services(self):
        wav = t.wav_bytes(t.TONE)

        async def recognize(req):
            form = await req.post()
            self.api.append((req.headers.get("Authorization"), form["model"], form["language"], form["file"].file.read()))
            return web.json_response({"text": " Erkannt. "})

        async def synthesize(req):
            self.api.append((req.headers.get("Authorization"), await req.json()))
            return web.Response(body=wav, content_type="audio/wav")

        stt = await self.upstream(web.post("/v1/audio/transcriptions", recognize))
        tts = await self.upstream(web.post("/v1/audio/speech", synthesize))
        await self.configure(STT_BASE_URL=stt + "/v1", STT_API_KEY="stt-only", STT_MODEL="asr",
                             TTS_BASE_URL=tts + "/v1", TTS_API_KEY="tts-only", TTS_MODEL="speech", TTS_VOICE="anna")
        form = FormData()
        form.add_field("file", wav, filename="frage.wav", content_type="audio/wav")
        r = await self.client.post("/v1/audio/transcriptions", headers=t.auth(t.AUDIO), data=form)
        self.assertEqual(r.status, 200)
        self.assertEqual(await r.json(), {"text": "Erkannt."})
        r = await self.client.post("/v1/audio/speech", headers=t.auth(t.AUDIO),
                                   json={"input": "Hallo", "response_format": "wav"})
        self.assertEqual(r.status, 200)
        self.assertEqual(t.to_pcm(await r.read()), t.TONE)
        self.assertEqual(self.api, [("Bearer stt-only", "asr", "de", wav),
                                    ("Bearer tts-only", {"model": "speech", "voice": "anna",
                                                         "input": "Hallo", "response_format": "wav"})])
        self.assertEqual(self.stt_count, 0)
        self.assertFalse(self.outputs)

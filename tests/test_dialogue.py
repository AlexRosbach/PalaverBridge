"""One-shot Piper-to-Haru dialogue with a real WebSocket and synthetic PCM."""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock

from aiohttp import ClientSession, WSMsgType, web
from aiohttp.test_utils import TestServer

from dialogue import ask_haru, FRAME, RATE, SILENCE, ANSWER_FRAMES
from services import Config, Problem, Services

TONE = b"\x00\x10" * (FRAME // 2)


class DialogueTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.mode = "normal"
        self.blocks = []
        self.starts = []
        self.hung = asyncio.Event()
        self.connected = asyncio.Event()
        app = web.Application()
        app.router.add_get("/v1/dialogue", self.haru)
        server = TestServer(app)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        cfg = Config({"BRIDGE_API_KEY": "X"*32, "HARU_WS_URL": str(server.make_url("/v1/dialogue").with_scheme("ws"))})
        session = ClientSession()
        self.addAsyncCleanup(session.close)
        self.s = Services(cfg, session)
        self.s.speak = AsyncMock(return_value=TONE + b"\x04\x00")

    async def haru(self, r):
        if self.mode == "busy":
            raise web.HTTPConflict()
        ws = web.WebSocketResponse()
        await ws.prepare(r)
        self.starts.append(await ws.receive_json())
        self.connected.set()
        if self.mode == "start_error":
            await ws.send_json({"type":"started", "sample_rate":16000, "frame_samples":3200})
        elif self.mode != "stall":
            await ws.send_json({"type":"started", "sample_rate":RATE, "frame_samples":FRAME // 2})
            if self.mode == "prompt":
                await ws.send_json({"type":"text", "text":"Ja, "})
            await ws.send_bytes(SILENCE)
        async for message in ws:
            if message.type == WSMsgType.TEXT:
                if json.loads(message.data) == {"type":"hang_up"}:
                    self.hung.set()
                    break
            else:
                self.blocks.append(message.data)
                n = len(self.blocks)
                if self.mode == "bad":
                    await ws.send_bytes(b"short")
                elif self.mode == "error":
                    await ws.send_json({"type":"error","error":{"message":"internal"}})
                elif self.mode == "disconnect":
                    await ws.close()
                    break
                elif self.mode != "silent" and n == 1:
                    await ws.send_json({"type":"text","text":"Gu"})
                    await ws.send_json({"type":"text","text":"ten"})
                    await ws.send_bytes(TONE)
                elif self.mode != "silent" and n == 5:
                    await ws.send_json({"type":"text","text":" Morgen!"})
                    await ws.send_bytes(TONE)
                elif self.mode != "silent" and n == 7:
                    await ws.send_bytes(TONE)
                else:
                    await ws.send_bytes(SILENCE)
        return ws

    async def problem(self, status, text="Wie geht es dir?"):
        with self.assertRaises(Problem) as ex:
            await ask_haru(self.s, text)
        self.assertEqual(ex.exception.status, status)
        self.assertFalse(self.s.haru_lock.locked())

    async def test_reply(self):
        self.s.frames = 123
        self.assertEqual(await ask_haru(self.s, "  Hallo! "), "Guten Morgen!")
        self.s.speak.assert_awaited_once_with("Hallo!")
        self.assertEqual(self.starts, [{"type":"start","sample_rate":RATE,"max_seconds":55,"speak_first":False}])
        self.assertEqual(self.blocks, [TONE,b"\x04\x00"+bytes(FRAME-2)] + [SILENCE]*13)
        self.assertEqual(self.s.frames, 16)
        self.assertFalse(self.s.haru_lock.locked())
        await asyncio.wait_for(self.hung.wait(), 1)

    async def test_prompt_text_and_duration(self):
        self.mode = "prompt"
        self.s.cfg.seconds = 8
        self.assertEqual(await ask_haru(self.s, "a"*400), "Ja, Guten Morgen!")
        self.assertEqual(self.starts[0]["max_seconds"], 8)

    async def test_silent(self):
        self.mode = "silent"
        await self.problem(502)
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(len(self.blocks), 2 + ANSWER_FRAMES)
        await asyncio.wait_for(self.hung.wait(), 1)

    async def test_limits(self):
        for text in (None, 42, " ", "x"*401):
            await self.problem(400, text)
        self.s.speak.assert_not_awaited()
        self.s.speak.return_value = bytes(30*RATE*2+2)
        await self.problem(413)
        self.s.speak.return_value = b"x"
        await self.problem(502)
        self.s.speak.side_effect = TimeoutError()
        await self.problem(504)
        self.assertFalse(self.starts)

    async def test_disabled(self):
        self.s.cfg.haru = ""
        await self.problem(503)
        self.s.speak.assert_not_awaited()

    async def test_bad_upstream(self):
        for mode, status in (("bad",502), ("error",502), ("start_error",502), ("disconnect",502), ("busy",409)):
            with self.subTest(mode=mode):
                self.mode = mode
                await self.problem(status)

    async def test_exclusive_and_cancel(self):
        self.mode = "stall"
        ongoing = asyncio.create_task(ask_haru(self.s, "Eins"))
        try:
            await asyncio.wait_for(self.connected.wait(), 1)
            with self.assertRaises(Problem) as ex:
                await ask_haru(self.s, "Zwei")
            self.assertEqual(ex.exception.status, 409)
            self.s.speak.assert_awaited_once()
        finally:
            ongoing.cancel()
            await asyncio.gather(ongoing, return_exceptions=True)
        self.assertFalse(self.s.haru_lock.locked())
        await asyncio.wait_for(self.hung.wait(), 1)

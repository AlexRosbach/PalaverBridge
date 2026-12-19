"""Loopback tests using Wyoming wire frames and stand-in speech services."""
import asyncio
import io
import json
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from wyoming_server import start_wyoming

FORMAT = {"rate": 16000, "channels": 1, "width": 2}
AUDIO = b"\x00\x01\x02\xff" * 2300


def frame(kind, data=None, payload=b"", *, inline=False):
    header = {"type": kind, "version": "1.11.0"}
    body = b""
    if inline:
        header["data"] = data
    elif data:
        body = json.dumps(data, ensure_ascii=False).encode()
        header["data_length"] = len(body)
    if payload:
        header["payload_length"] = len(payload)
    return json.dumps(header).encode() + b"\n" + body + payload


async def receive(reader):
    async with asyncio.timeout(2):
        header = json.loads(await reader.readline())
        data = header.get("data", {})
        if size := header.get("data_length"):
            data.update(json.loads(await reader.readexactly(size)))
        return header["type"], data, await reader.readexactly(header.get("payload_length", 0))


class WyomingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.cfg = SimpleNamespace(haru="ws://localhost", wyoming_dialogue=False)
        self.s = SimpleNamespace(cfg=self.cfg, transcribe=AsyncMock(return_value="Grüß dich"),
                                 speak=AsyncMock(return_value=AUDIO))
        self.server = await start_wyoming(self.s, "127.0.0.1", 0)
        self.addAsyncCleanup(self.server.wait_closed)
        self.addCleanup(self.server.close)

    async def connect(self, data=b""):
        reader, writer = await asyncio.open_connection(*self.server.sockets[0].getsockname())
        self.addAsyncCleanup(writer.wait_closed)
        self.addCleanup(writer.close)
        if data:
            writer.write(data)
        return reader

    async def test_describe_then_transcribe(self):
        self.cfg.wyoming_client = "127.0.0.1"
        reader = await self.connect(
            frame("describe") + frame("transcribe", {"language": "de"})
            + frame("audio-start", FORMAT, inline=True)
            + frame("audio-chunk", FORMAT, AUDIO[:320])
            + frame("audio-chunk", FORMAT, AUDIO[320:]) + frame("audio-stop")
        )
        kind, info, _ = await receive(reader)
        self.assertEqual(kind, "info")
        self.assertTrue(info["asr"][0]["requires_external_vad"])
        self.assertIn("de", info["tts"][0]["voices"][0]["languages"])
        self.assertFalse(info["tts"][0]["supports_synthesize_streaming"])
        self.assertEqual(info["handle"], [])
        self.assertEqual(await receive(reader), ("transcript", {"text": "Grüß dich", "language": "de"}, b""))
        self.s.transcribe.assert_awaited_once()
        with wave.open(io.BytesIO(self.s.transcribe.await_args.args[0])) as wav:
            self.assertEqual((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()), (16000, 1, 2))
            self.assertEqual(wav.readframes(wav.getnframes()), AUDIO)

    async def test_synthesize(self):
        reader = await self.connect(frame("synthesize", {"text": "Käse", "voice": {"name": "palaverbridge-de"}}))
        fmt = dict(FORMAT, rate=24000)
        self.assertEqual(await receive(reader), ("audio-start", fmt, b""))
        output = bytearray()
        while True:
            kind, data, payload = await receive(reader)
            if kind == "audio-stop":
                break
            self.assertEqual((kind, data), ("audio-chunk", fmt))
            self.assertTrue(0 < len(payload) <= 4800)
            output.extend(payload)
        self.assertEqual(output, AUDIO)
        self.s.speak.assert_awaited_once_with("Käse")

    async def test_haru_opt_in(self):
        self.cfg.wyoming_dialogue = True
        with patch("dialogue.ask_haru", new=AsyncMock(return_value="Hallo")) as ask:
            reader = await self.connect(frame("describe") + frame("transcript", {
                "text": "Wer bist du?", "context": {"target": "hermes"}, "language": "de"}))
            _, info, _ = await receive(reader)
            self.assertFalse(info["handle"][0]["supports_home_control"])
            self.assertEqual(info["intent"], [])
            self.assertEqual(await receive(reader), ("handled", {"text": "Hallo",
                                                                    "continue_conversation": False}, b""))
            ask.assert_awaited_once_with(self.s, "Wer bist du?")

    async def test_haru_gates(self):
        with patch("dialogue.ask_haru", new=AsyncMock()) as ask:
            for allowed, url, question in [(False, "ws://localhost", "Hallo"), (True, "", "Hallo"),
                                           (True, "ws://localhost", "a" * 401)]:
                self.cfg.wyoming_dialogue, self.cfg.haru = allowed, url
                reader = await self.connect(frame("transcript", {"text": question}))
                self.assertEqual((await receive(reader))[0], "error")
            ask.assert_not_awaited()

    async def test_invalid_requests_do_not_reach_backend(self):
        start = frame("transcribe") + frame("audio-start", FORMAT)
        for data in (b'{"type":"audio-chunk","payload_length":-1}\n',
                     b'{"type":"synthesize","data_length":2147483648}\n',
                     b'{"type":"audio-chunk","payload_length":16777216}\n',
                     frame("synthesize", {"text": "x" * 2501}),
                     start + frame("audio-chunk", FORMAT, b"x"),
                     start + frame("audio-chunk", dict(FORMAT, rate=22050), AUDIO),
                     start + frame("audio-stop")):
            reader = await self.connect(data)
            self.assertEqual((await receive(reader))[0], "error")
            self.assertEqual(await asyncio.wait_for(reader.read(), 2), b"")
        self.s.transcribe.assert_not_awaited()
        self.s.speak.assert_not_awaited()

    async def test_speech_errors_redacted(self):
        self.s.speak.side_effect = RuntimeError("PRIVATE")
        with self.assertLogs("wyoming_server", level="WARNING") as logs:
            reader = await self.connect(frame("synthesize", {"text": "Hallo"}))
            kind, data, _ = await receive(reader)
        self.assertEqual(kind, "error")
        self.assertNotIn("PRIVATE", str(logs.output) + str(data))

    async def test_client_filter(self):
        self.cfg.wyoming_client = "192.168.10.13"
        reader = await self.connect()
        self.assertEqual(await asyncio.wait_for(reader.read(), 2), b"")

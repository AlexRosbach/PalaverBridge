"""Loopback HTTP tests without downloading models. Optional real PyAV and CPU tests."""
import asyncio
import hashlib
import importlib.util
import io
import os
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from aiohttp import FormData
from aiohttp.test_utils import TestClient, TestServer

if __package__:
    from . import service
else:
    import service


def make_wave(rate):
    data = io.BytesIO()
    with wave.open(data, "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        stream.writeframes(b"\x00\x10" * rate)
    return data.getvalue()


class FakeModels:
    def transcribe(self, audio):
        with wave.open(io.BytesIO(audio), "rb") as wav:
            assert wav.getframerate() == 24000 and wav.getsampwidth() == 2
        return "Moin aus Hamburg!"

    def speak(self, text):
        assert text == "Guten Tag."
        return make_wave(22050)


class VoiceTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        token = "test-token-for-the-loopback-only-service"
        self.auth = {"Authorization": f"Bearer {token}"}
        self.models = FakeModels()
        self.client = TestClient(TestServer(service.make_app(self.models, token)))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)

    async def test_health_and_auth(self):
        with self.assertRaises(ValueError):
            service.make_app(self.models, "")
        response = await self.client.get("/health")
        self.assertEqual(await response.json(), {"status": "ok"})
        for route in ("speech", "transcriptions"):
            response = await self.client.post(f"/v1/audio/{route}",
                                              headers={"Authorization": "Bearer invalid"})
            self.assertEqual(response.status, 401)

    async def test_undecodable_key_is_rejected(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.client.port)
        writer.write(b"POST /v1/audio/speech HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer \xff\xfe\r\n"
                     b"Content-Length: 0\r\nConnection: close\r\n\r\n")
        self.assertIn(b" 401 ", await asyncio.wait_for(reader.readline(), 3))
        writer.close()

    async def test_whisper_upload(self):
        data = FormData()
        data.add_field("file", make_wave(24000), filename="audio.wav",
                       content_type="application/octet-stream")
        data.add_field("model", "whisper-1")
        data.add_field("language", "de")
        r = await self.client.post("/v1/audio/transcriptions", headers=self.auth, data=data)
        self.assertEqual(r.status, 200)
        self.assertEqual(await r.json(), {"text": "Moin aus Hamburg!"})

    async def test_speak(self):
        data = {"model": "piper", "voice": "thorsten", "input": "Guten Tag.", "response_format": "wav"}
        r = await self.client.post("/v1/audio/speech", headers=self.auth, json=data)
        self.assertEqual((r.status, r.content_type), (200, "audio/wav"))
        self.assertEqual(await r.read(), make_wave(22050))

    async def test_limits(self):
        data = FormData()
        data.add_field("file", io.BytesIO(b"0" * (service.MAX_UPLOAD + 1)), filename="big.wav")
        r = await self.client.post("/v1/audio/transcriptions", headers=self.auth, data=data)
        self.assertEqual(r.status, 413)
        for doc in (None, {}, {"input": "  "}, {"input": "x" * (service.MAX_TEXT+1)},
                    {"input": "ok", "response_format": "mp3"}):
            r = await self.client.post("/v1/audio/speech", headers=self.auth, json=doc)
            self.assertIn(r.status, (400, 415))

    async def test_async_service(self):
        # A slow model may not block health checks or allow overlapping TTS jobs.
        ready = threading.Event()
        release = threading.Event()

        def slow(text):
            ready.set()
            release.wait(5)
            return make_wave(22050)

        self.models.speak = slow
        async def post():
            return await self.client.post("/v1/audio/speech", headers=self.auth, json={"input": "Test"})
        task = asyncio.create_task(post())
        try:
            self.assertTrue(await asyncio.to_thread(ready.wait, 2))
            self.assertEqual((await self.client.get("/health")).status, 200)
            self.assertEqual((await post()).status, 429)
        finally:
            release.set()
            self.assertEqual((await task).status, 200)


class ModelTest(unittest.TestCase):
    def test_persistent_download(self):
        raw = b"demo model"
        checksum = hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as folder, patch.object(service, "ROOT", Path(folder)), \
                patch.object(service, "urlopen", return_value=io.BytesIO(raw)) as url:
            target = Path(folder) / "whisper-test"
            files = (("test", target, "example", checksum),)
            service.fetch_models(files)
            service.fetch_models(files)
            url.assert_called_once()
            self.assertEqual((target / "example").read_bytes(), raw)
            (target / "example").write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                service.fetch_models(files)

    def test_model_selection(self):
        for model in service.WHISPER_MODELS:
            files = service.model_files(model)
            self.assertEqual(len({folder / name for _, folder, name, _ in files}), 6)
            checksums = {name: checksum for _, _, name, checksum in files if checksum}
            self.assertEqual(set(checksums), {"model.bin", service.VOICE})
            self.assertTrue(all(len(value) == 64 for value in checksums.values()))
        # An existing volume keeps its Base model, larger ones never overwrite it.
        self.assertEqual(service.whisper_folder("base"), service.ROOT)
        self.assertEqual(service.whisper_folder("medium"), service.ROOT / "whisper-medium")

    @unittest.skipUnless(importlib.util.find_spec("av"), "PyAV nur im Voice-Image")
    def test_audio_decode(self):
        samples = service.decode(make_wave(24000))
        self.assertLessEqual(abs(len(samples) - 16000), 2)
        self.assertAlmostEqual(float(samples[500]), 0.125, places=3)
        with self.assertRaises(service.InvalidAudio):
            service.decode(b"#EXTM3U")

    @unittest.skipUnless(os.getenv("VOICE_TEST_MODELS") == "1", "Benötigt installierte Modelle")
    def test_real_models(self):
        engines = service.Engines(2, os.getenv("VOICE_MODEL") or "base")
        wav = engines.speak("Guten Morgen. Wie geht es dir heute?")
        with wave.open(io.BytesIO(wav), "rb") as reader:
            self.assertEqual(reader.getparams()[:3], (1, 2, 22050))
        self.assertTrue(engines.transcribe(wav).strip())


if __name__ == "__main__":
    unittest.main()

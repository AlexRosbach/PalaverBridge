"""Check the real FFmpeg codecs and cancellation paths without any models."""
import asyncio
import math
import shutil
import struct
import unittest
from unittest.mock import AsyncMock, Mock, patch

import formats
from services import Problem, to_pcm


TONE = struct.pack("<12000h", *(int(12000 * math.sin(math.tau * 440 * i / 24000)) for i in range(12000)))


class FormatTest(unittest.IsolatedAsyncioTestCase):
    async def test_uncompressed(self):
        with patch("formats.asyncio.create_subprocess_exec") as spawn:
            self.assertEqual(await formats.encode(TONE, "pcm"), (TONE, "audio/pcm"))
            wav, mime = await formats.encode(TONE, "wav")
            self.assertEqual((to_pcm(wav), mime), (TONE, "audio/wav"))
            spawn.assert_not_called()

    async def test_rejects_bad_requests(self):
        with patch("formats.asyncio.create_subprocess_exec") as spawn:
            for fmt in ["-version", "xyz", ["mp3"], None]:
                with self.assertRaises(Problem) as failure:
                    await formats.encode(TONE, fmt)
                self.assertEqual(failure.exception.status, 400)
            for raw in [b"", b"odd"]:
                with self.assertRaises(Problem):
                    await formats.encode(raw)
            spawn.assert_not_called()

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg fehlt")
    async def test_real_codecs(self):
        for fmt, expected, magic in (
            ("mp3", "audio/mpeg", b"ID3"),
            ("opus", "audio/ogg", b"OggS"),
            ("flac", "audio/flac", b"fLaC"),
            ("aac", "audio/aac", b"\xff"),
        ):
            with self.subTest(fmt=fmt):
                data, mime = await formats.encode(TONE) if fmt == "mp3" else await formats.encode(TONE, fmt)
                self.assertEqual(mime, expected)
                self.assertTrue(data.startswith(magic))
                if fmt == "opus":
                    self.assertIn(b"OpusHead", data[:100])
                decoder = await asyncio.create_subprocess_exec(
                    "ffmpeg", "-nostdin", "-loglevel", "error", "-i", "pipe:0",
                    "-ac", "1", "-ar", "24000", "-f", "s16le", "pipe:1",
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                )
                decoded, _ = await asyncio.wait_for(decoder.communicate(data), 10)
                self.assertEqual(decoder.returncode, 0)
                self.assertLessEqual(abs(len(decoded) - len(TONE)), 4800)
                self.assertGreater(max(abs(i[0]) for i in struct.iter_unpack("<h", decoded)), 2000)
                if fmt == "flac":
                    self.assertEqual(decoded, TONE)

    async def test_unavailable_encoder(self):
        with patch("formats.asyncio.create_subprocess_exec", side_effect=FileNotFoundError):
            with self.assertRaises(Problem) as failure:
                await formats.encode(TONE)
            self.assertEqual(failure.exception.status, 503)

    async def test_timeout_and_cancellation_kill_encoder(self):
        for cancel in (False, True):
            with self.subTest(cancel=cancel):
                ready, stopped = asyncio.Event(), asyncio.Event()

                async def communicate(_):
                    ready.set()
                    await stopped.wait()
                    return b"", None

                proc = Mock(returncode=None, communicate=communicate, wait=AsyncMock())
                proc.kill.side_effect = stopped.set
                with patch("formats.asyncio.create_subprocess_exec", return_value=proc), \
                        patch("formats._TIMEOUT", 5 if cancel else 0.02):
                    job = asyncio.create_task(formats.encode(TONE))
                    await asyncio.wait_for(ready.wait(), 1)
                    if cancel:
                        job.cancel()
                        with self.assertRaises(asyncio.CancelledError):
                            await asyncio.wait_for(job, 1)
                    else:
                        with self.assertRaises(Problem) as failure:
                            await asyncio.wait_for(job, 1)
                        self.assertEqual(failure.exception.status, 504)
                    proc.kill.assert_called_once()
                    proc.wait.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()

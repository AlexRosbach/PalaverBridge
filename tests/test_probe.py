"""Distinguish a working audio transport from correct recognition."""
import contextlib
import io
import unittest

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer

from probe import ATTEMPTS, compare_speech, speech_round_trip


class ProbeTest(unittest.TestCase):
    def test_speech_comparison(self):
        expected = "Hallo, dies ist ein kurzer Sprachtest in Hamburg."
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertTrue(compare_speech(expected, expected.lower().replace(",", "")))
            self.assertNotIn("Hinweis", output.getvalue())
            self.assertTrue(compare_speech(expected, expected.replace("Sprachtest", "Sprachdust")))
            self.assertIn("Hinweis", output.getvalue())
            self.assertFalse(compare_speech(expected, ""))
            self.assertFalse(compare_speech(expected, "Der Satz ist ganz anders."))


class RoundTripTest(unittest.IsolatedAsyncioTestCase):
    async def run_probe(self, *transcripts):
        """Return the result and the number of syntheses for the given recognitions."""
        replies, spoken = iter(transcripts), []

        async def speech(req):
            spoken.append(await req.json())
            return web.Response(body=b"wav")

        async def transcribe(req):
            await req.read()
            return web.json_response({"text": next(replies)})

        app = web.Application()
        app.add_routes([web.post("/v1/audio/speech", speech), web.post("/v1/audio/transcriptions", transcribe)])
        async with TestServer(app) as server, ClientSession() as client:
            with contextlib.redirect_stdout(io.StringIO()):
                result = await speech_round_trip(client, str(server.make_url("")).rstrip("/"), {})
        return result, len(spoken)

    async def test_attempts(self):
        good, bad = "Hallo, dies ist ein kurzer Sprachdust in Hamburg.", "Etwas ganz anderes."
        self.assertEqual(await self.run_probe(good), (True, 1))
        self.assertEqual(await self.run_probe(bad, good), (True, 2))
        self.assertEqual(await self.run_probe(*[bad] * ATTEMPTS), (False, ATTEMPTS))

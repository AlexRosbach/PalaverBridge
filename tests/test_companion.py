"""Hermes answers every request while Haru bridges the wait."""
import asyncio
import base64
import json
import time
import unittest

import test_bridge as t
from aiohttp import WSMsgType, web

from dialogue import FRAME, HEARD, PATIENCE, WAITING

MOMENT = ["Moment,", " ich schau", " mal nach."]


class CompanionTest(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = t.TestBridge.asyncTearDown
    models = t.TestBridge.models
    health = t.TestBridge.health
    stt = t.TestBridge.stt
    tts = t.TestBridge.tts
    ws = t.TestBridge.ws
    send_audio = t.TestBridge.send_audio
    until = t.TestBridge.until

    async def asyncSetUp(self):
        self.words, self.delay, self.calls, self.busy = MOMENT, .8, 0, False
        await t.TestBridge.asyncSetUp(self)

    async def haru(self, r):
        if self.busy:
            raise web.HTTPConflict()
        self.calls += 1
        ws = web.WebSocketResponse()
        await ws.prepare(r)
        self.start = await ws.receive_json()
        await ws.send_json({"type": "started", "sample_rate": 24000, "frame_samples": 3200})
        await ws.send_bytes(bytes(FRAME))
        words = list(self.words)
        async for message in ws:
            if message.type != WSMsgType.BINARY:
                self.hung.set()
                break
            self.received.append(message.data)
            # Haru speaks once the caller is quiet.
            speaks = words and message.data == bytes(FRAME)
            if speaks:
                await ws.send_json({"type": "text", "text": words.pop(0)})
            await ws.send_bytes(t.TONE if speaks else bytes(FRAME))
        return ws

    async def agent(self, r):
        await asyncio.sleep(self.delay)
        return await t.TestBridge.agent(self, r)

    async def turn(self, sock):
        """Return the events of one request up to the answer of Hermes."""
        await self.send_audio(sock)
        events = []
        while True:
            events += await self.until(sock, "response.done")
            if "Hier ist die Antwort." in json.dumps(events[-1]):
                return events

    @staticmethod
    def sound(events, response):
        return b"".join(base64.b64decode(e["delta"]) for e in events
                        if e["type"] == "response.output_audio.delta" and e["response_id"] == response)

    async def test_haru_bridges_and_hermes_answers(self):
        sock = await self.ws("haru-hermes", browser=True)
        for _ in range(2):
            events = await self.turn(sock)
            ids = [e["response"]["id"] for e in events if e["type"] == "response.created"]
            self.assertEqual(len(ids), 2)
            self.assertEqual(self.sound(events, ids[0])[:FRAME * 3], t.TONE * 3)
            # Clients store transcripts. Only the answer belongs into the conversation.
            spoken = {e["response_id"] for e in events if "transcript" in e["type"] and "response_id" in e}
            self.assertEqual(spoken, {ids[1]})
        self.assertEqual(self.calls, 2)
        self.assertEqual({key: self.start[key] for key in WAITING}, WAITING)
        self.assertLessEqual(self.start["max_seconds"], 30)
        self.assertEqual([path for path, _, _ in self.api], ["/hermes/v1/chat/completions"] * 2)
        self.assertEqual(self.outputs, ["Hier ist die Antwort."] * 2)
        await sock.close()
        await asyncio.wait_for(self.hung.wait(), 2)

    async def test_invented_answers_stay_silent(self):
        self.words = ["Ja,", " das Licht", " ist aus."]
        sock = await self.ws("haru-hermes", browser=True)
        events = await self.turn(sock)
        self.assertEqual(sum(e["type"] == "response.created" for e in events), 1)
        self.assertEqual(self.calls, 1)
        await sock.close()

    async def test_no_phrase_for_a_fast_answer(self):
        self.delay = 0
        sock = await self.ws("haru-hermes", browser=True)
        started = time.monotonic()
        events = await self.turn(sock)
        self.assertLess(time.monotonic() - started, 3)
        self.assertLessEqual(sum(e["type"] == "response.created" for e in events), 2)
        await sock.close()

    async def test_busy_haru_does_not_end_the_call(self):
        self.busy = True
        sock = await self.ws("haru-hermes", browser=True)
        for _ in range(2):
            events = await self.turn(sock)
            self.assertEqual(sum(e["type"] == "response.created" for e in events), 1)
        await sock.close()

    async def test_open_webui_order(self):
        """Open WebUI requests the answer itself and expects no speech before that."""
        sock = await self.ws("haru-hermes", key="UI_API_KEY")
        await self.send_audio(sock)
        events = await self.until(sock, "conversation.item.input_audio_transcription.completed")
        await asyncio.sleep(.5)
        item = events[-1]["item_id"]
        await sock.send_json({"type": "response.create", "response": {"metadata": {"input_item_id": item}}})
        first = await self.until(sock, "response.done")
        second = await self.until(sock, "response.done")
        self.assertFalse(any(e["type"] == "response.created" for e in events))
        self.assertEqual(first[-1]["response"]["metadata"], {})
        self.assertEqual(second[-1]["response"]["metadata"], {"input_item_id": item})
        await sock.close()

    async def test_access(self):
        for key in ("BRIDGE_API_KEY", "HERMES_TARGET_KEY"):
            r = await self.client.get("/v1/realtime?model=haru-hermes", headers=t.auth(key))
            self.assertEqual(r.status, 403)
        r = await self.client.post("/v1/chat/completions", headers=t.auth("HERMES_TARGET_KEY"),
                                   json={"model": "haru-hermes", "messages": [{"role": "user", "content": "Hallo"}]})
        self.assertEqual((await r.json())["choices"][0]["message"]["content"], "Hier ist die Antwort.")

    async def test_long_requests_are_shortened_for_haru(self):
        sock = await self.ws("haru-hermes", browser=True)
        for _ in range(8):
            await sock.send_json({"type": "input_audio_buffer.append", "audio": base64.b64encode(t.CHUNK * 25).decode()})
        await self.turn(sock)
        heard = sum(frame != bytes(FRAME) for frame in self.received)
        self.assertLessEqual(heard, HEARD // FRAME + 1)
        await sock.close()

    def test_phrases(self):
        # Real sentences from haru-4b.
        for text in ("Moment ich schaue mal nach.  Einen Augenblick.", "Ich muss nur kurz nachschauen.", "Okay. Ich schau mal nach"):
            self.assertTrue(PATIENCE.search(text), text)
        for text in ("Ja, das Wetter ist sehr schön", "Hallo, ich bin Haru.", "Ja, das Licht ist jetzt aus.", "nach Berlin"):
            self.assertFalse(PATIENCE.search(text), text)


if __name__ == "__main__":
    unittest.main()

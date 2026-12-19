"""Realtime event subset for Open WebUI, OpenClaw Talk and the bundled client."""
import asyncio
import audioop
import base64
import binascii
import contextlib
import json
import logging
import secrets
import time

from aiohttp import ClientError, WSMsgType, WSServerHandshakeError

from dialogue import FRAME, RATE, waiting_phrase
from messages import error_body, translate
from services import COMPANION, DELEGATE, DIRECT, Problem, Turn, wav_bytes

log = logging.getLogger("bridge")
CHUNK = 960 * 2
BACKLOG = 10 * RATE * 2


def ident(prefix):
    return prefix + "_" + secrets.token_hex(12)


def unpack(text):
    try:
        event = json.loads(text)
        if isinstance(event, dict) and isinstance(event.get("type"), str):
            return event
    except (ValueError, RecursionError):
        pass
    raise Problem("Ungültiges JSON-Ereignis")


def decode(event):
    try:
        data = base64.b64decode(event.get("audio", ""), validate=True)
    except (ValueError, TypeError, binascii.Error) as exc:
        raise Problem("Ungültige Base64-Audiodaten") from exc
    if len(data) % 2 or len(data) > RATE * 2 or event.get("format", "pcm16") not in ("pcm16", "audio/pcm") \
            or event.get("sample_rate_hz", RATE) != RATE:
        raise Problem("PCM16 mono mit 24000 Hz in Blöcken von maximal einer Sekunde senden")
    return data


async def race(*jobs):
    tasks = [asyncio.create_task(j) for j in jobs]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            t.result()
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


class Response:
    def __init__(self, channel, metadata=None, spoken=True):
        self.c = channel
        self.spoken = spoken
        self.id = ident("resp")
        self.item_id = ident("item")
        self.text = ""
        self.metadata = metadata or {}
        self.coords = dict(response_id=self.id, item_id=self.item_id, output_index=0, content_index=0)
        self.message = {"type": "message", "id": self.item_id, "role": "assistant", "status": "in_progress",
                        "content": []}
        self.base = dict(id=self.id, object="realtime.response", metadata=self.metadata,
                         output_modalities=["audio"])
        self.done = False
        self.cancel = False

    async def begin(self, audio=True):
        self.c.current = self
        await self.c.emit("response.created", response=dict(self.base, status="in_progress", output=[]))
        if audio:
            await self.c.emit("response.output_item.added", response_id=self.id, output_index=0, item=self.message)
            await self.c.emit("response.content_part.added", **self.coords,
                              part={"type": "output_audio", "transcript": ""})

    async def sound(self, data, text=""):
        if self.cancel:
            return
        if text:
            self.text += text
            await self.c.emit("response.output_audio_transcript.delta", **self.coords, delta=text)
        if data:
            await self.c.emit("response.output_audio.delta", **self.coords,
                              delta=base64.b64encode(data).decode("ascii"))

    async def finish(self, function=None, problem=None):
        if self.done:
            return
        self.done = True
        status = "failed" if problem else "cancelled" if self.cancel else "completed"
        details = {}
        if problem:
            details["status_details"] = {"type": "failed", "error": error_body(problem, self.c.lang)}
        if function is None:
            part = {"type": "output_audio", "transcript": self.text}
            await self.c.emit("response.output_audio.done", **self.coords)
            if self.spoken:
                await self.c.emit("response.output_audio_transcript.done", **self.coords, transcript=self.text)
            await self.c.emit("response.content_part.done", **self.coords, part=part)
            self.message.update(status="completed" if status == "completed" else "incomplete", content=[part])
        item = function or self.message
        await self.c.emit("response.output_item.done", response_id=self.id, output_index=0, item=item)
        await self.c.emit("response.done", response=dict(self.base, status=status, output=[item], **details))
        self.c.current = None


class Channel:
    def __init__(self, ws, services, target, lang="de"):
        self.ws, self.s, self.model, self.lang = ws, services, target, lang
        self.target = "hermes" if target == COMPANION else target
        self.sid = ident("sess")
        self.current = None
        self.first = None
        self.info = {"id": self.sid, "type": "realtime", "object": "realtime.session", "model": target,
                     "output_modalities": ["audio"], "audio": {
                         i: {"format": {"type": "audio/pcm", "rate": RATE}} for i in ("input", "output")}}
        self.autoreply = True

    async def emit(self, kind, **fields):
        await self.ws.send_json({"type": kind, "event_id": ident("event"), **fields})

    def options(self, e):
        # No tool, voice sample, persona or prompt from the client is ever forwarded to Haru.
        try:
            session = e["session"]
            if session.get("model", self.model) not in (self.model, "higurashi-ai/Haru-4B" if self.model == DIRECT else self.model):
                raise Problem("Modellwechsel innerhalb des Anrufs ist nicht erlaubt")
            for direction in ("input", "output"):
                side = session.get("audio", {}).get(direction, {})
                fmt = side.get("format", session.get(direction + "_audio_format", {}))
                if isinstance(fmt, str):
                    fmt = {"type": fmt}
                if fmt.get("type", "audio/pcm") not in ("audio/pcm", "pcm16") or \
                        fmt.get("rate", side.get("sample_rate_hz", RATE)) != RATE:
                    raise Problem("Erwartet wird PCM16 mit 24000 Hz")
            detection = session.get("audio", {}).get("input", {}).get("turn_detection") or {}
            self.autoreply = detection.get("create_response", True) is not False
        except (KeyError, AttributeError, TypeError) as exc:
            raise Problem("Ungültige Audio-Konfiguration") from exc

    async def run(self):
        await self.emit("session.created", session=self.info)
        first = await self.ws.receive(timeout=12)
        if first.type != WSMsgType.TEXT:
            return
        # session.update is optional in the OpenAI protocol. The defaults match the only supported format.
        self.first = unpack(first.data)
        configured = self.first["type"] == "session.update"
        if configured:
            self.options(self.first)
            self.first = None
        if self.model == DIRECT and not self.s.cfg.haru:
            raise Problem("Direktgespräch ist deaktiviert", 503)
        if self.model == DIRECT and self.s.haru_lock.locked():
            raise Problem("Haru führt schon ein Gespräch", 409, "conversation_in_progress")
        if configured:
            await self.emit("session.updated", session=self.info)
        if self.model == DIRECT:
            async with self.s.haru_lock:
                self.s.frames = 0
                await self.dialogue()
        else:
            if not self.s.cfg.voice_enabled:
                raise Problem("Sprachdienst fehlt. Compose-Profil voice starten.", 503)
            if self.model == COMPANION and not self.s.cfg.haru:
                raise Problem("Direktgespräch ist deaktiviert", 503)
            if self.model != DELEGATE and self.target not in self.s.cfg.agents:
                raise Problem("Agent noch nicht eingerichtet", 503)
            if self.model == DELEGATE and self.autoreply:
                raise Problem("openwebui benötigt einen Open-WebUI-Anruf")
            await AgentCall(self).run()

    async def events(self):
        if self.first:
            yield self.first
        async for message in self.ws:
            if message.type != WSMsgType.TEXT:
                break
            yield unpack(message.data)

    async def incoming(self):
        async for e in self.events():
            kind = e["type"]
            if kind == "session.update":
                self.options(e)
                await self.emit("session.updated", session=self.info)
            elif kind == "response.cancel":
                if self.current and e.get("response_id", self.current.id) == self.current.id:
                    self.current.cancel = True
            elif kind == "conversation.item.truncate":
                if self.current and self.current.item_id == e.get("item_id"):
                    self.current.cancel = True
                await self.emit("conversation.item.truncated", item_id=e.get("item_id"),
                                audio_end_ms=e.get("audio_end_ms", 0), content_index=0)
            elif kind == "conversation.item.delete":
                await self.emit("conversation.item.deleted", item_id=e.get("item_id"))
                yield e
            elif kind == "conversation.item.create":
                item = e.get("item") or {}
                if not isinstance(item, dict):
                    raise Problem("Ungültige Nachricht")
                if item.get("type") == "function_call_output" and self.model == DELEGATE:
                    yield e
                # OWUI's text-only history and instructions have no matching Haru input.
            elif kind in ("input_audio_buffer.append", "input_audio_buffer.clear",
                          "input_audio_buffer.commit", "response.create"):
                yield e

    async def dialogue(self):
        try:
            async with self.s.http.ws_connect(self.s.cfg.haru, compress=0, max_msg_size=256 * 1024) as upstream:
                await upstream.send_json({"type": "start", "sample_rate": RATE, "max_seconds": self.s.cfg.seconds})
                msg = await upstream.receive(timeout=25)
                if msg.type != WSMsgType.TEXT:
                    raise Problem("Haru startet nicht", 502)
                started = unpack(msg.data)
                if started["type"] != "started" or started.get("sample_rate") != RATE or \
                        started.get("frame_samples") != FRAME // 2:
                    raise Problem("Haru lehnt den Start ab. Gesprächsplatz und VRAM prüfen.", 502)
                try:
                    await race(self.feed(upstream), self.hear(upstream))
                finally:
                    if not upstream.closed:
                        with contextlib.suppress(Exception):
                            async with asyncio.timeout(1):
                                await upstream.send_json({"type": "hang_up"})
        except WSServerHandshakeError as exc:
            if exc.status == 409:
                raise Problem("Haru führt schon ein Gespräch", 409, "conversation_in_progress") from exc
            raise Problem(f"Haru-WebSocket HTTP {exc.status}. Loopback und Port prüfen.", 502) from exc
        except (ClientError, TimeoutError) as exc:
            raise Problem("Haru ist nicht erreichbar. speech.cpp und Port 8890 prüfen.", 502, "haru_offline") from exc

    async def feed(self, upstream):
        # Clock drives Haru even when the browser mutes capture. One PCM frame every
        # 3200/24000 s. Clients may speak while Haru still starts, so a backlog is allowed and
        # then sent at double speed. That keeps the first words and removes the latency again.
        buf, ready = bytearray(), asyncio.Event()

        async def receive():
            async for event in self.incoming():
                if event["type"] == "input_audio_buffer.append":
                    buf.extend(decode(event))
                    if len(buf) > BACKLOG:
                        raise Problem("Audioeingang zu schnell oder Verbindung gestaut", 429)
                    if len(buf) >= FRAME:
                        ready.set()
                elif event["type"] == "input_audio_buffer.clear":
                    buf.clear()
                    await self.emit("input_audio_buffer.cleared")

        async def send():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(ready.wait(), .35)
            deadline = time.monotonic()
            while True:
                block = bytes(buf[:FRAME])
                del buf[:FRAME]
                await upstream.send_bytes(block.ljust(FRAME, b"\0"))
                deadline += 3200 / RATE / (2 if len(buf) > 3 * FRAME else 1)
                now = time.monotonic()
                if deadline + .8 < now:
                    raise Problem("Audioausgabe zu langsam", 503)
                await asyncio.sleep(max(0, deadline - now))

        await race(receive(), send())

    async def hear(self, upstream):
        text = ""
        quiet = 0
        suppressed = False
        while True:
            msg = await upstream.receive(timeout=12)
            if msg.type == WSMsgType.TEXT:
                e = unpack(msg.data)
                if e["type"] == "text":
                    text = (text + str(e.get("text", "")))[:4096]
                if e["type"] == "end":
                    if self.current:
                        await self.current.finish()
                    return
                if e["type"] == "error":
                    if "max_seconds" in msg.data or "out_of_range" in msg.data:
                        if self.current:
                            await self.current.finish()
                        raise Problem("Gesprächsdauer erreicht. Neuen Anruf starten.", 400, "max_seconds")
                    raise Problem("Haru hat das Gespräch beendet. Status in speech.cpp prüfen.", 502)
            elif msg.type == WSMsgType.BINARY:
                if len(msg.data) != FRAME:
                    raise Problem("Falsche Haru-Framegröße", 502)
                self.s.frames += 1
                active = bool(text.strip()) or audioop.rms(msg.data, 2) >= self.s.cfg.level
                quiet = 0 if active else quiet + 1
                if self.current and self.current.cancel:
                    await self.current.finish()
                    suppressed = True
                if quiet >= 3:
                    suppressed = False
                if active and not self.current and not suppressed:
                    await Response(self).begin()
                if self.current:
                    await self.current.sound(msg.data, text)
                    if quiet >= 3 or len(self.current.text) >= 16000:
                        await self.current.finish()
                text = ""
            else:
                raise Problem("Verbindung zu Haru unterbrochen", 502)


class AgentCall:
    """Speech recognition -> one explicit destination -> spoken answer.
    This path never listens to the output of the Haru model.
    """
    def __init__(self, channel):
        self.c = channel
        self.turn = Turn(channel.s, channel.target)
        self.phrase = None
        self.pending = {}
        self.calls = {}
        self.queue = asyncio.Queue(2)
        self.talking = False
        self.busy = False
        self.count = 0
        self.reset()

    def reset(self):
        self.raw = bytearray()
        self.tail = bytearray()
        self.item = None
        self.quiet = self.loud = 0
        self.blocked = False

    async def run(self):
        try:
            await race(self.receive(), self.work())
        finally:
            self.drop_phrase()

    def drop_phrase(self):
        if self.phrase:
            self.phrase.cancel()
            self.phrase = None

    async def receive(self):
        async for e in self.c.incoming():
            kind = e["type"]
            if kind == "input_audio_buffer.append":
                data = decode(e)
                if not self.busy and not self.talking:
                    self.tail.extend(data)
                    while len(self.tail) >= CHUNK and not self.busy:
                        frame = bytes(self.tail[:CHUNK])
                        del self.tail[:CHUNK]
                        await self.capture(frame)
            elif kind == "input_audio_buffer.clear":
                if self.item:
                    await self.transcript(self.item, "")
                self.reset()
                await self.c.emit("input_audio_buffer.cleared")
            elif kind == "input_audio_buffer.commit" and self.item:
                await self.commit()
            elif kind == "conversation.item.delete":
                # A client that discards a transcript will not request a response for it.
                item_id = e.get("item_id")
                if isinstance(item_id, str) and self.pending.pop(item_id, None) is not None and self.queue.empty():
                    self.busy = self.talking
                    self.drop_phrase()
            elif kind == "conversation.item.create":
                item = e["item"]
                cid = item.get("call_id")
                if isinstance(cid, str) and cid in self.calls and self.calls[cid] is None:
                    try:
                        payload = json.loads(item["output"])
                        answer = payload.get("answer", "")
                        if not isinstance(answer, str):
                            raise ValueError
                        if payload.get("status") != "completed" or not answer.strip():
                            answer = "Keine abgeschlossene Antwort. Bitte im Chat nachsehen."
                        self.calls[cid] = answer[:32000]
                    except (ValueError, KeyError, TypeError, AttributeError) as exc:
                        raise Problem("Ungültiges Chat-Ergebnis") from exc
            elif kind == "response.create":
                options = e.get("response") or {}
                meta = options.get("metadata") or {} if isinstance(options, dict) else None
                if not isinstance(meta, dict):
                    raise Problem("Ungültige Nachricht")
                item_id, cid = meta.get("input_item_id"), meta.get("call_id")
                if isinstance(item_id, str) and item_id in self.pending:
                    await self.dispatch(item_id, self.pending.pop(item_id))
                elif isinstance(cid, str) and self.calls.get(cid):
                    self.enqueue("speak", self.calls.pop(cid), {"call_id": cid})
                elif "status" in meta:
                    # Do not synthesize arbitrary status instructions.
                    r = Response(self.c, {"status": str(meta["status"])[:40]})
                    if not self.c.current:
                        await r.begin()
                        await r.finish()

    async def capture(self, frame):
        high = audioop.rms(frame, 2) >= self.c.s.cfg.vad
        self.quiet = 0 if high else self.quiet + 1
        self.loud = self.loud + 1 if high else 0
        if self.blocked:
            if self.quiet >= 16:
                self.reset()
            return
        self.raw.extend(frame)
        if not self.item:
            if len(self.raw) > 6 * CHUNK:
                del self.raw[:-6 * CHUNK]
            if self.loud >= 3:
                self.item = ident("item")
                await self.c.emit("input_audio_buffer.speech_started", item_id=self.item, audio_start_ms=0)
        elif self.quiet >= 16:
            await self.commit()
        elif len(self.raw) >= 30 * RATE * 2:
            # Never execute part of a truncated command.
            await self.transcript(self.item, "", problem=Problem("Sprachaufnahme zu lang"))
            self.reset()
            self.blocked = True

    async def commit(self):
        iid = self.item
        await self.c.emit("input_audio_buffer.speech_stopped", item_id=iid,
                          audio_end_ms=len(self.raw) // 48)
        await self.c.emit("input_audio_buffer.committed", item_id=iid, previous_item_id=None)
        self.enqueue("asr", bytes(self.raw), iid)
        if self.c.model == COMPANION:
            # Recognition takes a moment anyway. Haru prepares its phrase meanwhile.
            self.drop_phrase()
            self.phrase = asyncio.create_task(waiting_phrase(self.c.s, bytes(self.raw)))
        self.busy = True
        self.reset()

    def enqueue(self, what, data, extra):
        if self.queue.full():
            raise Problem("Vorherige Anfrage läuft noch", 429)
        self.queue.put_nowait((what, data, extra))

    async def transcript(self, iid, content, problem=None):
        if problem:
            await self.c.emit("conversation.item.input_audio_transcription.failed", item_id=iid,
                              content_index=0, error={"message": translate(str(problem), self.c.lang)})
        else:
            await self.c.emit("conversation.item.input_audio_transcription.completed", item_id=iid,
                              content_index=0, transcript=content)

    async def dispatch(self, iid, text):
        meta = {"input_item_id": iid}
        if self.c.model == DELEGATE:
            if len(self.calls) >= 32:
                raise Problem("Zu viele offene Anfragen")
            cid = ident("call")
            self.calls[cid] = None
            r = Response(self.c, meta)
            await r.begin(audio=False)
            await r.finish({"type": "function_call", "status": "completed", "call_id": cid, "id": r.item_id,
                            "name": "generate_chat_completion",
                            "arguments": json.dumps({"request": text}, ensure_ascii=False)})
            self.busy = False
        else:
            self.busy = True
            self.enqueue("ask", text, meta)

    async def work(self):
        while True:
            what, data, extra = await self.queue.get()
            if what == "asr":
                try:
                    text = await self.c.s.transcribe(wav_bytes(data))
                except Problem as problem:
                    # One failed request must not end the call. The caller can simply speak again.
                    log.warning("Transkription fehlgeschlagen (%s)", problem.code)
                    self.busy = False
                    self.drop_phrase()
                    await self.transcript(extra, "", problem=problem)
                    continue
                if text and not self.c.autoreply:
                    self.pending[extra] = text
                await self.transcript(extra, text)
                if text and self.c.autoreply:
                    await self.dispatch(extra, text)
                elif not text:
                    self.busy = False
                    self.drop_phrase()
                continue
            self.busy = self.talking = True
            try:
                if what == "ask":
                    data = await self.ask(data)
                await self.read_answer(data, extra)
            except Problem as problem:
                # Report the failed turn and keep listening. The request is never repeated automatically.
                log.warning("Antwort von %s fehlgeschlagen (%s)", self.c.model, problem.code)
                if not self.c.current:
                    await Response(self.c, extra).begin()
                await self.c.current.finish(problem=problem)
            finally:
                self.reset()
                self.drop_phrase()
                self.talking = self.busy = False

    async def ask(self, text):
        phrase = self.phrase
        if not phrase:
            return await self.turn.ask(text)
        answer = asyncio.create_task(self.turn.ask(text))
        try:
            await asyncio.wait({answer, phrase}, return_when=asyncio.FIRST_COMPLETED)
            if not answer.done() and not phrase.cancelled() and (pcm := phrase.result()):
                # Without a transcript, clients do not store the phrase as part of the answer.
                r = Response(self.c, spoken=False)
                await r.begin()
                await self.play(r, pcm)
                await r.finish()
            return await answer
        finally:
            answer.cancel()
            await asyncio.gather(answer, return_exceptions=True)

    async def play(self, r, pcm, text=""):
        start = time.monotonic()
        for offset in range(0, len(pcm), CHUNK * 2):
            if r.cancel:
                break
            await r.sound(pcm[offset:offset + CHUNK * 2], text if not offset else "")
            await asyncio.sleep(max(0, start + min(offset + CHUNK * 2, len(pcm)) / 48000 - time.monotonic()))

    async def read_answer(self, answer, meta):
        r = Response(self.c, meta)
        await r.begin()
        if len(answer) > 2400:
            answer = answer[:2350].rsplit(" ", 1)[0] + " … Die Antwort wurde zum Vorlesen gekürzt."
        # Short blocks reduce time to first audio and allow cancellation during playback.
        answer = answer.strip()
        while answer and not r.cancel:
            cut = len(answer)
            if cut > 320:
                cut = max(answer.rfind(mark, 0, 320) for mark in (". ", "! ", "? ", "\n"))
                if cut < 65:
                    cut = answer.rfind(" ", 0, 320)
                cut = cut + 1 if cut > 0 else 320
            phrase, answer = answer[:cut], answer[cut:].lstrip()
            pcm = await self.c.s.speak(phrase.strip())
            await self.play(r, pcm, phrase.strip() + (" " if answer else ""))
        await r.finish()


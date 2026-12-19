"""Short, independent Haru conversations with prerecorded speech, faster than real time."""
import asyncio
import audioop
import contextlib
import json
import logging
import re

from aiohttp import ClientError, WSMsgType, WSServerHandshakeError

from services import Problem

log = logging.getLogger("bridge")
RATE = 24000
FRAME = 3200 * 2
SILENCE = bytes(FRAME)
ANSWER_FRAMES = 20 * RATE * 2 // FRAME
# Left to itself, Haru invents an answer ("Ja, das Wetter ist sehr schön"). In this role it asks for patience.
WAITING = {"language": "de", "backchannel": "high",
           "persona": "Hört aufmerksam zu und sagt immer nur ganz kurz „Moment, ich schau mal nach.“ oder „Einen Augenblick.“"}
PATIENCE = re.compile(r"moment|augenblick|sekunde|nachschau|nachseh|nachguck|(schau|guck|seh)\w*.{0,12}\bnach\b", re.I)
WAIT_FRAMES, PHRASE_FRAMES, HEARD = 45, 30, 5 * RATE * 2


def _event(msg):
    if msg.type == WSMsgType.TEXT:
        try:
            event = json.loads(msg.data)
            if isinstance(event, dict):
                if event.get("type") == "error":
                    raise Problem("Haru hat die Anfrage abgelehnt", 502, "haru_error")
                return event
        except (ValueError, RecursionError):
            pass
    raise Problem("Haru hat die Verbindung beendet oder ungültig geantwortet", 502, "bad_dialogue")


async def _frame(ws, s):
    # A speech.cpp step may send text tokens before its single binary PCM frame.
    parts = []
    size = 0
    while True:
        msg = await ws.receive()
        if msg.type == WSMsgType.BINARY:
            if len(msg.data) != FRAME:
                raise Problem("Falsche Haru-Framegröße", 502, "bad_audio")
            s.frames += 1
            return "".join(parts), msg.data
        event = _event(msg)
        part = event.get("text")
        if event.get("type") != "text" or not isinstance(part, str):
            raise Problem("Unerwartetes Haru-Ereignis", 502, "bad_dialogue")
        size += len(part)
        if size > 4096 or len(parts) >= 64:
            raise Problem("Haru liefert zu viele Textdaten", 502, "bad_dialogue")
        parts.append(part)


@contextlib.asynccontextmanager
async def _conversation(s, seconds, **options):
    """Open the one speech.cpp dialogue slot and leave it free again."""
    async with s.http.ws_connect(s.cfg.haru, compress=0, max_msg_size=256 * 1024) as ws:
        try:
            await ws.send_json({"type": "start", "sample_rate": RATE, "max_seconds": seconds, "speak_first": False, **options})
            event = _event(await ws.receive())
            if event.get("type") != "started" or event.get("sample_rate") != RATE or event.get("frame_samples") != FRAME // 2:
                raise Problem("Haru hat kein passendes Gespräch gestartet", 502, "bad_dialogue")
            yield ws
        finally:
            if not ws.closed:
                with contextlib.suppress(Exception):
                    async with asyncio.timeout(1):
                        await ws.send_json({"type": "hang_up"})


def _frames(pcm):
    return [pcm[offset:offset + FRAME].ljust(FRAME, b"\0") for offset in range(0, len(pcm), FRAME)]


async def _exchange(ws, s, pcm, seconds):
    # Prompt produces frame zero. No real-time pacing is necessary for prerecorded audio.
    first, _ = await _frame(ws, s)
    reply = [first]
    for frame in _frames(pcm):
        await ws.send_bytes(frame)
        token, _ = await _frame(ws, s)
        reply.append(token)
    has_text = bool("".join(reply).strip())
    quiet = 0
    available = seconds * RATE * 2 // FRAME - s.frames
    for _ in range(min(ANSWER_FRAMES, available)):
        await ws.send_bytes(SILENCE)
        token, sound = await _frame(ws, s)
        reply.append(token)
        has_text = has_text or bool(token.strip())
        quiet = 0 if token.strip() or audioop.rms(sound, 2) >= s.cfg.level else quiet + 1
        if has_text and quiet >= 8:
            break
    # Haru marks pauses with extra spaces.
    answer = " ".join("".join(reply).split())
    if not answer:
        raise Problem("Haru hat keine Textantwort geliefert", 502, "haru_no_answer")
    return answer


async def _phrase(ws, s, pcm):
    """Return the first utterance that asks for patience, or nothing."""
    await _frame(ws, s)
    question = _frames(pcm)
    text, sound, quiet = "", [], 0
    for frame in question + [SILENCE] * WAIT_FRAMES:
        await ws.send_bytes(frame)
        token, data = await _frame(ws, s)
        active = bool(token.strip()) or audioop.rms(data, 2) >= s.cfg.level
        quiet = 0 if active else quiet + 1
        if sound or active:
            text += token
            sound.append(data)
        if sound and (quiet >= 3 or len(sound) >= PHRASE_FRAMES):
            if PATIENCE.search(text):
                return b"".join(sound)
            text, sound = "", []
    return b""


async def waiting_phrase(s, pcm):
    """Haru hears the end of the request and bridges the wait. A call never fails because of it."""
    if not s.cfg.haru or s.haru_lock.locked():
        return b""
    async with s.haru_lock:
        s.frames = 0
        try:
            async with asyncio.timeout(110), _conversation(s, 30, **WAITING) as ws:
                return await _phrase(ws, s, pcm[-HEARD:])
        except (Problem, ClientError, TimeoutError, OSError) as exc:
            log.warning("Haru überbrückt die Wartezeit nicht (%s)", type(exc).__name__)
            return b""


async def ask_haru(s, text: str) -> str:
    """Reserve the one speech.cpp dialogue slot for one question, without retries."""
    if not isinstance(text, str) or not text.strip() or len(text) > 400:
        raise Problem("Die Frage an Haru muss 1 bis 400 Zeichen lang sein")
    if not s.cfg.haru:
        raise Problem("Haru ist deaktiviert", 503, "not_configured")
    if s.haru_lock.locked():
        raise Problem("Haru führt schon ein Gespräch", 409, "conversation_in_progress")
    async with s.haru_lock:
        s.frames = 0
        try:
            async with asyncio.timeout(55):
                pcm = await s.speak(text.strip())
                if not pcm or len(pcm) % 2:
                    raise Problem("Piper liefert keine gültigen Audiodaten", 502, "bad_audio")
                seconds = min(s.cfg.seconds, 55)
                if len(pcm) > 30 * RATE * 2:
                    raise Problem("Die gesprochene Frage ist länger als 30 Sekunden", 413, "question_too_long")
                if 1 + (len(pcm) + FRAME - 1) // FRAME + 8 > seconds * RATE * 2 // FRAME:
                    raise Problem("Für die Frage und Antwort ist die Gesprächsdauer zu kurz", 413, "question_too_long")
                async with _conversation(s, seconds) as ws:
                    return await _exchange(ws, s, pcm, seconds)
        except WSServerHandshakeError as exc:
            if exc.status == 409:
                raise Problem("Haru führt schon ein Gespräch", 409, "conversation_in_progress") from exc
            raise Problem(f"Haru-WebSocket HTTP {exc.status}", 502, "haru_offline") from exc
        except TimeoutError as exc:
            raise Problem("Zeitlimit für die Haru-Antwort erreicht", 504, "haru_timeout") from exc
        except (ClientError, OSError) as exc:
            raise Problem("Verbindung zu Haru fehlgeschlagen", 502, "haru_offline") from exc

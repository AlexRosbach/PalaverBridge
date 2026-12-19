"""Bounded Wyoming TCP endpoint for the native Home Assistant integration.

Wyoming has no authentication. Only speech and optionally Haru are reachable.
No credentials, agent selection or home-control instructions cross this API.
"""
import asyncio
import io
import json
import logging
import wave
from contextlib import suppress

_LOG = logging.getLogger(__name__)
MAX_JSON = 32 * 1024
MAX_CHUNK = 256 * 1024
MAX_SECONDS = 120
OUTPUT = {"rate": 24000, "width": 2, "channels": 1}


class InvalidEvent(Exception):
    pass


def _dialogue(cfg):
    return bool(getattr(cfg, "wyoming_dialogue", False) and getattr(cfg, "haru", ""))


def _info(cfg):
    def artifact(name, description, **attributes):
        return dict(name=name, description=description, version=None, installed=True,
                    attribution={"name": "PalaverBridge", "url": ""}, **attributes)

    def model(name, description):
        return artifact(name, description, languages=["de", "de-DE"])

    asr = artifact("PalaverBridge STT", "Deutsche Spracherkennung",
                   models=[model("palaverbridge-de", "Deutsch")],
                   requires_external_vad=True, supports_transcript_streaming=False)
    tts = artifact("PalaverBridge TTS", "Deutsche Sprachausgabe",
                   voices=[model("palaverbridge-de", "Deutsch (PalaverBridge)")],
                   supports_synthesize_streaming=False)
    handle = []
    if _dialogue(cfg):
        handle.append(artifact("PalaverBridge Haru", "Haru 4B",
                               models=[model("haru-4b", "Haru 4B")],
                               supports_home_control=False, supports_handled_streaming=False))
    return {"asr": [asr], "tts": [tts], "handle": handle, "intent": [], "wake": [],
            "mic": [], "snd": []}


def _object(raw):
    try:
        obj = json.loads(raw)
    except (ValueError, RecursionError):
        raise InvalidEvent from None
    if not isinstance(obj, dict):
        raise InvalidEvent
    return obj


async def _read(reader):
    # Both inline metadata and JSON directly after the header are valid.
    async with asyncio.timeout(15):
        try:
            line = await reader.readline()
        except ValueError:
            raise InvalidEvent from None
        if not line:
            raise EOFError
        header = _object(line)
        kind = header.get("type")
        data = header.get("data", {})
        size = header.get("data_length", 0)
        length = header.get("payload_length", 0)
        if (not isinstance(kind, str) or not isinstance(data, dict)
                or type(size) is not int or not 0 <= size <= MAX_JSON
                or type(length) is not int or not 0 <= length <= MAX_CHUNK
                or (length and kind != "audio-chunk")):
            raise InvalidEvent
        if size:
            data.update(_object(await reader.readexactly(size)))
        return kind, data, await reader.readexactly(length)


async def _send(writer, kind, data=None, payload=b""):
    header = {"type": kind}
    if data:
        header["data"] = data
    if payload:
        header["payload_length"] = len(payload)
    writer.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
    if payload:
        writer.write(payload)
    async with asyncio.timeout(10):
        await writer.drain()


def _text(data, maximum):
    text = data.get("text")
    if not isinstance(text, str) or not 0 < len(text.strip()) <= maximum:
        raise InvalidEvent
    return text.strip()


def _rate(data):
    rate = data.get("rate")
    if (type(rate) is not int or not 8000 <= rate <= 48000
            or data.get("width") != 2 or data.get("channels") != 1):
        raise InvalidEvent
    return rate


async def _recording(reader):
    # Home Assistant supplies the endpoint detection and sends raw mono PCM16.
    async with asyncio.timeout(MAX_SECONDS + 15):
        kind, fmt, _ = await _read(reader)
        if kind != "audio-start":
            raise InvalidEvent
        rate = _rate(fmt)
        limit = min(MAX_SECONDS * 2 * rate, (8 << 20) - 44)
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setparams((1, 2, rate, 0, "NONE", "NONE"))
            total = 0
            while True:
                kind, chunk, payload = await _read(reader)
                if kind == "audio-stop" and total:
                    break
                total += len(payload)
                if (kind != "audio-chunk" or not payload or len(payload) % 2
                        or _rate(chunk) != rate or total > limit):
                    raise InvalidEvent
                wav.writeframesraw(payload)
        return buffer.getvalue()


async def _serve(services, reader, writer):
    while True:
        kind, data, _ = await _read(reader)
        if kind == "describe":
            await _send(writer, "info", _info(services.cfg))
        elif kind == "transcribe":
            wav = await _recording(reader)
            text = await services.transcribe(wav)
            await _send(writer, "transcript", {"text": text, "language": "de"})
        elif kind == "synthesize":
            pcm = await services.speak(_text(data, 2500))
            if not pcm or len(pcm) % 2:
                raise RuntimeError("PCM16")
            await _send(writer, "audio-start", OUTPUT)
            for offset in range(0, len(pcm), 4800):
                await _send(writer, "audio-chunk", OUTPUT, pcm[offset:offset + 4800])
            await _send(writer, "audio-stop")
        elif kind == "transcript" and _dialogue(services.cfg):
            from dialogue import ask_haru

            # Never forward the client-supplied context or dispatch to another target.
            answer = await ask_haru(services, _text(data, 400))
            await _send(writer, "handled", {"text": answer, "continue_conversation": False})
        elif kind != "select-program":
            raise InvalidEvent


async def start_wyoming(services, bind, port) -> asyncio.Server:
    """Listen on the private address validated by Config. Empty bind is disabled."""
    if not bind:
        raise ValueError("WYOMING_BIND_IP fehlt")
    clients = asyncio.Semaphore(8)

    async def connected(reader, writer):
        try:
            allowed = getattr(services.cfg, "wyoming_client", "")
            peer = writer.get_extra_info("peername")
            if clients.locked() or (allowed and (not peer or peer[0] != str(allowed))):
                return
            async with clients, asyncio.timeout(300):
                await _serve(services, reader, writer)
        except (EOFError, OSError):
            return
        except Exception as exc:
            if isinstance(exc, InvalidEvent):
                code, message = "invalid-event", "Ungültige Wyoming-Anfrage."
            else:
                _LOG.warning("Wyoming-Dienstfehler (%s)", type(exc).__name__)
                code, message = "service-error", "Sprachdienst nicht verfügbar."
            with suppress(OSError):
                await _send(writer, "error", {"text": message, "code": code})
        finally:
            writer.close()
            with suppress(OSError):
                async with asyncio.timeout(2):
                    await writer.wait_closed()

    return await asyncio.start_server(connected, bind, port, limit=MAX_JSON, backlog=16)

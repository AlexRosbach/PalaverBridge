"""Loopback-only German voice worker. All inference is local on CPU."""
import asyncio
import hashlib
import hmac
import io
import logging
import os
import tempfile
import wave
from pathlib import Path
from urllib.request import urlopen

from aiohttp import web

log = logging.getLogger("voice")
ROOT = Path("/models")
WHISPER = "Systran/faster-whisper-base/resolve/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"
PIPER = ("rhasspy/piper-voices/resolve/0ca208afc2a2ee102b1e961e72e0a7e4907be3d0/"
         "de/de_DE/thorsten/medium")
VOICE = "de_DE-thorsten-medium.onnx"
FILES = (
    (WHISPER, "config.json", None),
    (WHISPER, "tokenizer.json", None),
    (WHISPER, "vocabulary.txt", None),
    (WHISPER, "model.bin", "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"),
    (PIPER, VOICE + ".json", None),
    (PIPER, VOICE, "fd270eb3d1ebf91d763f8a0f949b1b1bebdfefaea18c3aaf8577dd34536e064f"),
)
MAX_UPLOAD = 8 * 1024**2
MAX_SECONDS = 120
MAX_TEXT = 2500


def fetch_models():
    """Fetch missing files only. Do not query the hub at inference time."""
    for repo, filename, checksum in FILES:
        dest = ROOT / filename
        if not dest.is_file():
            log.info("Modell-Download: %s", filename)
            with tempfile.TemporaryDirectory(dir=ROOT) as folder:
                tmp = Path(folder) / filename
                # Fixed HTTPS origin with a pinned revision, no caller-supplied URL.
                url = f"https://huggingface.co/{repo}/{filename}"
                with urlopen(url, timeout=120) as src, tmp.open("wb") as stream:  # nosec B310
                    while block := src.read(1024 * 1024):
                        stream.write(block)
                with tmp.open("rb") as stream:
                    if checksum and hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
                        raise ValueError(f"Download beschädigt: {filename}")
                tmp.replace(dest)
        elif checksum:
            with dest.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
                    raise ValueError(f"Datei beschädigt: {dest}. Entfernen und erneut starten.")


class InvalidAudio(ValueError):
    pass


def decode(raw):
    """Use only media containers, never a playlist or a remote URL."""
    import av
    import numpy as np

    if raw[:4] in (b"RIFF", b"RF64") and raw[8:12] == b"WAVE":
        fmt = "wav"
    elif raw.startswith(b"\x1aE\xdf\xa3"):
        fmt = "matroska"  # includes WebM
    elif raw.startswith(b"OggS"):
        fmt = "ogg"
    elif raw.startswith(b"fLaC"):
        fmt = "flac"
    elif raw[4:8] == b"ftyp":
        fmt = "mov"  # MP4, M4A
    elif raw.startswith(b"ID3") or (len(raw) > 1 and raw[0] == 255 and raw[1] >= 224):
        fmt = "mp3"
    else:
        raise InvalidAudio
    pcm = bytearray()
    convert = av.AudioResampler(format="s16", layout="mono", rate=16000)

    def push(frame):
        for chunk in convert.resample(frame):
            pcm.extend(chunk.to_ndarray().tobytes())
            if len(pcm) > MAX_SECONDS * 32000:
                raise InvalidAudio

    try:
        with av.open(io.BytesIO(raw), format=fmt, options={"protocol_whitelist": "pipe"}) as media:
            if not media.streams.audio:
                raise InvalidAudio
            for frame in media.decode(audio=0):
                frame.pts = None
                push(frame)
            push(None)
    except (av.error.FFmpegError, ValueError, EOFError, IndexError) as exc:
        raise InvalidAudio from exc
    if not pcm:
        raise InvalidAudio
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0


class Engines:
    def __init__(self, threads):
        from faster_whisper import WhisperModel
        from piper_tts import PiperVoice

        self.whisper = WhisperModel(str(ROOT), device="cpu", compute_type="int8",
                                    cpu_threads=threads, local_files_only=True)
        self.piper = PiperVoice.load(str(ROOT / VOICE), use_cuda=False)

    def transcribe(self, raw):
        samples = decode(raw)
        segments, _ = self.whisper.transcribe(samples, language="de", beam_size=5,
                                              temperature=0, vad_filter=True,
                                              condition_on_previous_text=False)
        return "".join(segment.text for segment in segments).strip()

    def speak(self, text):
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            self.piper.synthesize_wav(text, wav)
        return output.getvalue()


def error(status, message):
    return web.json_response({"error": {"message": message}}, status=status)


def make_app(engines, token):
    if len(token) < 24 or not token.isascii() or any(ch.isspace() for ch in token):
        raise ValueError("VOICE_TOKEN benötigt mindestens 24 ASCII-Zeichen ohne Leerzeichen.")
    expected = f"Bearer {token}".encode("ascii")
    # Keep model access serialized within each engine. STT and TTS can overlap.
    stt_lock = asyncio.Lock()
    tts_lock = asyncio.Lock()

    @web.middleware
    async def guard(request, handler):
        if request.path != "/health":
            supplied = request.headers.get("Authorization", "").encode("utf-8", "surrogateescape")
            if not hmac.compare_digest(supplied, expected):
                return error(401, "Ungültiger Sprachdienst-Schlüssel.")
        try:
            return await handler(request)
        except web.HTTPRequestEntityTooLarge:
            return error(413, "Maximal 8 MiB je Anfrage.")
        except web.HTTPException:
            raise
        except InvalidAudio:
            return error(400, "Ungültige Audiodatei oder Aufnahme länger als 120 Sekunden.")
        except Exception as exc:
            log.error("Verarbeitungsfehler: %s", type(exc).__name__)
            return error(500, "Der lokale Sprachdienst konnte die Anfrage nicht verarbeiten.")

    async def health(_):
        return web.json_response({"status": "ok"})

    async def transcribe(request):
        if request.content_type != "multipart/form-data":
            return error(415, "Erwartet multipart/form-data.")
        if stt_lock.locked():
            return error(429, "Spracherkennung belegt.")
        async with stt_lock:
            try:
                form = await request.post()
            except (ValueError, KeyError, AssertionError):
                return error(400, "Ungültige Formulardaten.")
            part = form.get("file")
            if not isinstance(part, web.FileField):
                return error(400, "Audiodatei im Feld file fehlt.")
            if form.get("language", "de") not in ("de", "de-DE", "de_DE", ""):
                return error(400, "Dieser Sprachdienst erkennt Deutsch.")
            raw = await asyncio.to_thread(part.file.read, MAX_UPLOAD + 1)
            if not raw or len(raw) > MAX_UPLOAD:
                raise InvalidAudio
            text = await asyncio.to_thread(engines.transcribe, raw)
            return web.json_response({"text": text})

    async def speech(request):
        if request.content_type != "application/json":
            return error(415, "Erwartet application/json.")
        try:
            data = await request.json()
        except (ValueError, LookupError):
            return error(400, "Ungültiges JSON.")
        if not isinstance(data, dict) or not isinstance(data.get("input"), str):
            return error(400, "Erwartet Text im Feld input.")
        if (data.get("response_format", "wav") != "wav" or
                data.get("voice", "thorsten") != "thorsten" or data.get("model", "piper") != "piper"):
            return error(400, "Unterstützt nur piper, thorsten, wav.")
        text = data["input"].strip()
        if not text or len(text) > MAX_TEXT:
            return error(400, f"Erwartet 1 bis {MAX_TEXT} Zeichen.")
        if tts_lock.locked():
            return error(429, "Sprachausgabe belegt.")
        async with tts_lock:
            result = await asyncio.to_thread(engines.speak, text)
            return web.Response(body=result, content_type="audio/wav")

    app = web.Application(client_max_size=MAX_UPLOAD, middlewares=[guard])
    app.router.add_get("/health", health)
    app.router.add_post("/v1/audio/transcriptions", transcribe)
    app.router.add_post("/v1/audio/speech", speech)
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    key = os.environ.get("VOICE_TOKEN", "")
    if len(key) < 24:
        raise SystemExit("VOICE_TOKEN fehlt oder ist zu kurz.")
    fetch_models()
    workers = max(1, min(int(os.environ.get("VOICE_THREADS", "2")), 8))
    web.run_app(make_app(Engines(workers), key), host="127.0.0.1", port=8892, access_log=None)

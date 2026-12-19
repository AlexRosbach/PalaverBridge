"""Encode mono 24 kHz signed 16-bit little-endian PCM for the speech endpoint."""
import asyncio
from contextlib import suppress

from services import Problem, wav_bytes


_CODECS = {
    # MIME, fixed encoder options. No user-supplied values enter FFmpeg's arguments.
    "mp3": ("audio/mpeg", ("-c:a", "libmp3lame", "-b:a", "80k", "-f", "mp3")),
    "opus": ("audio/ogg", ("-c:a", "libopus", "-application", "voip", "-b:a", "40k", "-f", "opus")),
    "flac": ("audio/flac", ("-c:a", "flac", "-compression_level", "3", "-f", "flac")),
    "aac": ("audio/aac", ("-c:a", "aac", "-b:a", "64k", "-f", "adts")),
}
FORMATS = ("mp3", "wav", "pcm", "opus", "flac", "aac")
_TIMEOUT = 20
_slots = asyncio.Semaphore(2)


async def _run(pcm, options):
    process = await asyncio.create_subprocess_exec(
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-threads", "1", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "pipe:0",
        "-threads", "1", "-map_metadata", "-1", *options, "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={"PATH": "/usr/bin:/bin", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
    )
    # Keep draining the pipes after cancellation so wait() cannot deadlock on buffered data.
    io_task = asyncio.create_task(process.communicate(pcm))
    try:
        body, _ = await asyncio.wait_for(asyncio.shield(io_task), timeout=_TIMEOUT)
    finally:
        if process.returncode is None:
            with suppress(ProcessLookupError):
                process.kill()
            with suppress(OSError):
                await io_task
            await process.wait()
    if process.returncode != 0 or not body:
        raise Problem("FFmpeg konnte das Audio nicht konvertieren.", 502, "encoding_failed")
    return body


async def encode(pcm: bytes, fmt: str = "mp3") -> tuple[bytes, str]:
    if not isinstance(fmt, str) or fmt not in FORMATS:
        raise Problem("Ausgabeformat muss mp3, wav, pcm, opus, flac oder aac sein.")
    if not isinstance(pcm, bytes) or not pcm or len(pcm) % 2:
        raise Problem("Fehlendes oder unvollständiges PCM16-Audio.", 502, "bad_audio")
    if len(pcm) > 28 * 1024**2:
        raise Problem("Audioausgabe zu groß.", 502, "bad_audio")
    if fmt == "pcm":
        return pcm, "audio/pcm"
    if fmt == "wav":
        return wav_bytes(pcm), "audio/wav"
    if _slots.locked():
        raise Problem("Audiokonvertierung ausgelastet.", 429, "busy")
    mime, options = _CODECS[fmt]
    try:
        async with _slots:
            return await _run(pcm, options), mime
    except TimeoutError as exc:
        raise Problem("Zeitlimit bei der Audiokonvertierung.", 504, "encoding_timeout") from exc
    except OSError as exc:
        raise Problem("FFmpeg nicht verfügbar.", 503, "encoder_unavailable") from exc

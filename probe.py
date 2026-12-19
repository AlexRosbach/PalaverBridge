"""Readiness probe. An audio test must be requested explicitly."""
import argparse
import asyncio
import base64
import difflib
import os
import re
import sys

import aiohttp

ATTEMPTS = 3


def compare_speech(sentence, words):
    expected = re.findall(r"\w+", sentence.lower())
    actual = re.findall(r"\w+", words.lower())
    print("Sprachtest erwartet:", sentence)
    print("Sprachtest erkannt:", words)
    if expected != actual:
        print("Hinweis: Wortlaut weicht ab. Vor Gerätesteuerung mit eigenen Sätzen prüfen.")
    if not actual or difflib.SequenceMatcher(None, expected, actual).ratio() < 0.6:
        print("Zu geringe Übereinstimmung im Sprachtest.")
        return False
    return True


async def speech_round_trip(client, base, headers):
    """Piper varies every rendering slightly, so a single poor recognition proves no defect."""
    sentence = "Hallo, dies ist ein kurzer Sprachtest in Hamburg."
    for attempt in range(1, ATTEMPTS + 1):
        print(f"Sprachtest {attempt} von höchstens {ATTEMPTS}")
        async with client.post(base + "/v1/audio/speech", headers=headers,
                               json={"response_format": "wav", "input": sentence}) as r:
            r.raise_for_status()
            wav = await r.read()
        form = aiohttp.FormData()
        form.add_field("file", wav, filename="test.wav", content_type="audio/wav")
        async with client.post(base + "/v1/audio/transcriptions", headers=headers, data=form) as r:
            r.raise_for_status()
            words = (await r.json())["text"]
        if compare_speech(sentence, words):
            return True
    return False


async def check():
    p = argparse.ArgumentParser()
    p.add_argument("--health", action="store_true", help="Nur den eigenen HTTP-Prozess prüfen")
    p.add_argument("--haru", action="store_true", help="Eigenen Haru-Testanruf mit Stille führen")
    p.add_argument("--voice", action="store_true", help="Piper → WAV → Whisper testen")
    opts = p.parse_args()
    base = "http://" + os.getenv("BIND_IP", "127.0.0.1") + ":" + os.getenv("PORT", "8891")

    def headers(name):
        return {"Authorization": "Bearer " + os.getenv(name, "")}

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=75, connect=3)) as c:
        async with c.get(base + "/health") as r:
            r.raise_for_status()
        if opts.health:
            return 0
        async with c.get(base + "/api/status", headers=headers("UI_API_KEY")) as r:
            r.raise_for_status()
            info = await r.json()
        print("Bridge OK | Haru verfügbar:", info["haru"], "| Platz belegt:", info["busy"],
              "| STT/TTS:", info["voice"])
        print("Konfigurierte Ziele (kein Auftrag gesendet):",
              ", ".join(t for t, on in info["targets"].items() if on) or "keine")
        if opts.voice:
            if not await speech_round_trip(c, base, headers("AUDIO_API_KEY")):
                return 1
        if opts.haru:
            if info["busy"]:
                print("Anruf läuft bereits. Test verschoben.")
                return 1
            async with c.ws_connect(base + "/v1/realtime?model=haru-4b",
                                    headers=headers("BRIDGE_API_KEY")) as ws:
                for kind in ("session.created", "session.updated"):
                    msg = await ws.receive_json(timeout=8)
                    if msg.get("type") != kind:
                        print("Fehler beim Einrichten des Testanrufs.")
                        return 1
                    if kind == "session.created":
                        await ws.send_json({"type": "session.update", "session": {}})
                for _ in range(10):
                    await ws.send_json({"type": "input_audio_buffer.append",
                                        "audio": base64.b64encode(bytes(1920)).decode()})
                    await asyncio.sleep(.04)
                # The adapter suppresses silence, so its status counter checks actual
                # upstream binary frames including silence, not generated speech.
                for _ in range(28):
                    await asyncio.sleep(.5)
                    async with c.get(base + "/api/status", headers=headers("UI_API_KEY")) as r:
                        status = await r.json()
                    if status.get("busy") and status.get("frames", 0) >= 3:
                        print("Haru-WebSocket OK. Mindestens drei PCM-Blöcke zurückerhalten.")
                        return 0
                    if not status.get("busy"):
                        break
                print("Keine bestätigten Audio-Frames. Dienst, Port und GPU prüfen.")
                return 1
        return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(check()))
    except (aiohttp.ClientError, TimeoutError, ValueError, TypeError) as exc:
        print("Prüfung fehlgeschlagen:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)


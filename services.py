"""Fixed, operator-controlled endpoints. No caller-supplied URLs or session IDs."""
import asyncio
import audioop
import hmac
import io
import ipaddress
import json
import os
import secrets
import wave
from urllib.parse import urlsplit

import aiohttp

DIRECT = "haru-4b"
DELEGATE = "openwebui"
# Hermes answers every request. Haru only bridges the wait.
COMPANION = "haru-hermes"
TARGETS = ("hermes", "openclaw", "homeassistant", "llm")
SCOPE = {
    "BRIDGE_API_KEY": {DIRECT, DELEGATE, "haru"},
    "UI_API_KEY": {DIRECT, *TARGETS, "ui", "haru"},
    "ADMIN_API_KEY": {"admin"},
    "HARU_TARGET_KEY": {"haru"},
    "LLM_TARGET_KEY": {"llm"},
    "AUDIO_API_KEY": {"audio"},
    "HERMES_TARGET_KEY": {"hermes"},
    "OPENCLAW_TARGET_KEY": {"openclaw"},
    "HA_TARGET_KEY": {"homeassistant"},
}


class Problem(Exception):
    def __init__(self, message, status=400, code="invalid_request"):
        self.status, self.code = status, code
        super().__init__(message)


def checked_url(raw, protocols):
    if any(ord(x) < 33 or ord(x) > 126 or x == "\\" for x in raw):
        raise ValueError("Ungültige Dienstadresse")
    info = urlsplit(raw)
    if not info.hostname or info.scheme not in protocols or info.username is not None or info.password \
            or info.query or info.fragment or info.port == 0:
        raise ValueError("Ungültige Dienstadresse. Protokoll und Host angeben, ohne Anmeldedaten oder Parameter.")
    return raw.rstrip("/")


def setting(env, name, default, low, high):
    value = int(env.get(name, default))
    if not low <= value <= high:
        raise ValueError(f"{name} muss zwischen {low} und {high} liegen")
    return value


class Config:
    def __init__(self, env=None):
        e = os.environ if env is None else env
        self.source = dict(e)
        self.wyoming_bind = e.get("WYOMING_BIND_IP", "")
        if self.wyoming_bind:
            ip = ipaddress.IPv4Address(self.wyoming_bind)
            if ip.is_unspecified or ip.is_multicast or not (ip.is_private or ip in ipaddress.ip_network("100.64.0.0/10")):
                raise ValueError("WYOMING_BIND_IP erfordert eine einzelne interne IPv4-Adresse")
        client = e.get("WYOMING_CLIENT_IP", "")
        self.wyoming_client = str(ipaddress.IPv4Address(client)) if client else ""
        self.wyoming_port = setting(e, "WYOMING_PORT", 10300, 1, 65535)
        self.wyoming_dialogue = e.get("WYOMING_DIALOGUE") == "1"
        self.bind = e.get("BIND_IP", "127.0.0.1")
        self.port = setting(e, "PORT", 8891, 1, 65535)
        self.haru = checked_url(e.get("HARU_WS_URL", "ws://127.0.0.1:8890/v1/dialogue"), ("ws", "wss")) if e.get("HARU_WS_URL", "default") else ""
        self.seconds = setting(e, "HARU_MAX_SECONDS", 600, 5, 3600)
        self.level = setting(e, "HARU_RMS", 65, 1, 8000)
        self.vad = setting(e, "VAD_RMS", 430, 20, 12000)
        self.voice_url = checked_url(e.get("VOICE_URL", "http://127.0.0.1:8892/v1"), ("http", "https"))
        self.voice_key = e.get("VOICE_TOKEN", "")
        self.keys = {}
        for name, scopes in SCOPE.items():
            value = e.get(name, "")
            if not value and name != "BRIDGE_API_KEY":
                continue
            if len(value) < 24 or not value.isascii() or not value.isprintable() or " " in value:
                raise ValueError(f"{name} braucht mindestens 24 druckbare ASCII-Zeichen ohne Leerzeichen")
            if value in self.keys or value == self.voice_key:
                raise ValueError("Pro Berechtigung einen eigenen Schlüssel verwenden")
            self.keys[value] = scopes
        self.speech_apis = {}
        for prefix in ("STT", "TTS"):
            url, key = e.get(prefix + "_BASE_URL", ""), e.get(prefix + "_API_KEY", "")
            if url:
                if key and (key in self.keys or key == self.voice_key):
                    raise ValueError("Eigene Schlüssel für externe Sprachdienste verwenden")
                self.speech_apis[prefix] = checked_url(url, ("http", "https")), key
        self.stt_model = e.get("STT_MODEL") or "whisper-1"
        self.tts_model = e.get("TTS_MODEL") or "tts-1"
        self.tts_voice = e.get("TTS_VOICE") or "alloy"
        self.voice_enabled = bool(self.voice_key or len(self.speech_apis) == 2)
        self.agents = {}
        for target in TARGETS:
            prefix = "HA" if target == "homeassistant" else target.upper()
            url = e.get(prefix + ("_URL" if prefix == "HA" else "_BASE_URL"), "")
            token = e.get(prefix + ("_TOKEN" if prefix == "HA" else "_API_KEY"), "")
            if target == "llm" and not e.get("LLM_MODEL"):
                continue
            if not url or (not token and target != "llm"):
                continue
            if token and (token in self.keys or token == self.voice_key):
                raise ValueError("Zugriffsschlüssel der Bridge und Backend-Token müssen verschieden sein")
            self.agents[target] = (checked_url(url, ("http", "https")), token,
                                   e.get(prefix + "_MODEL", "hermes-agent" if target == "hermes" else "openclaw:main"))
        self.ha_agent = e.get("HA_AGENT_ID", "conversation.home_assistant")
        self.ha_language = e.get("HA_LANGUAGE", "de")

    def scopes(self, token):
        if not isinstance(token, str) or not token.isascii():
            return set()
        for key, roles in self.keys.items():
            if hmac.compare_digest(token, key):
                return roles
        return set()


def wav_bytes(pcm):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        w.writeframes(pcm)
    return buf.getvalue()


def to_pcm(data):
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            if w.getnchannels() != 1 or w.getsampwidth() != 2 or not 8000 <= w.getframerate() <= 96000:
                raise ValueError
            rate = w.getframerate()
            samples = w.readframes(w.getnframes())
            if not samples or len(samples) % 2:
                raise ValueError
            if rate == 24000:
                return samples
            return audioop.ratecv(samples, 2, 1, rate, 24000, None)[0]
    except (wave.Error, EOFError, ValueError, audioop.error) as exc:
        raise Problem("TTS lieferte kein Mono-PCM16-WAV", 502, "bad_audio") from exc


class Services:
    def __init__(self, cfg, http):
        self.cfg, self.http = cfg, http
        self.haru_lock = asyncio.Lock()
        self.frames = 0
        self.requests = asyncio.Semaphore(6)

    async def probe(self, url, expected=None):
        try:
            async with self.http.get(url, timeout=aiohttp.ClientTimeout(total=3),
                                     allow_redirects=False) as r:
                if r.status != 200:
                    return False
                if expected is None:
                    return True
                items = (await r.json(content_type=None)).get("data", [])
                return any(item.get("id", "").lower().split(":")[0] in (expected, "higurashi-ai/" + expected)
                           for item in items)
        except (aiohttp.ClientError, TimeoutError, ValueError, TypeError, AttributeError):
            return False

    async def status(self):
        parts = urlsplit(self.cfg.haru)
        root = ("https" if parts.scheme == "wss" else "http") + "://" + parts.netloc
        haru, voice = await asyncio.gather(self.probe(root + "/v1/models", DIRECT) if self.cfg.haru else asyncio.sleep(0, result=False),
                                         self.probe(self.cfg.voice_url.removesuffix("/v1") + "/health"))
        return {"haru": haru, "busy": self.haru_lock.locked(), "frames": self.frames if self.haru_lock.locked() else 0, "voice": bool((self.cfg.voice_key and voice) or len(self.cfg.speech_apis) == 2),
                "targets": {name: name in self.cfg.agents for name in TARGETS if name != "llm" or name in self.cfg.agents}}

    async def post(self, url, key, label, *, binary=False, headers=None, optional_key=False, **kwargs):
        if not key and not optional_key:
            raise Problem(f"{label} ist nicht konfiguriert", 503, "not_configured")
        if self.requests.locked():
            raise Problem("Zu viele gleichzeitige Aufträge", 429, "busy")
        h = dict(headers or {})
        if key:
            h["Authorization"] = f"Bearer {key}"
        async with self.requests:
            try:
                async with self.http.post(url, headers=h, allow_redirects=False,
                                          timeout=aiohttp.ClientTimeout(total=180, connect=6),
                                          **kwargs) as r:
                    if not 200 <= r.status < 300:
                        raise Problem(f"{label} antwortet mit HTTP {r.status}", 502, "upstream_error")
                    data = bytearray()
                    async for chunk in r.content.iter_chunked(65536):
                        data.extend(chunk)
                        if len(data) > (24 << 20 if binary else 2 << 20):
                            raise Problem("Antwort zu groß", 502, "upstream_error")
                    if binary:
                        return bytes(data)
                    obj = json.loads(data)
                    if isinstance(obj, dict):
                        return obj
                    raise ValueError
            except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
                raise Problem(f"{label} nicht erreichbar oder ungültige Antwort. Status vor Wiederholung prüfen.",
                              502, "upstream_error") from exc

    async def transcribe(self, data, filename="audio.wav"):
        form = aiohttp.FormData()
        form.add_field("file", data, filename=filename, content_type="application/octet-stream")
        form.add_field("language", "de")
        remote = self.cfg.speech_apis.get("STT")
        url, key = remote or (self.cfg.voice_url, self.cfg.voice_key)
        form.add_field("model", self.cfg.stt_model if remote else "whisper-1")
        result = await self.post(url + "/audio/transcriptions", key,
                                 "Spracherkennung", data=form, optional_key=bool(remote))
        if not isinstance(result.get("text"), str):
            raise Problem("Ungültige Transkription", 502)
        return result["text"].strip()

    async def speak(self, text):
        if not isinstance(text, str) or not 0 < len(text.strip()) <= 2500:
            raise Problem("Für die Sprachausgabe sind 1 bis 2500 Zeichen erlaubt")
        remote = self.cfg.speech_apis.get("TTS")
        url, key = remote or (self.cfg.voice_url, self.cfg.voice_key)
        data = await self.post(url + "/audio/speech", key, "Sprachausgabe",
                               binary=True, optional_key=bool(remote),
                               json={"input": text, "voice": self.cfg.tts_voice if remote else "thorsten",
                                     "model": self.cfg.tts_model if remote else "piper", "response_format": "wav"})
        return to_pcm(data)


class Turn:
    """One conversation per WebSocket. A stand-alone text request gets a fresh ID."""
    def __init__(self, services, target):
        self.s = services
        self.target = target
        self.uid = "voice-" + secrets.token_hex(16)
        self.conversation_id = None
        self.history = []

    async def ask(self, text):
        if self.target not in self.s.cfg.agents:
            raise Problem("Ziel noch nicht eingerichtet", 503, "not_configured")
        if not isinstance(text, str) or not 0 < len(text.strip()) <= 8000:
            raise Problem("Text muss 1 bis 8000 Zeichen lang sein")
        base, token, model = self.s.cfg.agents[self.target]
        try:
            if self.target == "homeassistant":
                body = {"text": text.strip(), "language": self.s.cfg.ha_language}
                if self.s.cfg.ha_agent:
                    body["agent_id"] = self.s.cfg.ha_agent
                if self.conversation_id:
                    body["conversation_id"] = self.conversation_id
                reply = await self.s.post(base + "/api/conversation/process", token, "Home Assistant", json=body)
                self.conversation_id = reply.get("conversation_id")
                response = reply["response"]
                content = response.get("speech", {}).get("plain", {}).get("speech")
                if response.get("response_type") == "error" or response.get("data", {}).get("failed"):
                    raise Problem("Home Assistant meldet einen Fehler oder eine unvollständige Ausführung. "
                                  "Gerätestatus prüfen.", 502, "ha_failed")
            else:
                body = {"model": model, "stream": False, "messages": [{"role": "user", "content": text.strip()}]}
                headers = {}
                if self.target == "hermes":
                    headers = {"X-Hermes-Session-Id": self.uid, "Idempotency-Key": secrets.token_hex(16)}
                elif self.target == "llm":
                    body["messages"] = self.history + body["messages"]
                else:
                    body["user"] = self.uid
                reply = await self.s.post(base + "/chat/completions", token, self.target,
                                          json=body, headers=headers, optional_key=self.target == "llm")
                content = reply["choices"][0]["message"]["content"]
                if isinstance(content, list):
                    content = "\n".join(x["text"] for x in content if x.get("type") == "text")
            if not isinstance(content, str) or not content.strip():
                raise ValueError
            if self.target == "llm":
                self.history = (body["messages"] + [{"role": "assistant", "content": content[:8000]}])[-16:]
            return content.strip()[:32000]
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            raise Problem("Keine lesbare Antwort. Auftrag vor Wiederholung prüfen.", 502, "upstream_error") from exc


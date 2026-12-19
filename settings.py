"""PalaverBridge runtime settings. No filesystem paths or frontend keys are editable."""
import json
import os
import tempfile
from pathlib import Path

from services import DELEGATE, DIRECT, Config, Problem

DEFAULTS = {
    "HARU_WS_URL": "ws://127.0.0.1:8890/v1/dialogue", "HARU_MAX_SECONDS": "600",
    "HARU_RMS": "65", "VAD_RMS": "430", "VOICE_URL": "http://127.0.0.1:8892/v1",
    "STT_BASE_URL": "", "STT_MODEL": "whisper-1", "TTS_BASE_URL": "",
    "TTS_VOICE": "alloy", "TTS_MODEL": "tts-1",
    "LLM_BASE_URL": "", "LLM_MODEL": "", "HERMES_BASE_URL": "", "HERMES_MODEL": "hermes-agent",
    "OPENCLAW_BASE_URL": "", "OPENCLAW_MODEL": "openclaw:main",
    "HA_URL": "", "HA_LANGUAGE": "de", "HA_AGENT_ID": "conversation.home_assistant",
}
PAIRS = {"VOICE_URL": "VOICE_TOKEN", "HA_URL": "HA_TOKEN",
         **{k + "_BASE_URL": k + "_API_KEY" for k in ("STT", "TTS", "LLM", "HERMES", "OPENCLAW")}}
SECRETS = frozenset(PAIRS.values())


def validate(changes):
    if not isinstance(changes, dict) or set(changes) - DEFAULTS.keys() - SECRETS:
        raise Problem("Unbekannte Einstellung")
    for key, value in changes.items():
        if not isinstance(value, str) or len(value) > (8192 if key in SECRETS else 1024) or \
                not value.isprintable() or value != value.strip():
            raise Problem(f"Ungültiger Wert für {key}")
        if key in SECRETS and value and (not value.isascii() or " " in value):
            raise Problem(f"Ungültiger Schlüssel für {key}")


def describe(cfg):
    values = {k: cfg.source.get(k, v) for k, v in DEFAULTS.items()}
    models = list(cfg.agents)
    if cfg.haru:
        models.append(DIRECT)
    if cfg.voice_enabled:
        models.append(DELEGATE)
    return {"values": values, "secrets": sorted(k for k in SECRETS if cfg.source.get(k)),
            "models": models, "bind_ip": cfg.bind, "port": cfg.port,
            "wyoming": f"{cfg.wyoming_bind}:{cfg.wyoming_port}" if cfg.wyoming_bind else ""}


def load(env=None):
    base = dict(os.environ if env is None else env)
    name = base.get("SETTINGS_PATH")
    if name and Path(name).is_file():
        saved = json.loads(Path(name).read_text(encoding="utf-8"))
        validate(saved)
        base.update(saved)
    return Config(base)


def update(config, changes):
    validate(changes)
    if not changes:
        return
    previous = describe(config)["values"]
    for url, secret in PAIRS.items():
        if url in changes and changes[url].rstrip("/") != previous[url].rstrip("/") and \
                config.source.get(secret) and secret not in changes:
            raise Problem(f"Ziel geändert. Bitte {secret} erneut eingeben oder den Schlüssel bewusst löschen.")
    try:
        candidate = Config({**config.source, **changes})
    except (ValueError, TypeError) as exc:
        raise Problem("Ungültige Adresse, Schlüssel oder Zahlenangabe. Bitte Eingaben prüfen.") from exc
    filename = config.source.get("SETTINGS_PATH")
    if not filename:
        raise Problem("SETTINGS_PATH für dauerhafte Einstellungen fehlt", 503)
    path = Path(filename)
    temp = None
    try:
        old = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        validate(old)
        with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as f:
            temp = f.name
            json.dump({**old, **changes}, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        temp = None
    except (OSError, ValueError) as exc:
        raise Problem("Einstellungen konnten nicht gespeichert werden. Datenvolume prüfen.", 503) from exc
    finally:
        if temp:
            Path(temp).unlink(missing_ok=True)
    config.__dict__ = candidate.__dict__


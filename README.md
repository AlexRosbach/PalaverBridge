<div align="center">

<img src="web/logo.svg" alt="VoxBridge logo" width="80" height="80" />

# VoxBridge

> **One gateway for local voice and chat.**

### Self-hosted speech, realtime calls and agent connections

[![Version](https://img.shields.io/badge/version-0.1.0-6366f1)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.12-0ea5e9)](Dockerfile)
[![PR validation](https://github.com/AlexRosbach/VoxBridge/actions/workflows/pr-validation.yml/badge.svg)](https://github.com/AlexRosbach/VoxBridge/actions/workflows/pr-validation.yml)
[![Deployment](https://img.shields.io/badge/Docker-Compose-0ea5e9)](compose.yaml)
[![Status](https://img.shields.io/badge/repository-private-22c55e)](SECURITY.md)

VoxBridge connects the voice interfaces you already use to local services. Select a chat model, speech recognition engine and voice independently. Run a direct speech.cpp conversation or route a request to an agent with its own permissions.

[Deutsch · Schnellstart](docs/Start-DE.md) · [Documentation](docs/README.md) · [API](docs/API.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md)

</div>

---

## VoxBridge at a Glance

### Keep your existing clients

| Client | Built-in transport | What you configure |
| --- | --- | --- |
| [Open WebUI](integrations/openwebui/README.md) | OpenAI-compatible Realtime WebSocket | API URL, scoped key, model and audio settings |
| [Home Assistant](integrations/homeassistant/README.md) | Wyoming Protocol | Host and port, then select the Assist services |
| [Hermes Agent](integrations/hermes/README.md) | OpenAI-compatible STT and TTS | Two audio providers and the audio-only key |
| [OpenClaw Talk](integrations/openclaw/README.md) | OpenAI relay or vLLM-compatible Talk driver | Gateway profile, URL and scoped key |
| OpenAI-compatible chat clients | Chat Completions, including SSE | Base URL, model alias and matching key |

### Choose who answers

- Talk directly to Haru through speech.cpp, with one live session at a time. No agent receives that audio.
- Let Open WebUI delegate a transcript to its selected chat model. Its existing chat settings continue to apply.
- Talk to a configured chat model, Hermes, OpenClaw or Home Assistant. For these conversations, speech recognition, text processing and playback happen in turns.
- Use the responsive web console in German or English, with a dark and a light theme, for microphone calls and text requests. Open **Settings** to manage endpoints and provider credentials. Installing a client extension is unnecessary.

## Product Screenshots

The screenshots below use isolated demonstration data and documentation IP ranges. No personal recordings, addresses or credentials are displayed.

| Voice calls and text | Provider settings |
| --- | --- |
| ![VoxBridge call console with a Home Assistant conversation](docs/screenshots/voxbridge-calls.png) | ![VoxBridge chat provider configuration](docs/screenshots/voxbridge-settings.png) |

| Light theme in German | Sign-in |
| --- | --- |
| ![VoxBridge call console in the light theme](docs/screenshots/voxbridge-light.png) | ![VoxBridge sign-in](docs/screenshots/voxbridge-login.png) |

<p align="center"><img src="docs/screenshots/voxbridge-mobile.png" alt="VoxBridge on a phone" width="260"></p>

## Quick Start

### Requirements

Linux with Docker Engine and Compose v2, a private repository checkout and at least one reachable backend. The bridge performs protocol conversion on the CPU. The optional German speech worker downloads about 211 MB of model data on first start, in addition to the container layers. Larger Whisper models are [optional](voice/README.md). Existing GPU services stay under your control.

### 1. Start VoxBridge

```bash
git clone git@github.com:AlexRosbach/VoxBridge.git
cd VoxBridge
sh init.sh --voice
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

This creates a restricted `.env` and binds HTTP to loopback. Use `sh init.sh --lan --voice` **instead of** the first initialization command for an isolated LAN. Set an explicit private IPv4 address if the host has multiple interfaces. The script refuses to overwrite an existing file. For a direct Haru conversation alone, omit `--voice`.

### 2. Connect a provider

Open [the settings page](http://127.0.0.1:8891/settings) on the host or through a tunnel. Retrieve `ADMIN_API_KEY` from the local `.env`. Choose **Language model** (German: **Sprachmodell**) and enter an OpenAI-compatible base URL ending in `/v1` and its exact model ID. If using the speech.cpp default, keep `ws://127.0.0.1:8890/v1/dialogue`. Clear this value to disable Haru.

Open [the call console](http://127.0.0.1:8891/) with `UI_API_KEY`. Microphone access requires HTTPS or localhost. See [deployment and updates](docs/Operations.md) for private LAN access, reverse proxying, storage and migration.

### 3. Check the deployment

```bash
docker compose exec bridge python probe.py
docker compose exec bridge python probe.py --voice
```

Run the second command once the voice worker is healthy. For a short test call using silent input, run `docker compose exec bridge python probe.py --haru` when Haru is free.

---

## Deployment Notes

- The HTTP gateway uses TCP 8891. The built-in voice worker uses loopback TCP 8892. Wyoming is off by default. Enable it on a protected interface and allow only Home Assistant.
- Setup is local by default. External providers receive the audio or text routed to them. Credentials in the settings volume are protected by file permissions and stored in plaintext.
- Use dedicated client keys. An agent request can trigger actions. Review tool grants in the receiving service before allowing other users to invoke it.
- Realtime here means WebSocket audio at 24 kHz. WebRTC, the Responses API and arbitrary OpenAI event types are outside the supported subset. See [the compatibility table](docs/API.md).

## Learn More

- [German quick start](docs/Start-DE.md) and [client guides](docs/README.md)
- [Compatibility and related projects](docs/Compatibility.md) with a checklist for your first end-to-end call
- [Security policy](SECURITY.md) and [third-party components](THIRD_PARTY_NOTICES.md)

## Docker Images

Compose builds `local/voxbridge` and `local/voxbridge-voice-de` from this repository. Images are tagged to match [VERSION](VERSION). CI builds, tests and scans both images natively on Linux amd64 and arm64. Images are not published yet, so no registry login is required.

## Development

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/check_project.py
ruff check .
node --test tests/web.test.mjs
python -m unittest discover -s tests -v
python -m unittest voice.test_voice -v
```

Install FFmpeg for the compressed audio tests. The worker image contains PyAV and the model libraries. See [testing and CI](docs/Development.md) for the browser and live service checks.

## Project status

Private initial release candidate. No redistribution license has been granted. Review [third-party components](THIRD_PARTY_NOTICES.md) before distributing builds.

## OpenAI-Assisted Development

Codex assisted with the protocol mappings, implementation, automated tests, interface and documentation. No OpenAI account or cloud inference is required to run the local configuration.

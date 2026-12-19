<div align="center">

<img src="web/logo.svg" alt="PalaverBridge logo" width="80" height="80" />

# PalaverBridge

> **One gateway for local voice and chat.**

### Self-hosted speech, realtime calls and agent connections

[![Version](https://img.shields.io/badge/version-0.1.0-6366f1)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e)](LICENSE)
[![PR validation](https://github.com/AlexRosbach/PalaverBridge/actions/workflows/pr-validation.yml/badge.svg)](https://github.com/AlexRosbach/PalaverBridge/actions/workflows/pr-validation.yml)
[![Deployment](https://img.shields.io/badge/Docker-Compose-0ea5e9)](compose.yaml)

PalaverBridge connects the voice interfaces you already use to services on your own network. Choose the chat model, speech recognition and voice independently, or let an agent answer with its own permissions.

[Deutscher Schnellstart](docs/schnellstart.md) · [Documentation](docs/README.md) · [API](docs/api.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md)

</div>

---

## At a Glance

### Keep your existing clients

| Client | Connection | Guide |
| --- | --- | --- |
| Open WebUI | Realtime voice calls | [Set up](docs/clients/open-webui.md) |
| Home Assistant | Assist over the Wyoming Protocol | [Set up](docs/clients/home-assistant.md) |
| Hermes Agent | Speech recognition and synthesis | [Set up](docs/clients/hermes.md) |
| OpenClaw Talk | Realtime voice calls | [Set up](docs/clients/openclaw.md) |
| OpenAI-compatible chat clients | Chat Completions, including streaming | [API](docs/api.md) |

### Choose who answers

- **Haru** holds a live conversation through speech.cpp. No agent receives that audio. [Run Haru-4B on your own server](docs/haru.md).
- **Your chat model** answers through any OpenAI-compatible API, or through the model selected in Open WebUI.
- **Hermes, OpenClaw or Home Assistant** answer with the tools and permissions you granted there.

### Use it from the browser

- Make calls and send text requests in German or English, with a dark and a light theme, on desktop and phone.
- Connect services, models and agents on the settings page. Stored keys are never sent back to the browser.

The built-in speech service understands and speaks **German** and runs on the CPU. You can replace recognition and synthesis with external services independently.

## Screenshots

The screenshots use demonstration data and documentation IP ranges.

| Voice calls and text | Provider settings |
| --- | --- |
| ![Call console with a Home Assistant conversation](docs/screenshots/palaverbridge-calls.png) | ![Chat provider configuration](docs/screenshots/palaverbridge-settings.png) |

| Light theme in German | First setup |
| --- | --- |
| ![Call console in the light theme](docs/screenshots/palaverbridge-light.png) | ![First setup with a new password](docs/screenshots/palaverbridge-setup.png) |

<p align="center"><img src="docs/screenshots/palaverbridge-mobile.png" alt="PalaverBridge on a phone" width="260"></p>

## Quick Start

You need a Linux host (`amd64` or `arm64`) with Docker Engine and Compose v2.

```bash
git clone https://github.com/AlexRosbach/PalaverBridge.git
cd PalaverBridge
sh init.sh --voice
docker compose up -d --build
```

Open <http://127.0.0.1:8891/settings> and choose a password within 60 minutes. Connect a service, then start talking under **Calls**. The same password covers both pages.

The [installation guide](docs/installation.md) covers access from other devices, the first call and troubleshooting.

> [!IMPORTANT]
> PalaverBridge is made for private networks. Do not expose it to the internet. Agents can trigger real actions, so review their permissions first.

## Project Status

Version 0.1.0 is a beta. Automated tests cover the protocols, the browser console and the speech service, but not physical microphones, GPUs or smart home devices. See [what is verified](docs/compatibility.md).

Bug reports and ideas are welcome as [issues](https://github.com/AlexRosbach/PalaverBridge/issues). To work on the code, start with the [development guide](docs/development.md).

## License

PalaverBridge is available under the [MIT License](LICENSE). Components installed at build time have their own licenses, among them Piper under GPL-3.0. See the [third-party notices](THIRD_PARTY_NOTICES.md).

AI coding tools, including OpenAI Codex and Claude, assisted with the development. Running PalaverBridge requires no cloud account.

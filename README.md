<div align="center">

<img src="web/logo.svg" alt="PalaverBridge logo" width="80" height="80" />

# PalaverBridge

> **Use Haru through the OpenAI API.**

### Self-hosted gateway for local voice and chat

[![Version](https://img.shields.io/badge/version-0.1.0-6366f1)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e)](LICENSE)
[![PR validation](https://github.com/AlexRosbach/PalaverBridge/actions/workflows/pr-validation.yml/badge.svg)](https://github.com/AlexRosbach/PalaverBridge/actions/workflows/pr-validation.yml)
[![Deployment](https://img.shields.io/badge/Docker-Compose-0ea5e9)](compose.yaml)

Haru-4B holds natural spoken conversations, but speech.cpp serves it over a WebSocket protocol of its own that OpenAI clients do not speak. PalaverBridge translates between the two, so Home Assistant, OpenClaw, Hermes and other programs can use Haru with an address and a token.

The same gateway also offers local speech recognition and synthesis, and can pass requests to your own chat model or agent. The web console is there to set it up and try it out.

[Deutscher Schnellstart](docs/schnellstart.md) · [Documentation](docs/README.md) · [API](docs/api.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md)

</div>

---

## At a Glance

### What gets translated

| OpenAI interface | What Haru does |
| --- | --- |
| Realtime API, `/v1/realtime` | Live conversation. Haru hears and speaks at the same time. |
| Chat Completions, `/v1/chat/completions` | Answers one written question. The gateway speaks it to Haru and returns the text. |

### Connect your programs

Create a token for each program under **Settings → API tokens** and enter it there with the address of PalaverBridge.

| Program | How it uses Haru | Guide |
| --- | --- | --- |
| Home Assistant | Conversation agent in Assist | [Set up](docs/clients/home-assistant.md) |
| OpenClaw | Live calls in Talk | [Set up](docs/clients/openclaw.md) |
| Hermes Agent | A tool the agent can ask, plus speech recognition and synthesis | [Set up](docs/clients/hermes.md) |
| Open WebUI | Live calls | [Set up](docs/clients/open-webui.md) |
| Other OpenAI clients | Realtime or Chat Completions | [API](docs/api.md) |

### Choose who answers

- **Haru** holds a live conversation through speech.cpp. No agent receives that audio. [Run Haru-4B on your own server](docs/haru.md).
- **Your chat model** answers through any OpenAI-compatible API, or through the model selected in Open WebUI.
- **Hermes, OpenClaw or Home Assistant** answer with the tools and permissions you granted there.
- **Haru and Hermes together:** Hermes answers every request, and Haru bridges the wait. [Set up](docs/clients/hermes.md#haru-and-hermes-in-one-call).

### Use it from the browser

- Make calls and send text requests in German or English, with a dark and a light theme, on desktop and phone.
- Connect services, models and agents on the settings page. Stored keys are never sent back to the browser.
- Create, check and revoke an API token for each program.

The built-in speech service understands and speaks **German** and runs on the CPU. You can replace recognition and synthesis with external services independently.

## Screenshots

The screenshots use demonstration data and documentation IP ranges.

| Voice calls and text | Provider settings |
| --- | --- |
| ![Call console with a Home Assistant conversation](docs/screenshots/palaverbridge-calls.png) | ![Chat provider configuration](docs/screenshots/palaverbridge-settings.png) |

| API tokens for other programs | First setup |
| --- | --- |
| ![API tokens for Hermes, OpenClaw and Home Assistant](docs/screenshots/palaverbridge-tokens.png) | ![First setup with a new password](docs/screenshots/palaverbridge-setup.png) |

<p align="center"><img src="docs/screenshots/palaverbridge-mobile.png" alt="PalaverBridge on a phone" width="260"></p>

## Quick Start

You need a Linux host (`amd64` or `arm64`) with Docker Engine and Compose v2.

```bash
git clone https://github.com/AlexRosbach/PalaverBridge.git
cd PalaverBridge
sh init.sh --voice
docker compose up -d --build
```

Open <http://127.0.0.1:8891/settings> and choose a password within 60 minutes. Enter the address of your [Haru server](docs/haru.md), try it under **Calls**, then create a token for each program under **API tokens**.

Programs on other servers need PalaverBridge on the LAN. Use `sh init.sh --lan --voice` for that.

The [installation guide](docs/installation.md) covers access from other devices, the first call and troubleshooting.

> [!IMPORTANT]
> PalaverBridge is made for private networks. Do not expose it to the internet. Agents can trigger real actions, so review their permissions first.

## Project Status

Version 0.1.0 is a beta. Automated tests cover the protocols, the browser console and the speech service, but not physical microphones, GPUs or smart home devices. See [what is verified](docs/compatibility.md).

Bug reports and ideas are welcome as [issues](https://github.com/AlexRosbach/PalaverBridge/issues). To work on the code, start with the [development guide](docs/development.md).

## License

PalaverBridge is available under the [MIT License](LICENSE). Components installed at build time have their own licenses, among them Piper under GPL-3.0. See the [third-party notices](THIRD_PARTY_NOTICES.md).

AI coding tools, including OpenAI Codex and Claude, assisted with the development. Running PalaverBridge requires no cloud account.

# Changelog

User-facing changes are grouped by release. This repository is private.

## 0.1.0 — unreleased

### Voice and chat

- Use live audio with speech.cpp and Haru, or send a spoken request to a configured chat model, Hermes, OpenClaw or Home Assistant.
- Use Open WebUI's selected chat model through its built-in delegation flow.
- Connect Home Assistant Assist over Wyoming for speech recognition and synthesis. An optional conversational handler is available for Haru.
- Use a configurable OpenAI-compatible chat backend with streamed completions and tools. Proxy audio to independent speech services or run the German CPU worker.

### Operations

- Configure providers from the German web console. Settings survive restarts. Frontend and service keys have separate scopes.
- Build the two images locally on Linux with Compose. The optional voice profile caches its model files.
- Validate changes with protocol tests, a browser smoke test, image checks and security scans.

# Changelog

User-facing changes are grouped by release.

## 0.1.0 — unreleased

### New name

- VoxBridge is now called PalaverBridge. Existing installations need [a few steps once](docs/operations.md#moving-from-voxbridge), because Compose, the images and the Home Assistant services have new names. Keys and API routes stay the same.
- PalaverBridge is available under the MIT License.
- The documentation is reorganized under `docs/` in English, with a German quick start and a [guide for Haru-4B](docs/haru.md).

### Sign-in

- Choose a password on the first visit instead of copying keys from `.env`. One sign-in covers calls and settings for 7 days.
- Change the password under **Settings → Access**, or reset it with `reset_password.py`.
- After an update from an earlier version, open the console once and choose a password. `UI_API_KEY` and `ADMIN_API_KEY` only work for scripts now.

### Use Haru from other programs

- Create, list and revoke an API token for each program under **Settings → API tokens**. The page also shows the addresses to enter.
- Call Hermes with the new realtime model `haru-hermes`. Haru bridges the wait with a short phrase, and Hermes gives every answer.
- Home Assistant can use Haru as a conversation agent through its built-in llama.cpp integration. Offered tools no longer cause an error for targets that do not support them.
- Realtime clients may start without `session.update`, and speech that arrives while Haru starts is kept.
- The Haru tool for Hermes takes its address and token from the environment.

### Voice and chat

- Use live audio with speech.cpp and Haru, or send a spoken request to a configured chat model, Hermes, OpenClaw or Home Assistant.
- Use Open WebUI's selected chat model through its built-in delegation flow.
- Connect Home Assistant Assist over Wyoming for speech recognition and synthesis. An optional conversational handler is available for Haru.
- Use a configurable OpenAI-compatible chat backend with streamed completions and tools. Proxy audio to independent speech services or run the German CPU worker.

### Speech recognition

- Choose the local Whisper model with `VOICE_MODEL`: `base` (default), `small` or `medium`. In our German comparison `medium` made about a third of the word errors of `base`, but needed 9 to 13 seconds for each sentence on two CPU threads. See the [measurements](docs/speech.md#choose-a-whisper-model).
- Set the CPU and memory limits of the worker with `VOICE_CPUS` and `VOICE_MEMORY`. Previously a fixed limit of two CPUs made more than two threads useless.
- Show in the console that a recording is being processed as soon as you stop speaking.

### Web console

- Use calls and settings in one interface modelled on LanLens, with sidebar, service overview, conversation panel and provider tabs. It adapts to phones.
- Switch between German and English and between a dark and a light theme. Both choices are remembered in the browser. Error messages from the gateway follow the selected language.

### Reliability and security

- Keep a call open when speech recognition, an agent or speech synthesis fails for one turn. The caller sees the reason and can speak again. Failed requests are never repeated automatically.
- Listen again after a client discards a transcript. Previously the microphone stayed ignored for the rest of the call.
- Refuse browser calls without a valid session before they use a call slot.
- Serve scripts and styles as files under a Content Security Policy without inline code.
- Return JSON error bodies with security headers for unknown routes, wrong methods and oversized uploads.
- Reject undecodable authorization headers in the voice worker with HTTP 401 instead of an internal error.

### Operations

- Configure providers from the web console. Settings survive restarts. Frontend and service keys have separate scopes.
- Build the two images locally on Linux with Compose. The optional voice profile caches its model files.
- Validate changes with linting, protocol tests, a complete browser call with a synthetic microphone, image checks on amd64 and arm64, software bills of materials and security scans. Scans repeat weekly.

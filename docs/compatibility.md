# Compatibility

## What is verified

| Component | Checked | Not covered |
| --- | --- | --- |
| PalaverBridge | Real HTTP, WebSocket and TCP sockets in the repository tests | Protocol peers use test responses |
| Browser | Chromium checks the first setup, sign-in, password change, languages, themes, settings persistence, logout and responsive layout, and runs direct and agent calls with a synthetic microphone | No physical microphone or speaker |
| Docker Compose | Both images built on Linux amd64 and arm64 runners. The CPU worker downloads its model files and runs Piper to Whisper. | No GPU reservation or user-provided model host |
| Open WebUI | The upstream realtime call handler from v0.12.0 and main was exercised locally with direct audio and the delegated model flow | Simulated browser, database and model services |
| OpenClaw | OpenClaw 2026.12.16 accepts the configuration for Haru. Its native OpenAI relay and vLLM-compatible Talk driver code were exercised with test audio and two sessions. | A complete Talk call in a running OpenClaw |
| Haru-4B | The commands of the [guide](haru.md) with speech.cpp 0.20.0 and the `q8_0` model on Ubuntu 24.04. The official OpenAI Python client 3.74.1 received spoken and written answers through Realtime and Chat Completions. | Graphics cards, and conversations in real time |
| Home Assistant | Home Assistant 2026.12.2 set up Haru with its llama.cpp integration and received answers from the real model. Wyoming discovery, transcription, synthesis, optional handler and REST conversation responses. | No real Assist satellite or device actions |
| Hermes | Hermes Agent 0.19.0 found the Haru tool and used PalaverBridge for synthesis and recognition with a token. Two spoken calls with `haru-hermes` ran through the real Haru model and the Hermes API server with a test model behind it. Haru bridged the wait in one of them and stayed silent in the other. | No conversation in which the agent calls the Haru tool itself |

The checks with client sources were made once during integration and are not part of the automated tests. The results for the current commit are in [Actions](https://github.com/AlexRosbach/PalaverBridge/actions/workflows/pr-validation.yml).

## Related projects

- [Speaches](https://speaches.ai/) provides OpenAI-compatible speech recognition and synthesis. It can supply the speech side of a deployment.
- [wyoming_openai](https://github.com/roryeckel/wyoming_openai) connects Wyoming clients to compatible speech providers.
- [OpenClaw Talk](https://docs.openclaw.ai/providers/vllm) has a native vLLM-Omni realtime transport. Existing vLLM-Omni deployments can connect directly.
- [speech.cpp](https://github.com/nyosegawa/speech.cpp/blob/main/docs/server.md) provides the binary dialogue WebSocket used by PalaverBridge for the direct Haru path.
- [Open WebUI](https://docs.openwebui.com/features/voice/realtime-voice/) and [Home Assistant Wyoming](https://www.home-assistant.io/integrations/wyoming/) describe the client-side contracts.

## Checklist for a new installation

1. Only trusted devices can open the settings page.
2. `probe.py --voice` passes, and your own test sentences are recognized without starting an action.
3. You hear Haru or your model, can hang up, and can start a second call.
4. Each agent answers a harmless question. A key for another target is rejected.
5. Home Assistant reports the state of one exposed entity correctly before you control devices.

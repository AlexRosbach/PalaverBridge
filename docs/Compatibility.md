# Compatibility notes

## What is verified

| Component | Check | Boundary |
| --- | --- | --- |
| VoxBridge | Real HTTP, WebSocket and TCP sockets in the repository tests | Protocol peers use test responses |
| Browser | Chromium checks both logins, languages, themes, settings persistence, logout and responsive layout, and runs direct and agent calls with a synthetic microphone | No physical microphone or speaker |
| Docker Compose | Both images built on Linux amd64 and arm64 runners. The CPU worker downloads its model files and runs Piper to Whisper. | No GPU reservation or user-provided model host |
| Open WebUI | The upstream realtime call handler from v0.12.0 and main was exercised locally with direct audio and the delegated model flow | Simulated browser, database and model services |
| OpenClaw | Native OpenAI relay and vLLM-compatible Talk driver code exercised with test audio and two sessions | Simulated backend services and SDK dependencies |
| Home Assistant | Wyoming discovery, transcription, synthesis, optional handler and REST conversation responses | No real Assist satellite or device actions |
| Hermes | OpenAI audio endpoints, session headers, authorization and response mapping | No connected production agent |

The external client checks were performed during integration. They use separately obtained client sources and are not part of the CI suite in this repository. For the current commit see [Actions](https://github.com/AlexRosbach/VoxBridge/actions/workflows/pr-validation.yml).

## Related projects

- [Speaches](https://speaches.ai/) provides OpenAI-compatible speech recognition and synthesis. It can supply the speech side of a deployment.
- [wyoming_openai](https://github.com/roryeckel/wyoming_openai) connects Wyoming clients to compatible speech providers.
- [OpenClaw Talk](https://docs.openclaw.ai/providers/vllm) has a native vLLM-Omni realtime transport. Existing vLLM-Omni deployments can connect directly.
- [speech.cpp](https://github.com/nyosegawa/speech.cpp/blob/main/docs/server.md) provides the binary dialogue WebSocket used by VoxBridge for the direct Haru path.
- [Open WebUI](https://docs.openwebui.com/features/voice/realtime-voice/) and [Home Assistant Wyoming](https://www.home-assistant.io/integrations/wyoming/) describe the client-side contracts.

## Acceptance checks for a new installation

1. Confirm the settings page is only reachable by trusted devices. Check that the selected backend receives requests at its configured address.
2. Run the synthetic voice probe. Read the actual transcript and repeat a few commands without activating devices. A successful transport test can still contain recognition errors.
3. Start a direct call, check audio both ways, hang up and start a second call. Check that the session slot is released.
4. In the delegated mode ask a factual question. Confirm the intended chat model received the transcript and the configured voice read the answer.
5. For each agent, test a read-only request first. Use a scoped key and verify the denied response when it is used for another target.
6. In Home Assistant start with a status query about a single exposed entity. Verify the transcript in Assist. Keep sensitive operations behind a separate confirmation.

# Hermes Agent

| Goal | Section |
| --- | --- |
| Speak with Hermes in its own web app | [Speech in Hermes](#speech-in-hermes) |
| Call Hermes from the PalaverBridge console | [Call Hermes from PalaverBridge](#call-hermes-from-palaverbridge) |

## Speech in Hermes

Hermes keeps its own model and uses PalaverBridge only for recognition and synthesis. You need the [speech service](../speech.md) or two external ones.

| Field in Hermes | Value |
| --- | --- |
| Voice chat mode | `chained` |
| Provider for speech to text and text to speech | `openai` for both |
| Base URL for both | `http://palaverbridge-host:8891/v1` |
| Key for both | `AUDIO_API_KEY` from PalaverBridge |
| Recognition model and language | `whisper-1`, `de` |
| Speech model and voice | `piper`, `thorsten` |
| Streaming recognition, direct client connection | off |

1. Make sure the Hermes server can reach PalaverBridge. `127.0.0.1` only works on the same host. Between hosts, use HTTPS or an isolated network, because plain HTTP exposes keys and audio.
2. If the interface does not show all fields, merge [audio.example.yaml](../../integrations/hermes/audio.example.yaml) into `config.yaml` and [audio.env.example](../../integrations/hermes/audio.env.example) into `.env` of the Hermes profile. In the default profile both files are in `~/.hermes/`. Adjust all three addresses.
3. Set `VOICE_TOOLS_OPENAI_KEY` to the audio key. Remove other values in `stt.openai.api_key` and `tts.openai.api_key`. Leave `OPENAI_API_KEY` and the model connection as they are.
4. Restart Hermes, open the web app over HTTPS or localhost, start the voice chat and ask "Was ist drei plus vier?".

If your Hermes version ignores the custom audio address, stop the test. Your audio would go to another provider.

## Call Hermes from PalaverBridge

This uses the API server built into Hermes.

1. If the API server is not running yet, add [gateway.env.example](../../integrations/hermes/gateway.env.example) to the Hermes profile. Set your own random `API_SERVER_KEY`, enable the server and restart Hermes. It listens locally. For another host, use an HTTPS proxy and allow only PalaverBridge.
2. Enter the address, key and model under **Settings → Hermes** in PalaverBridge, for example `http://hermes-host:8642/v1` and `hermes-agent`. `GET /v1/models` on the API server lists the model IDs. With `gateway.multiplex_profiles`, the address contains the profile: `http://hermes-host:8642/p/my-profile/v1`.
3. Select **Hermes** in the console. All questions of one call belong to the same Hermes session. A new call starts a new one.

The key allows requests with all permissions of the profile. Use a restricted profile for voice.

## Ask Haru from an agent

An OpenAI-compatible client can send a single question of up to 400 characters to the model `haru-4b` with `HARU_TARGET_KEY`. Haru answers without history or tools, and the answer can be incomplete or wrong. It is not suitable as the main model of an agent.

[mcp-example](../../integrations/hermes/mcp-example/haru_mcp.py) wraps the same request as an MCP tool. It is a development example that Hermes does not need. Run it in an isolated Python environment with the [MCP SDK](https://pypi.org/project/mcp/1.29.0/) and store `HARU_TARGET_KEY` in a file `haru.key` next to it. `check_mcp.py` tests it against a local test server.

## References

[Voice mode](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/voice-mode.md) · [Speech providers](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/tts.md) · [API server](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/api-server.md)

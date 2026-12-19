# Hermes Agent

| Goal | Section |
| --- | --- |
| Call Hermes while Haru bridges the wait | [Haru and Hermes in one call](#haru-and-hermes-in-one-call) |
| Let Hermes ask Haru | [Haru as a tool](#haru-as-a-tool) |
| Speak with Hermes in its own web app | [Speech in Hermes](#speech-in-hermes) |
| Call Hermes from the PalaverBridge console | [Call Hermes from PalaverBridge](#call-hermes-from-palaverbridge) |

First create a token named Hermes with the permissions **Haru** and **Speech recognition and synthesis** under **Settings → API tokens** in PalaverBridge.

## Haru and Hermes in one call

With the realtime model `haru-hermes`, Hermes answers every request with the model and tools selected there. While it works, Haru says something like "Moment, ich schaue mal nach."

You speak → Whisper writes down your request → Hermes answers → Piper reads the answer aloud.

1. Set up [Call Hermes from PalaverBridge](#call-hermes-from-palaverbridge), a [Haru server](../haru.md) and the [speech service](../speech.md).
2. Select **Haru + Hermes** in the console and start a call.
3. For another program, create a token with the permissions **Haru** and **Hermes** and enter `haru-hermes` as the realtime model, for example in [Open WebUI](open-webui.md).

Good to know:

- Haru tends to invent answers. PalaverBridge therefore only plays a phrase that asks for patience, and drops everything else. If Haru is busy, too slow or says something else, you simply hear nothing until the answer arrives.
- Haru and Piper have different voices.
- You take turns. Hermes does not hear you while it answers.
- The voice button in Hermes itself cannot use this mode, because its live engines only connect to their own vendors. It can use PalaverBridge for [recognition and synthesis](#speech-in-hermes).

## Haru as a tool

Hermes can ask Haru a question and use the answer. The tool [haru_mcp.py](../../integrations/hermes/mcp-example/haru_mcp.py) runs on the Hermes server. PalaverBridge needs the [speech service](../speech.md) for it, because Haru only understands spoken language.

1. Copy the tool to the Hermes server and install it in its own environment, as the user that runs Hermes:

   ```bash
   python3 -m venv ~/haru-tool
   ~/haru-tool/bin/pip install "mcp==1.29.0"
   curl -fsS -o ~/haru-tool/haru_mcp.py https://raw.githubusercontent.com/AlexRosbach/PalaverBridge/main/integrations/hermes/mcp-example/haru_mcp.py
   ```

2. Add this to `~/.hermes/config.yaml` with your own user name, address and token:

   ```yaml
   mcp_servers:
     haru:
       command: /home/user/haru-tool/bin/python
       args: ["-I", "/home/user/haru-tool/haru_mcp.py"]
       env:
         PALAVERBRIDGE_URL: "http://palaverbridge-host:8891"
         PALAVERBRIDGE_TOKEN: "pb_..."
   ```

3. Run `hermes mcp test haru`. It must list the tool `ask_haru`. Start a new session and say "Frag Haru, wie es ihm geht".

A question may have up to 400 characters. Haru knows nothing of earlier questions, and its answer can be incomplete or wrong.

Haru cannot replace the main model of Hermes. Hermes requires a context of at least 64,000 tokens and tool calls, and Haru offers neither. The live voice engines in Hermes only connect to their own vendors, so a live call with Haru needs the PalaverBridge console, OpenClaw or Open WebUI.

## Speech in Hermes

Hermes keeps its own model and uses PalaverBridge only for recognition and synthesis. You need the [speech service](../speech.md) or two external ones.

| Field in Hermes | Value |
| --- | --- |
| Voice chat mode | `chained` |
| Provider for speech to text and text to speech | `openai` for both |
| Base URL for both | `http://palaverbridge-host:8891/v1` |
| Key for both | The token from PalaverBridge |
| Recognition model and language | `whisper-1`, `de` |
| Speech model and voice | `piper`, `thorsten` |
| Streaming recognition, direct client connection | off |

1. Make sure the Hermes server can reach PalaverBridge. `127.0.0.1` only works on the same host. Between hosts, use HTTPS or an isolated network, because plain HTTP exposes keys and audio.
2. If the interface does not show all fields, merge [audio.example.yaml](../../integrations/hermes/audio.example.yaml) into `config.yaml` and [audio.env.example](../../integrations/hermes/audio.env.example) into `.env` of the Hermes profile. In the default profile both files are in `~/.hermes/`. Adjust all three addresses.
3. Set `VOICE_TOOLS_OPENAI_KEY` to the token. Remove other values in `stt.openai.api_key` and `tts.openai.api_key`. Leave `OPENAI_API_KEY` and the model connection as they are.
4. Restart Hermes, open the web app over HTTPS or localhost, start the voice chat and ask "Was ist drei plus vier?".

If your Hermes version ignores the custom audio address, stop the test. Your audio would go to another provider.

## Call Hermes from PalaverBridge

This uses the API server built into Hermes.

1. If the API server is not running yet, add [gateway.env.example](../../integrations/hermes/gateway.env.example) to the Hermes profile. Set your own random `API_SERVER_KEY`, enable the server and restart Hermes. It listens locally. For another host, use an HTTPS proxy and allow only PalaverBridge.
2. Enter the address, key and model under **Settings → Hermes** in PalaverBridge, for example `http://hermes-host:8642/v1` and `hermes-agent`. `GET /v1/models` on the API server lists the model IDs. With `gateway.multiplex_profiles`, the address contains the profile: `http://hermes-host:8642/p/my-profile/v1`.
3. Select **Hermes** in the console. All questions of one call belong to the same Hermes session. A new call starts a new one.

The key allows requests with all permissions of the profile. Use a restricted profile for voice.

## References

[Voice mode](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/voice-mode.md) · [Speech providers](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/tts.md) · [MCP](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/mcp.md) · [API server](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/api-server.md)

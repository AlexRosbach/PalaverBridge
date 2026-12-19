# Open WebUI

Open **Admin Panel → Settings → Audio → Voice calls**. These values apply to the server and can affect all users. Labels may differ slightly between versions and languages.

| Field | Value |
| --- | --- |
| Call mode | Realtime |
| Provider | OpenAI / compatible |
| API base URL | `http://<private-ip>:8891/v1`, or your internal HTTPS address with `/v1` |
| API key | A [token](../api.md#tokens-and-keys) with the permissions **Haru**, **Hermes** and **Calls from Open WebUI**. Leave out what you do not use. |
| Realtime model | `haru-hermes`, `openwebui` or `haru-4b`, see below |
| Voice | `emma` (placeholder) |
| Transcription model | `whisper-1` |
| Input parameters, prompt template | leave empty |

The URL must not end in `/realtime`. The Open WebUI server opens the WebSocket, so a proxy in between must allow upgrades. Save, open a new chat and start a call.

## Who answers

- **`haru-hermes`:** Hermes answers every request with its own model and tools, and Haru bridges the wait. [How it works](hermes.md#haru-and-hermes-in-one-call)
- **`haru-4b`:** You talk directly to Haru through speech.cpp, which sets the persona, language and voice. There is no transcript of your words, and Haru receives no tools or instructions from Open WebUI.
- **`openwebui`:** The model selected in the chat answers, with its usual settings. PalaverBridge recognizes your speech and reads the answer aloud. This needs the [speech service](../speech.md) or two external ones.
- **A fixed target:** Use `llm`, `hermes`, `openclaw` or `homeassistant` and a token with this permission. Everyone who may call can then use the permissions of that service.

For a harmless test, ask "Welcher Wochentag folgt auf Montag?".

The separate providers for speech to text and text to speech can use the same base URL, with a token for **Speech recognition and synthesis** and the models `whisper-1` and `piper` (voice `thorsten`). Calls do not need them.

Reference: [Open WebUI realtime voice](https://docs.openwebui.com/features/voice/realtime-voice/)

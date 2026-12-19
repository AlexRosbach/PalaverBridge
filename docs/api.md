# API reference

The base URL is `http://127.0.0.1:8891/v1` on the host itself. Send `Authorization: Bearer <key>`, between hosts only through HTTPS or a tunnel.

## Tokens and keys

Create a token for each program under **Settings → API tokens**. It starts with `pb_`, is shown once and works until you delete it. Select what it may use. Deleting a token also ends a call that was opened with it. Tokens never open the console or its settings, and only the signed-in console can manage them.

`init.sh` also creates fixed keys in `.env`, one for each purpose. They keep working for scripts and existing installations. Give every client only the key it needs, and never the administrator key.

| Key | Model | Use |
| --- | --- | --- |
| `BRIDGE_API_KEY` | `haru-4b` or `openwebui` | Direct realtime calls, experimental Haru text questions, or Open WebUI delegation |
| `AUDIO_API_KEY` | `whisper-1`, `piper` | Speech recognition and synthesis only |
| `LLM_TARGET_KEY` | `llm` | OpenAI-compatible chat backend, optional streamed tools and speech conversations |
| `HERMES_TARGET_KEY` | `hermes` | One Hermes profile |
| `OPENCLAW_TARGET_KEY` | `openclaw` | One OpenClaw agent |
| `HA_TARGET_KEY` | `homeassistant` | One Home Assistant Conversation endpoint |
| `HARU_TARGET_KEY` | `haru-4b` | Experimental text questions only |
| `UI_API_KEY` | all targets | Scripts that need status and every target, such as `probe.py` |
| `ADMIN_API_KEY` | none | Scripts that read or change service settings |

The web console uses a password and a session cookie instead. The routes under `/api/tokens`, `/api/session`, `/api/setup`, `/api/login`, `/api/logout` and `/api/password` belong to it and can change at any time.

## OpenAI-compatible routes

Any OpenAI client works with the base URL and a token:

```python
from openai import OpenAI

client = OpenAI(base_url="http://palaverbridge-host:8891/v1", api_key="pb_…")
answer = client.chat.completions.create(
    model="haru-4b", messages=[{"role": "user", "content": "Hallo, wie geht es dir?"}])
print(answer.choices[0].message.content)
```

| Method | Route | Details |
| --- | --- | --- |
| GET | `/v1/models` | List aliases available to the supplied key. Configuration is not an upstream health guarantee. |
| POST | `/v1/chat/completions` | JSON `model`, `messages`, optional `stream`. Only `llm` forwards conversation history, tools and live SSE from the upstream model. |
| POST | `/v1/audio/transcriptions` | Multipart `file`, German, up to 8 MiB. JSON `text` by default or `response_format=text`. Local worker limit of 120 s. |
| POST | `/v1/audio/speech` | JSON `input` up to 2,500 characters. `response_format` supports mp3 (default), wav, pcm, opus, flac and aac. Audio model and voice are selected at the gateway. |
| WS | `/v1/realtime?model=…` | OpenAI-style events over a WebSocket. Mono PCM16 LE, 24 kHz. No WebRTC or ephemeral key exchange. |

The `llm` alias fixes the destination and upstream model at the server. Streaming passes the upstream SSE payload through, including the upstream model name. Attach tool definitions only to clients that know how to execute and authorize them. PalaverBridge itself does not execute OpenAI function calls. `openwebui` is a realtime-only delegation mode.

For the other chat aliases, `haru-4b` included, the gateway forwards only the final user text to the selected service, once per request. SSE responses for those targets carry a single completed answer and a stop marker. History, system prompts and offered tools are accepted but have no effect. A forced tool call or a JSON schema is rejected. Some targets execute real actions. A transport timeout does not prove that the action failed.

### Examples

```bash
base=http://127.0.0.1:8891/v1
key=$(sed -n 's/^LLM_TARGET_KEY=//p' .env)
curl -fsS "$base/models" -H "Authorization: Bearer $key"
curl -fsSN "$base/chat/completions" -H "Authorization: Bearer $key" \
  -H 'Content-Type: application/json' \
  -d '{"model":"llm","messages":[{"role":"user","content":"Was ist 2+3?"}],"stream":true}'
unset key
```

```bash
key=$(sed -n 's/^AUDIO_API_KEY=//p' .env)
curl -fsS "$base/audio/speech" -H "Authorization: Bearer $key" \
  -H 'Content-Type: application/json' \
  -d '{"model":"piper","voice":"thorsten","input":"Guten Morgen.","response_format":"wav"}' -o test.wav
curl -fsS "$base/audio/transcriptions" -H "Authorization: Bearer $key" \
  -F file=@test.wav -F model=whisper-1 -F language=de
unset key
```

### Realtime

Besides the models listed for your token, `haru-hermes` needs the permissions **Haru** and **Hermes**. It sends an extra response without a transcript and with empty metadata while Hermes works. The answer follows as a response of its own.

Wait for `session.created`. `session.update` is optional. If you send it, name only supported PCM formats and wait for `session.updated`. Send `input_audio_buffer.append` with Base64 PCM at microphone pace. Up to 10 seconds may arrive while Haru still starts, and are then caught up. Consume `response.output_audio.delta` and `response.done`. Cancellation and the Open WebUI function result flow are supported. Model switching requires a new call. A speech.cpp session is exclusive. A spoken agent turn stops after about 640 ms silence and cannot exceed 30 seconds. Agent playback is half-duplex. Long answers are shortened for speech.

## Other interfaces

- `GET /health` checks the process. `GET /api/status` requires `UI_API_KEY` or a console session. Configured agents are listed without sending them commands.
- `POST /api/ask` takes `{"target":"hermes","text":"Wie spät ist es?"}` and returns `{"answer":"…"}`. Allowed targets depend on the key. `haru` uses TTS to play a short text question to speech.cpp and collects the generated text. This experimental path requires speech synthesis and allows 400 characters, 30 seconds of question audio and up to 20 seconds of reply audio. It can miss or truncate answers. No home control or stored conversation.
- `GET /admin/settings` returns public field values and names of configured secrets. `PUT /admin/settings` accepts `{"values":{"VAD_RMS":"430"}}`. Send only the changed fields, as strings. Clear a saved credential with an explicit empty string. HTTP 409 indicates an active call.
- Wyoming uses TCP 10300 independently of HTTP. See [Home Assistant](clients/home-assistant.md) for access controls, model discovery and Assist selection.

## Errors

Errors use the OpenAI shape `{"error":{"type":…,"message":…,"code":…}}`. Messages are German by default. Send `Accept-Language: en`, or `lang=en` in the realtime URL, for English. Evaluate `code` and the HTTP status in programs, not the text.

Use HTTP 401 for a missing or invalid key, 403 for insufficient scope, 409 for conflicting sessions, 429 for concurrency limits, and 502–504 for backend failures. For a live WebSocket inspect `error.message`. If a single agent turn fails, the call stays open: a failed recognition sends `conversation.item.input_audio_transcription.failed`, a failed answer sends `response.done` with status `failed` and the reason in `status_details.error`. Check the target service before retrying an action.

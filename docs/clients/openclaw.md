# OpenClaw Talk

OpenClaw Talk connects to PalaverBridge with drivers that OpenClaw already contains. You need no additional app and no OpenAI account.

| Who answers | Section | File for the `openai` driver | File for the `vllm` driver |
| --- | --- | --- | --- |
| Haru | [Talk to Haru](#talk-to-haru) | `talk-openai.patch.json` | `talk.patch.json` |
| Your agent with its tools | [Talk to your agent](#talk-to-your-agent) | `talk-openai-agent.patch.json` | `talk-agent.patch.json` |

## Before you start

The [patch files](../../integrations/openclaw/) replace the active Talk profile. Back up your OpenClaw configuration and choose **one** file.

- **Driver:** The `openai` files need an OpenClaw version that supports `talk.realtime.providers.openai.baseUrl`. If you are not sure, use the `vllm` files. An older version could ignore the address and send your local key to OpenAI.
- **Address:** Replace `palaverbridge-host` in the file. Use `127.0.0.1` if both run on the same host. Between hosts, use `wss://` through a proxy or a tunnel. Plain `ws://` is only for isolated networks.
- **Settings to keep:** Leave `transport` at `gateway-relay`. A value in `talk.realtime.model` overrides the file, so remove it if necessary.
- **Keys:** Store them in the environment of the OpenClaw service or in `~/.openclaw/.env`, readable only by the service account.

## Talk to Haru

1. Create a token named OpenClaw with the permission **Haru** under **Settings → API tokens** in PalaverBridge. Set `HARU_BRIDGE_API_KEY` on the OpenClaw host to this token.
2. Apply the patch as the OpenClaw service user:

   ```bash
   PATCH=talk.patch.json
   openclaw config patch --file "$PATCH" --dry-run &&
   openclaw config patch --file "$PATCH" &&
   openclaw config validate
   ```

3. Run `openclaw gateway restart` if asked. Open **Talk** over HTTPS or localhost and allow the microphone.

Haru answers on its own. Your agent receives nothing. Haru can only hold one call at a time.

## Call OpenClaw from PalaverBridge

> [!WARNING]
> A shared gateway token has full operator rights for the OpenClaw instance, also if you name a specific agent. Use a separate instance with minimal tools if possible.

1. Enable the chat endpoint. This also enables the model and embedding routes. Check first that authentication is active.

   ```bash
   openclaw config patch --file gateway.patch.json --dry-run &&
   openclaw config patch --file gateway.patch.json &&
   openclaw config validate
   ```

2. OpenClaw listens on its own localhost at port 18789. If it runs on another host, open a tunnel on the PalaverBridge host:

   ```bash
   ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18789:127.0.0.1:18789 user@openclaw-host
   ```

3. Enter `http://127.0.0.1:18789/v1`, the gateway token and the agent under **Settings → OpenClaw** in PalaverBridge. `openclaw:main` selects the agent `main`.
4. Select **OpenClaw** in the console and start with a question that triggers no action.

To undo it, run `openclaw config set gateway.http.endpoints.chatCompletions.enabled false --strict-json`.

## Talk to your agent

PalaverBridge recognizes your speech, your agent answers, and the speech service reads the answer aloud. Everyone who can use Talk gets the permissions of the agent.

1. Set up [Call OpenClaw from PalaverBridge](#call-openclaw-from-palaverbridge) and the [speech service](../speech.md).
2. Create a token with the permission **OpenClaw** in PalaverBridge and set `OPENCLAW_TARGET_KEY` on the OpenClaw host to it. The gateway token stays in PalaverBridge.
3. Apply `talk-agent.patch.json` or `talk-openai-agent.patch.json` as above. In the `vllm` file, `?model=openclaw` must stay in the address.
4. Say "Merk dir die Zahl 42", then ask in the same call "Welche Zahl habe ich genannt?". Each call is its own session.

The name `haru` in the `vllm` files is only the name of the connection profile.

## Speech output for messages

OpenClaw can also use PalaverBridge for its separate speech output. Use the base URL `http://palaverbridge-host:8891/v1` and a token with the permission **Speech recognition and synthesis**. MP3, Opus and WAV are supported.

## References

[Realtime with vLLM-Omni](https://docs.openclaw.ai/providers/vllm#realtime-talk-with-vllm-omni) · [Config patches](https://docs.openclaw.ai/cli/config#config-patch) · [Gateway](https://docs.openclaw.ai/gateway) · [HTTP API](https://docs.openclaw.ai/gateway/openai-http-api) · [OpenAI driver source](https://github.com/openclaw/openclaw/blob/7af7ef63930179a46546307b2f7608c8b3746180/extensions/openai/realtime-voice-provider-factory.ts)

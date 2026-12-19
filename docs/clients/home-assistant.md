# Home Assistant

| Goal | Section |
| --- | --- |
| Talk to Haru in Assist | [Haru as a conversation agent](#haru-as-a-conversation-agent) |
| Use PalaverBridge for speech in Assist, for example with a Voice Preview Edition | [Assist](#assist) |
| Control Home Assistant from the PalaverBridge console | [Calls to Home Assistant](#calls-to-home-assistant) |
| Say "Frag Haru …" or "Frag Hermes …" to a satellite | [Custom sentences](#custom-sentences) |

The sections are independent. Labels may differ slightly between Home Assistant versions.

## Haru as a conversation agent

Home Assistant connects to PalaverBridge with its built-in **llama.cpp** integration, which works with any OpenAI-compatible server. You need no add-on.

PalaverBridge must listen on the LAN, with its address as `BIND_IP` in `.env`. It also needs a [Haru server](../haru.md) and the [speech service](../speech.md).

1. Create a token named Home Assistant with the permission **Haru** under **Settings → API tokens** in PalaverBridge.
2. In Home Assistant, open **Settings → Devices & services → Add integration → llama.cpp**. Enter `http://palaverbridge-host:8891/v1` as the URL and the token as the API key.
3. Select the model `haru-4b`. Home Assistant now asks Haru two test questions, which can take up to a minute.
4. Open **Settings → Voice assistants**, create an assistant and select Haru as the conversation agent. For speech, choose a service you already use or [the one from PalaverBridge](#assist).

Haru answers single questions of up to 400 characters without remembering earlier ones. It cannot control devices. Keep **Prefer handling commands locally** switched on in the assistant, so Home Assistant carries out commands itself and passes only the rest to Haru.

If the setup fails, Haru was probably busy or silent. Check it under **Calls** in PalaverBridge and try again.

<details>
<summary>Alternative over Wyoming, without a token</summary>

Open the [Wyoming port](#open-the-wyoming-port), set `WYOMING_DIALOGUE=1`, run `docker compose up -d`, reload the integration and select **PalaverBridge Haru** as the conversation agent. The same limits apply.

</details>

## Assist

Home Assistant needs only its built-in **Wyoming Protocol** integration, no add-on and no key.

### Open the Wyoming port

Set these values in the `.env` of PalaverBridge. In this example **192.168.1.12** is the PalaverBridge host and **192.168.1.23** is Home Assistant.

```dotenv
COMPOSE_PROFILES=voice
WYOMING_BIND_IP=192.168.1.12
WYOMING_CLIENT_IP=192.168.1.23
```

> [!WARNING]
> Wyoming has no encryption and no sign-in. Allow TCP port 10300 in the firewall only from Home Assistant, and never forward it in the router. Without `WYOMING_CLIENT_IP`, every device that reaches the port can use it.

Run `docker compose up -d --build` and wait until `docker compose ps` reports the voice service as healthy. An empty `WYOMING_BIND_IP` turns the port off again.

### Select the services

1. Open **Settings → Devices & services → Add integration → Wyoming Protocol**. Enter the host address and port `10300`.
2. Open **Settings → Voice assistants** and create or edit an assistant with the language German.
3. Select **PalaverBridge STT** for speech to text and **PalaverBridge TTS** for text to speech. Keep **Home Assistant** as the conversation agent to control devices.
4. Select the assistant in the app or on the satellite and ask "Wie spät ist es?". Before you control devices, check which entities are exposed to Assist.

## Calls to Home Assistant

1. Create a separate Home Assistant user without administrator rights. Sign in as this user and create a long-lived access token under **Profile → Security**. The token has all rights of the user. Exposing entities to Assist does not limit it.
2. Enter the address, token and conversation agent under **Settings → Home Assistant** in PalaverBridge. Use the base address without `/api`, preferably with HTTPS.
3. Select **Home Assistant** in the console. Start with a question such as "Ist das Licht im Büro an?".

If an answer is unclear, check the device before you repeat a command.

To open the console from a dashboard, add [dashboard.yaml](../../integrations/homeassistant/dashboard.yaml) as a manual card and insert your HTTPS address.

## Custom sentences

Two optional packages forward a question from a satellite to PalaverBridge. Each is independent of the other sections.

| Sentence | Package | Token | Limit |
| --- | --- | --- | --- |
| "Frag Haru …" | [haru_dialogue.yaml](../../integrations/homeassistant/haru_dialogue.yaml) | Token with **Haru** | 400 characters |
| "Frag Hermes …" | [haru_hermes.yaml](../../integrations/homeassistant/haru_hermes.yaml) | Token with **Hermes** | 500 characters |

Anyone near the satellite can say these sentences. Connect a Hermes profile with read-only tools if possible.

1. For Haru, run a [Haru server](../haru.md) and the [speech service](../speech.md). For Hermes, set up the [Hermes connection](hermes.md#call-hermes-from-palaverbridge).
2. Copy the package next to `configuration.yaml`. Replace `assist_satellite.bitte_ersetzen` with the entity ID of your satellite.
3. Add the HTTPS address and the needed tokens to `secrets.yaml`. Keep the word `Bearer`.

   ```yaml
   haru_ask_url: "https://voice.example.org/api/ask"
   haru_dialogue_auth: "Bearer INSERT_TOKEN"
   haru_hermes_auth: "Bearer INSERT_TOKEN"
   ```

4. Include the packages in `configuration.yaml`. Leave out the line you do not need. If you already use `!include_dir_named`, copy the files to that folder instead.

   ```yaml
   homeassistant:
     packages:
       haru_dialogue: !include haru_dialogue.yaml
       haru_hermes: !include haru_hermes.yaml
   ```

5. Check the configuration and restart Home Assistant. Test under **Developer tools → Actions** with `rest_command.haru_frage_haru` or `rest_command.haru_frage_hermes` and a field `frage`, then with the satellite.

Home Assistant waits 65 seconds for Haru and 45 seconds for Hermes. Hermes may continue after that. A proxy in between needs a read timeout of at least 65 seconds. Answers are cut to 800 characters.

## Remove it

Select other speech services, delete the Wyoming integration and the packages, clear `WYOMING_BIND_IP` and revoke the access token.

## References

[llama.cpp integration](https://www.home-assistant.io/integrations/llama_cpp/) · [Wyoming integration](https://www.home-assistant.io/integrations/wyoming/) · [Expose entities](https://www.home-assistant.io/voice_control/voice_remote_expose_devices/) · [Packages](https://www.home-assistant.io/docs/configuration/packages/) · [Secrets](https://www.home-assistant.io/docs/configuration/secrets/) · [Sentence triggers](https://www.home-assistant.io/docs/automation/trigger-data/#sentence-triggers) · [REST command](https://www.home-assistant.io/integrations/rest_command/)

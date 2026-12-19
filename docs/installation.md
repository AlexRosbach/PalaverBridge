# Installation

## 1. Start the services

You need a Linux host with Docker Engine and Compose v2.

```bash
git clone https://github.com/AlexRosbach/PalaverBridge.git
cd PalaverBridge
sh init.sh --voice
docker compose up -d --build
docker compose ps
```

`init.sh` creates the `.env` file with separate random keys and never overwrites an existing one. By default only the host itself can connect.

| Option | Effect |
| --- | --- |
| `--voice` | Start the local German speech service. Leave it out if you only talk to Haru or use external speech services. |
| `--lan` | Listen on the LAN address of the host. With several network cards, pass the private IPv4 address instead, for example `sh init.sh 192.168.1.12 --voice`. |
| `--wyoming` | Open the unauthenticated Wyoming port for [Home Assistant](clients/home-assistant.md). |

The first start downloads about 211 MB of speech models. Follow the progress with `docker compose logs -f voice`.

## 2. Open the console

Browsers only allow the microphone over HTTPS or on localhost. From another computer, use [a reverse proxy with HTTPS](operations.md#https) or an SSH tunnel:

```bash
ssh -NT -L 127.0.0.1:8891:127.0.0.1:8891 user@host
```

If PalaverBridge listens on the LAN address, put that address after the first port instead of `127.0.0.1`.

Open <http://127.0.0.1:8891/settings> and choose a password with at least 8 characters. It covers the settings and the calls, and you stay signed in for 7 days or until the container restarts.

> [!IMPORTANT]
> Whoever opens a new installation first chooses the password, so do this right after the start. After 60 minutes the setup closes. `docker compose restart bridge` opens it again.

You can change the password under **Settings → Access**. If you forgot it, remove it and choose a new one. The settings are kept:

```bash
docker compose exec bridge python reset_password.py
docker compose restart bridge
```

## 3. Connect a service

Open the settings and fill in at least one target. Changes apply when you save them. End active calls first.

- **Haru:** [Install Haru-4B](haru.md) on this or another server. The default address is `ws://127.0.0.1:8890/v1/dialogue`. Clear it if you do not use Haru.
- **Language model:** Enter the base URL of an OpenAI-compatible API including `/v1`, and the exact model ID. `curl -fsS http://127.0.0.1:11434/v1/models` lists the IDs of a server on the same host. A voice call remembers up to eight question and answer pairs.
- **Hermes, OpenClaw, Home Assistant:** Enter the address and key of the service. It only receives requests while it is selected.
- **Speech to text, text to speech:** Leave both empty to use the local speech service.

If you change an address, enter its key again or delete it explicitly.

### Connect other programs

Create a token for each program under **Settings → API tokens**. The page also shows the addresses to enter. The guides cover [Home Assistant](clients/home-assistant.md), [OpenClaw](clients/openclaw.md), [Hermes](clients/hermes.md) and [Open WebUI](clients/open-webui.md).

Programs on other servers only reach PalaverBridge if it listens on the LAN. If you installed it without `--lan`, set `BIND_IP` in `.env` to the LAN address of the host and run `docker compose up -d`. The console then uses this address too.

## 4. Check the installation

```bash
docker compose exec bridge python probe.py
docker compose exec bridge python probe.py --voice
docker compose exec bridge python probe.py --haru
```

The first command checks the gateway. `--voice` speaks a German sentence and transcribes it again, with up to three attempts because every rendering differs slightly. External speech services receive that sentence too. `--haru` makes a short silent call and needs Haru to be free. No test sends a request to an agent or a device.

A passed test does not prove error-free recognition. Try names, numbers and negations with your own microphone, and require a confirmation for critical actions in the target system.

## Troubleshooting

| Problem | Check |
| --- | --- |
| Connection refused | The address must be reachable from the gateway. Inside another container, `127.0.0.1` means that container. |
| The setup has expired | `docker compose restart bridge`, then reload the page within 60 minutes |
| Too many failed attempts | Wait 15 minutes, or restart the container |
| 401 or 403 in another program | Use a token that has this permission. A proxy must preserve the Host and Authorization headers. |
| No microphone | HTTPS or localhost, browser permission, WebSocket forwarding in the proxy |
| Haru is busy | End the other call. Check speech.cpp and port 8890. |
| Text works, speech does not | `docker compose ps` and `docker compose logs --tail=80 voice`. External synthesis must return mono 16-bit WAV. |
| Sentences end too early | A turn ends after about 640 ms of silence. Check the microphone level and the speech threshold in the settings. |
| Commands are misunderstood | Choose a [larger Whisper model](speech.md#choose-a-whisper-model) or an external service on a GPU. |
| Slow under load | Set `VOICE_THREADS=1` if a language model shares the CPU. |

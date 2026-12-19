# Operations

## Ports and storage

The containers use the host network, run as UID 10001 and have a read-only root filesystem.

| Item | Default | Purpose |
| --- | --- | --- |
| Gateway | `127.0.0.1:8891` | Console, chat, audio and realtime API |
| Speech service | `127.0.0.1:8892` | Used by the gateway only |
| speech.cpp | `127.0.0.1:8890` | Your own server for Haru, optional |
| Wyoming | off, port 10300 | Home Assistant only, no authentication |
| Volume `bridge_state` | `/data/settings.json` | Saved settings and upstream keys in plain text, mode 0600 |
| | `/data/auth.json` | Salted hash of the console password, mode 0600 |
| | `/data/tokens.json` | Names, permissions and hashes of the API tokens, mode 0600 |
| Volume `speech_models` | `/models` | Downloaded speech models, replaceable |

## HTTPS

Use a reverse proxy with a trusted certificate and an internal hostname. In Nginx Proxy Manager, forward to the host address and port 8891 and enable WebSockets. The proxy must preserve the Host and Authorization headers and set `X-Forwarded-Proto`, so that the session cookie is only sent over HTTPS. For a custom Nginx location:

```nginx
proxy_http_version 1.1;
proxy_set_header Host $http_host;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
proxy_set_header X-Forwarded-Proto $scheme;
proxy_read_timeout 3700s;
proxy_buffering off;
client_max_body_size 9m;
```

WebSocket clients then use `wss://` instead of `ws://`.

## Configuration

Addresses, access keys, the speech model and resource limits are set in `.env`. Run `docker compose up -d` after a change. Targets and models can also be changed on the settings page.

- A value saved on the settings page takes precedence over `.env`. An empty saved value also counts.
- If you change `VOICE_TOKEN`, update a value saved on the settings page as well.
- External recognition must accept OpenAI-style uploads and return JSON with a `text` field. External synthesis must support `response_format=wav` and return mono 16-bit WAV.

## Updates

1. Back up `.env` and the `bridge_state` volume. Both contain secrets.
2. Note the current commit with `git rev-parse HEAD`, run `git pull --ff-only` and read the [changelog](../CHANGELOG.md).
3. Run `docker compose up -d --build`, then the [checks](installation.md#4-check-the-installation).

To go back, check out the noted commit, restore the matching settings backup and rebuild. `docker compose down` keeps the volumes. With `-v` it deletes settings and models.

## Moving from VoxBridge

Until December 2026 the project was called VoxBridge. Compose now uses a new project name, so it would start with empty volumes next to the old containers. Move an existing installation once, in its directory:

```bash
docker compose -p voxbridge --profile voice down
git remote set-url origin https://github.com/AlexRosbach/PalaverBridge.git
git pull --ff-only
docker compose build
docker compose create
for volume in bridge_state speech_models; do
  docker volume inspect "voxbridge_$volume" >/dev/null 2>&1 || continue
  docker run --rm --user 0 --entrypoint cp \
    -v "voxbridge_$volume:/from:ro" -v "palaverbridge_$volume:/to" \
    local/palaverbridge:0.1.0 -a /from/. /to/
done
docker compose up -d
```

`.env`, keys and API routes stay the same. Open the console, choose the new password and check the settings, then delete the old volumes with `docker volume rm voxbridge_bridge_state voxbridge_speech_models`.

In Home Assistant, reload the Wyoming integration and select the PalaverBridge services and voice again in each assistant.

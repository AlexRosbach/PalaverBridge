# Deployment and operations

## Network and storage

The Linux host network makes host-local model servers reachable at 127.0.0.1. VoxBridge binds its HTTP server to the configured IPv4 address. It uses no Docker socket, host filesystem mounts or GPU devices. Containers run as UID 10001 with a read-only root filesystem, a temporary working directory and writable named volumes.

| Item | Default | Scope |
| --- | --- | --- |
| HTTP / WebSockets | `127.0.0.1:8891` | Browser, chat and audio API |
| Optional CPU service | `127.0.0.1:8892` | Gateway only |
| Existing speech.cpp | `127.0.0.1:8890` | Optional existing process, started outside Compose |
| Wyoming | Off, configurable TCP 10300 | Home Assistant only |
| `bridge_state` | `/data/settings.json` | Changed settings and upstream credentials, mode 0600 |
| `speech_models` | `/models` | Downloaded model cache, one folder for each larger Whisper model |

Run `sh init.sh` once. The optional switches `--lan`, `--voice` and `--wyoming` select the bind address, CPU profile and unauthenticated Wyoming listener respectively. Keep the listener off until source restrictions are in place. Configure `WYOMING_CLIENT_IP` before enabling it on a LAN. Set `WYOMING_DIALOGUE=1` only for the experimental Haru conversation handler.

## Private HTTPS

For Nginx Proxy Manager use a dedicated internal hostname, forward to the assigned host IP and port 8891, enable WebSockets and select a trusted TLS certificate. Preserve the Host and Authorization headers. Limit access to the intended internal clients. Do not expose this service publicly. If using a custom Nginx location, the relevant directives are below.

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

Use these directives in an existing proxy location. Avoid duplicate directives in generated locations. When connecting through an SSH tunnel, bind the local end to 127.0.0.1. For HTTPS URLs change `ws://` to `wss://` at WebSocket clients.

## Configuration precedence

The UI stores only the fields changed by an administrator. Stored overrides take precedence over the same fields in `.env`. Settings are persisted using an atomic file replacement. A blank saved field overrides the environment with an empty value. Listener addresses, access keys, worker resources and the Compose profile are managed through `.env`. Recreate containers with `docker compose up -d` after environment changes. If you rotate `VOICE_TOKEN`, synchronize any UI override with the value used by the voice worker.

Set either external speech URL independently, or both to avoid the CPU worker entirely. External transcription must accept OpenAI multipart uploads and return JSON with a text field. External synthesis must support `response_format=wav` and return mono PCM16 WAV. Unconfigured speech routes use the local worker. Clear `HARU_WS_URL` if using only a conventional chat backend.

## Updates and rollback

1. Save a protected copy of `.env` and the named `bridge_state` volume. The worker model cache is replaceable. Keep keys out of support tickets and CI logs.
2. Run `git rev-parse HEAD` and record the commit. Pull with `git pull --ff-only`, verify the changelog and run `docker compose config --quiet`.
3. Run `docker compose up -d --build` and the probes in the [quick start](Start-DE.md). If disabling the voice profile, stop the worker with `docker compose --profile voice stop voice` first.
4. To roll back, restore the previous checkout and compatible settings backup and rebuild. `docker compose down` preserves named volumes. Adding `-v` deletes saved configuration and models.

The [security policy](../SECURITY.md) explains key rotation and action authorization.

# Haru-4B on your own server

[Deutsche Anleitung](haru-einrichten.md)

Haru-4B is an open speech model for live conversations. It listens and speaks at the same time, so you can interrupt it. [speech.cpp](https://github.com/nyosegawa/speech.cpp) runs it as a server, and PalaverBridge connects to that server.

Haru is a base model for research. It chats naturally, but it is not an assistant: it invents facts, does not follow instructions reliably and sometimes repeats itself or falls silent. For tasks, connect a language model or an agent instead.

## What you need

- A Linux server with an x86-64 processor and glibc 2.34 or later, for example Ubuntu 22.04 or Debian 12
- A graphics card with Vulkan support (NVIDIA, AMD or Intel)
- Enough free graphics memory and disk space for one of these variants:

| Variant | Download | Graphics memory | When to use it |
| --- | --- | --- | --- |
| `haru-4b:q8_0` | 6.6 GB | 8 GB, with nothing else running on the card | Recommended |
| `haru-4b` (F16) | 10.6 GB | 12 GB | Closest to the original |
| `haru-4b:q4_k` | 4.5 GB | 6 GB | Last resort, the text can contain stray characters |

A conversation only works if the card computes each step in less than 133 ms. The speech.cpp project measured 34 ms with `q8_0` on an RTX 2080. A language model on the same card needs its own memory in addition. A processor alone is usually too slow.

## 1. Check the graphics driver

```bash
sudo apt update
sudo apt install -y curl unzip libvulkan1 vulkan-tools
vulkaninfo --summary
```

Your graphics card must appear in the list. If you get an error or only see `llvmpipe`, the Vulkan driver is missing:

- **NVIDIA:** Drivers for servers often contain only the compute part. Also install `libnvidia-gl-<version>` with the version that `nvidia-smi` shows, for example `libnvidia-gl-580`. For a `-server` driver, use the package with the same ending.
- **AMD, Intel:** Install `mesa-vulkan-drivers`. If the card is still missing, add your user to the `render` group and sign in again.

## 2. Install speech.cpp and download Haru

Run this as the user that will operate Haru, not as root:

```bash
curl -fsSL https://raw.githubusercontent.com/nyosegawa/speech.cpp/main/install.sh | sh
~/.local/bin/speech devices
~/.local/bin/speech pull haru-4b:q8_0
```

The installer checks the download and changes nothing outside your home directory. `speech devices` must list your graphics card. If it does not, the installer chose the CPU version: finish step 1 and run the installer again.

## 3. Start Haru as a service

```bash
sudo tee /etc/systemd/system/haru.service >/dev/null <<EOF
[Unit]
Description=Haru-4B speech dialogue
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
Environment=SPEECH_NO_UPDATE_CHECK=1
ExecStart=$HOME/.local/bin/speech serve haru-4b:q8_0 --port 8890 --language de --name Haru --persona "Eine freundliche Person, die kurz und natürlich auf Deutsch antwortet."
Restart=on-failure
RestartSec=10
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now haru
journalctl -u haru -f
```

Wait for the line with `Ready at http://127.0.0.1:8890/`, then leave the log with Ctrl+C.

`--language`, `--name` and `--persona` describe who Haru is. Keep at least the language and one more field, otherwise Haru often picks a language of its own. Write the persona in the language Haru should speak.

## 4. Connect PalaverBridge

**On the same server** there is nothing to enter. PalaverBridge already uses `ws://127.0.0.1:8890/v1/dialogue`. Check the connection:

```bash
curl -fsS http://127.0.0.1:8890/v1/models
docker compose exec bridge python probe.py --haru
```

Open **Calls**, refresh the status in the top bar, select **Haru** and start talking. Use headphones, otherwise Haru hears itself.

**On another server in your LAN**, Haru has to accept requests from the network. On the Haru server:

```bash
sudo sed -i 's/--port 8890/--host 0.0.0.0 --port 8890/' /etc/systemd/system/haru.service
sudo systemctl daemon-reload
sudo systemctl restart haru
```

In PalaverBridge, open **Settings → Haru**, enter `ws://HARU-IP:8890/v1/dialogue` as the WebSocket address and save. Check the connection on the PalaverBridge server:

```bash
curl -fsS http://HARU-IP:8890/v1/models
docker compose exec bridge python probe.py --haru
```

speech.cpp has no password and no encryption, so every device in the LAN can then use Haru. Never forward port 8890 to the internet. With an active `ufw` firewall, open the port on the Haru server for PalaverBridge only:

```bash
sudo ufw allow from PALAVERBRIDGE-IP to any port 8890 proto tcp
```

**Across a network you do not trust**, keep Haru on `127.0.0.1` and open an SSH tunnel on the PalaverBridge server. Both ports must be 8890, and the address in PalaverBridge stays the default:

```bash
ssh -NT -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
  -L 127.0.0.1:8890:127.0.0.1:8890 user@haru-server
```

## Adjust it

| Goal | Change |
| --- | --- |
| Another voice | Record at least 3 seconds of a voice you are allowed to use as `voice.wav`. Add `--add-voice me=/path/voice.wav --voice me` to `ExecStart`. |
| Less graphics memory | Lower the call duration under **Settings → Haru**. 10 minutes need about 0.3 GB, 60 minutes about 1.7 GB. |
| Answers are cut off or missing | Adjust the volume threshold under **Settings → Haru**. |
| Update | `~/.local/bin/speech update && sudo systemctl restart haru` |

After changing the service file, run `sudo systemctl daemon-reload && sudo systemctl restart haru`.

## Troubleshooting

| Problem | Check |
| --- | --- |
| Haru is not available | `systemctl status haru`, then `curl http://127.0.0.1:8890/v1/models` on the PalaverBridge server, with the IP of the Haru server in a LAN |
| The service stops while loading | The graphics memory is probably full. Check `nvidia-smi`, end other programs or choose a smaller variant. |
| The call ends after a few seconds or stutters | The card is too slow or shared. `journalctl -u haru` shows the reason. |
| HTTP 403 `host_not_allowed` | Haru runs without `--host 0.0.0.0` and only accepts `127.0.0.1`. In a tunnel, use the same port on both sides. |
| Haru is busy | It holds one conversation at a time. End the other call. |
| Haru speaks another language | Check `--language` and `--persona` in the service file. |

## Remove it

```bash
sudo systemctl disable --now haru
sudo rm /etc/systemd/system/haru.service
rm -rf ~/.local/share/speech.cpp ~/.local/bin/speech ~/.cache/speech.cpp
```

## Sources and license

Haru-4B by higurashi-ai uses the Apache License 2.0, see [the model files](https://huggingface.co/sakasegawa/Haru-4B-GGUF). Sizes, memory and speed come from the [speech.cpp documentation](https://github.com/nyosegawa/speech.cpp/blob/main/docs/models/haru.md) for version 0.20.0. The graphics memory column adds a small reserve.

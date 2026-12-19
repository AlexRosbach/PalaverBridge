# Haru-4B auf dem eigenen Server

[English version](haru.md)

Haru-4B ist ein offenes Sprachmodell für Live-Gespräche. Es hört und spricht gleichzeitig, du kannst ihm also ins Wort fallen. [speech.cpp](https://github.com/nyosegawa/speech.cpp) stellt es als Dienst bereit, PalaverBridge verbindet sich damit.

Haru ist ein Grundmodell für die Forschung. Es plaudert natürlich, ist aber kein Assistent: Es erfindet Fakten, befolgt Anweisungen nicht zuverlässig und wiederholt sich manchmal oder verstummt. Für Aufgaben verbinde besser ein Sprachmodell oder einen Agenten.

## Das brauchst du

- Einen Linux-Server mit x86-64-Prozessor, zum Beispiel mit Ubuntu 22.04 oder Debian 12 (oder neuer)
- Eine Grafikkarte mit Vulkan (NVIDIA, AMD oder Intel)
- Genug freien Grafikspeicher und Plattenplatz für eine dieser Varianten:

| Variante | Download | Grafikspeicher | Wann |
| --- | --- | --- | --- |
| `haru-4b:q8_0` | 6,6 GB | 8 GB, wenn sonst nichts auf der Karte läuft | Empfohlen |
| `haru-4b` (F16) | 10,6 GB | 12 GB | Am nächsten am Original |
| `haru-4b:q4_k` | 4,5 GB | 6 GB | Notlösung, im Text können wirre Zeichen auftauchen |

Ein Gespräch klappt nur, wenn die Karte jeden Schritt in weniger als 133 ms berechnet. Das speech.cpp-Projekt hat mit `q8_0` auf einer RTX 2080 34 ms gemessen. Ein weiteres Sprachmodell auf derselben Karte braucht zusätzlichen Speicher. Nur mit dem Prozessor ist es meist zu langsam.

## 1. Grafiktreiber prüfen

```bash
sudo apt update
sudo apt install -y curl unzip libvulkan1 vulkan-tools
vulkaninfo --summary
```

Deine Grafikkarte muss in der Liste stehen. Kommt ein Fehler oder siehst du nur `llvmpipe`, fehlt der Vulkan-Treiber:

- **NVIDIA:** Treiber für Server enthalten oft nur den Rechenteil. Installiere zusätzlich `libnvidia-gl-<Version>` passend zur Version aus `nvidia-smi`, zum Beispiel `libnvidia-gl-580`. Bei einem `-server`-Treiber nimm das Paket mit derselben Endung.
- **AMD, Intel:** Installiere `mesa-vulkan-drivers`. Fehlt die Karte weiterhin, füge deinen Benutzer der Gruppe `render` hinzu und melde dich neu an.

## 2. speech.cpp installieren und Haru laden

Führe das mit dem Benutzer aus, unter dem Haru laufen soll, nicht als root:

```bash
curl -fsSL https://raw.githubusercontent.com/nyosegawa/speech.cpp/main/install.sh | sh
~/.local/bin/speech devices
~/.local/bin/speech pull haru-4b:q8_0
```

Das Installationsskript prüft den Download und ändert nur dein Benutzerverzeichnis. `speech devices` muss deine Grafikkarte zeigen. Fehlt sie, wurde die CPU-Version installiert: Schließe Schritt 1 ab und starte die Installation noch einmal.

## 3. Haru als Dienst starten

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

Warte auf die Zeile mit `Ready at http://127.0.0.1:8890/` und beende die Anzeige mit Strg+C.

Mit `--language`, `--name` und `--persona` beschreibst du, wer Haru ist. Lass mindestens die Sprache und eine weitere Angabe stehen, sonst wählt Haru oft selbst eine Sprache.

## 4. Mit PalaverBridge verbinden

**Auf demselben Server** musst du nichts eintragen. PalaverBridge nutzt bereits `ws://127.0.0.1:8890/v1/dialogue`. Prüfe die Verbindung im PalaverBridge-Ordner:

```bash
curl -fsS http://127.0.0.1:8890/v1/models
docker compose exec bridge python probe.py --haru
```

Öffne **Gespräche**, aktualisiere oben den Status, wähle **Haru** und sprich los. Nimm Kopfhörer, sonst hört Haru sich selbst.

**Auf einem anderen Server im LAN** muss Haru auch Anfragen aus dem Netz annehmen. Auf dem Haru-Server:

```bash
sudo sed -i 's/--port 8890/--host 0.0.0.0 --port 8890/' /etc/systemd/system/haru.service
sudo systemctl daemon-reload
sudo systemctl restart haru
```

Trage dann in PalaverBridge unter **Einstellungen → Haru** als WebSocket-Adresse `ws://HARU-IP:8890/v1/dialogue` ein und speichere. Prüfe die Verbindung auf dem PalaverBridge-Server:

```bash
curl -fsS http://HARU-IP:8890/v1/models
docker compose exec bridge python probe.py --haru
```

speech.cpp hat weder Passwort noch Verschlüsselung: Jedes Gerät im LAN kann Haru dann benutzen. Leite Port 8890 nie ins Internet weiter. Mit einer aktiven `ufw`-Firewall gibst du ihn auf dem Haru-Server nur für PalaverBridge frei:

```bash
sudo ufw allow from PALAVERBRIDGE-IP to any port 8890 proto tcp
```

**Über ein fremdes Netz** lässt du Haru auf `127.0.0.1` und öffnest auf dem PalaverBridge-Server einen SSH-Tunnel. Beide Ports müssen 8890 sein, die Adresse in PalaverBridge bleibt der Standard:

```bash
ssh -NT -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
  -L 127.0.0.1:8890:127.0.0.1:8890 benutzer@haru-server
```

## Anpassen

| Ziel | Änderung |
| --- | --- |
| Andere Stimme | Nimm mindestens 3 Sekunden einer Stimme, die du nutzen darfst, als `stimme.wav` auf. Ergänze in `ExecStart` `--add-voice ich=/pfad/stimme.wav --voice ich`. |
| Weniger Grafikspeicher | Verringere die Gesprächsdauer unter **Einstellungen → Haru**. 10 Minuten brauchen etwa 0,3 GB, 60 Minuten etwa 1,7 GB. |
| Antworten werden abgeschnitten oder fehlen | Passe die Lautstärkeschwelle unter **Einstellungen → Haru** an. |
| Aktualisieren | `~/.local/bin/speech update && sudo systemctl restart haru` |

Nach Änderungen an der Dienstdatei: `sudo systemctl daemon-reload && sudo systemctl restart haru`.

## Probleme lösen

| Problem | Prüfen |
| --- | --- |
| Haru ist nicht verfügbar | `systemctl status haru`, dann auf dem PalaverBridge-Server `curl http://127.0.0.1:8890/v1/models`, im LAN mit der IP des Haru-Servers |
| Der Dienst bricht beim Laden ab | Vermutlich ist der Grafikspeicher voll. Prüfe `nvidia-smi`, beende andere Programme oder nimm eine kleinere Variante. |
| Das Gespräch endet nach wenigen Sekunden oder stockt | Die Karte ist zu langsam oder ausgelastet. Den Grund zeigt `journalctl -u haru`. |
| HTTP 403 `host_not_allowed` | Haru läuft ohne `--host 0.0.0.0` und nimmt nur `127.0.0.1` an. Nutze im Tunnel auf beiden Seiten denselben Port. |
| Haru ist belegt | Es führt nur ein Gespräch gleichzeitig. Beende das andere. |
| Haru spricht eine andere Sprache | Prüfe `--language` und `--persona` in der Dienstdatei. |

Entfernen, Quellen und Lizenz stehen in der [englischen Fassung](haru.md#remove-it).

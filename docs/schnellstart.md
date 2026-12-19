# Schnellstart

Du brauchst einen Linux-Rechner mit Docker und Compose v2. Die vollständige Anleitung gibt es [auf Englisch](installation.md).

## 1. Starten

```bash
git clone https://github.com/AlexRosbach/PalaverBridge.git
cd PalaverBridge
sh init.sh --voice
docker compose up -d --build
```

`init.sh` legt die Datei `.env` mit zufälligen Schlüsseln an. Zunächst ist PalaverBridge nur auf dem Rechner selbst erreichbar. Mit `--lan` lauscht es im Heimnetz. Beim ersten Start lädt der Sprachdienst etwa 211 MB herunter.

## 2. Passwort festlegen

Das Mikrofon funktioniert nur über HTTPS oder localhost. Von einem anderen Rechner aus hilft ein SSH-Tunnel:

```bash
ssh -NT -L 127.0.0.1:8891:127.0.0.1:8891 benutzer@server
```

Hast du mit `--lan` installiert, setze hinter den ersten Port statt `127.0.0.1` die Adresse des Servers.

Öffne <http://127.0.0.1:8891/settings> und lege ein Passwort mit mindestens 8 Zeichen fest. Es gilt für Einstellungen und Gespräche. Mach das gleich nach dem Start, denn der erste Besucher bestimmt das Passwort. Nach 60 Minuten schließt sich die Ersteinrichtung. `docker compose restart bridge` öffnet sie wieder.

Passwort vergessen? So legst du ein neues fest, die Einstellungen bleiben erhalten:

```bash
docker compose exec bridge python reset_password.py
docker compose restart bridge
```

## 3. Dienst verbinden

Trage in den Einstellungen mindestens ein Ziel ein, zum Beispiel unter **Sprachmodell** die Adresse einer OpenAI-kompatiblen API mit `/v1` am Ende und die genaue Modellkennung. Speichern, zur Seite **Gespräche** wechseln und das Gespräch starten.

Hermes, OpenClaw und Home Assistant können echte Aktionen ausführen. Teste sie zuerst mit einer reinen Frage.

## 4. Prüfen

```bash
docker compose exec bridge python probe.py --voice
```

Werden Befehle falsch verstanden, hilft ein größeres Modell. Mit `VOICE_MODEL=medium` in der `.env` sinken die Wortfehler in unserem Test auf etwa ein Drittel, dafür dauert jeder Satz auf zwei CPU-Threads 9 bis 13 Sekunden. [Vergleich der Modelle](speech.md#choose-a-whisper-model)

## Weiter

- [Haru-4B auf dem eigenen Server einrichten](haru-einrichten.md)
- [Open WebUI](clients/open-webui.md), [Home Assistant](clients/home-assistant.md), [Hermes](clients/hermes.md) und [OpenClaw](clients/openclaw.md) verbinden
- [HTTPS, Updates und Datensicherung](operations.md)
- [Hilfe bei Problemen](installation.md#troubleshooting)

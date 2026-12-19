# VoxBridge und Hermes Agent

## In Hermes sprechen

Für den Sprachchat nutzt du die vorhandenen OpenAI-kompatiblen Audioanbieter von Hermes. Dafür brauchst du keine Erweiterung auf dem Client. Das lokale VoxBridge-Profil `voice` erkennt Deutsch mit Whisper und spricht Antworten mit Piper. Dein Hermes-Profil antwortet weiter mit seinem bisherigen Modell, etwa Qwen. Die 128k-Konfiguration bleibt unverändert. Dieses Gespräch läuft abwechselnd in einzelnen Sprachbeiträgen. Harus direkter Sprachdialog ist separat in VoxBridge verfügbar.

| Feld in Hermes | Wert |
|---|---|
| Voice Chat Mode | `chained` |
| Anbieter für STT und TTS | jeweils `openai` |
| Basis-URL für beide Dienste | `http://LLM-02:8891/v1` |
| Schlüssel für beide Dienste | Wert von `AUDIO_API_KEY` aus VoxBridge |
| STT-Modell und Sprache | `whisper-1` und `de` |
| TTS-Modell und Stimme | `piper` und `thorsten` |
| Streaming STT und direkte Clientverbindung | beide aus |

1. Auf LLM-02 das Compose-Profil `voice` aktivieren. Bei getrennten Rechnern muss der Hermes-Server VoxBridge erreichen. `127.0.0.1` gilt nur auf demselben Host im selben Netzwerk-Namensraum. Nutze eine interne HTTPS-Adresse oder im geschützten Netz die LAN-IP von LLM-02 für `BIND_IP` und die URL. Den Zugriff per Firewall auf die vorgesehenen Rechner beschränken. HTTP überträgt Schlüssel und Audio im Klartext.
2. Falls die Oberfläche einzelne Felder ausblendet, [audio.example.yaml](audio.example.yaml) mit der bestehenden `config.yaml` und [audio.env.example](audio.env.example) mit der `.env` des gewählten Hermes-Profils zusammenführen. Im Standardprofil liegen beide Dateien unter `~/.hermes/`. Alle drei URL-Einträge anpassen. Nur die Basis bis einschließlich `/v1` eintragen. Hermes ergänzt `/audio/transcriptions` und `/audio/speech`.
3. Im Profil `VOICE_TOOLS_OPENAI_KEY` auf den Wert von `AUDIO_API_KEY` setzen. Vorhandene abweichende Einträge unter `stt.openai.api_key` und `tts.openai.api_key` prüfen. Für beide Dienste muss derselbe lokale Audioschlüssel gelten. Den globalen `OPENAI_API_KEY` und die Modellverbindung unverändert lassen.
4. Hermes nach Änderungen neu starten. In der Webapp über HTTPS oder lokal über `localhost` das Mikrofon erlauben und den Sprachchat starten. Zum Test „Was ist drei plus vier?“ sagen. Erwartet werden ein deutscher Text und die gesprochene Antwort „Sieben“.

Bei HTTP 401 die Schlüssel prüfen, bei 403 die Berechtigung. Der Audioschlüssel erlaubt ausschließlich Spracherkennung und Sprachausgabe. Wenn die Hermes-Version eigene Audio-URLs ignoriert, den Test abbrechen und die tatsächliche Zieladresse prüfen.

## Aus VoxBridge mit Hermes sprechen

Diese zweite Richtung ist optional. Sie nutzt den eingebauten API-Server von Hermes. Wenn er bereits läuft, genügen seine Basis-URL, sein Schlüssel und der Modellname in den VoxBridge-Einstellungen.

1. Bei Bedarf [gateway.env.example](gateway.env.example) im Profil des Hermes-Gateways ergänzen. Einen eigenen zufälligen `API_SERVER_KEY` setzen, `API_SERVER_ENABLED=true` aktivieren und das Gateway neu starten. Die Vorlage bindet lokal. Für andere Rechner einen internen HTTPS-Proxy oder eine geschützte LAN-Adresse in `API_SERVER_HOST` verwenden. Nur VoxBridge sollte den Port erreichen.
2. In VoxBridge die drei Werte unten eintragen. Der Name `Hermes-01` ist ein Beispiel. Die Modell-ID liefert der authentifizierte Abruf von `GET /v1/models` am Gateway. Für das Standardprofil lautet sie meist `hermes-agent`.
3. In VoxBridge das Ziel **Hermes** wählen. VoxBridge sendet `POST /v1/chat/completions` und hält die Kennung `X-Hermes-Session-Id` für die Dauer des Anrufs konstant. Ein neuer Anruf erhält eine neue Kennung.

```dotenv
HERMES_BASE_URL=http://Hermes-01:8642/v1
HERMES_API_KEY=HIER_DEN_API_SERVER_KEY_DES_HERMES_PROFILS_EINSETZEN
HERMES_MODEL=hermes-agent
```

Der API-Schlüssel erlaubt Aufträge mit den Rechten des Profils. Für Sprache ein eingeschränktes Profil wählen und die vorhandenen Sandbox-Grenzen beibehalten. Bei aktiviertem `gateway.multiplex_profiles` gilt für ein Profil z. B. `http://Hermes-01:8642/p/baby-isaac/v1` mit dessen eigenem `API_SERVER_KEY`.

## Optional einmalig Haru über Text fragen

Ein OpenAI-kompatibler Textclient kann an derselben VoxBridge-Basis-URL das Modell `haru-4b` mit `HARU_TARGET_KEY` über `POST /v1/chat/completions` ansprechen. Dafür müssen das Profil `voice` und Haru laufen. Nur die letzte Nutzerfrage mit höchstens 400 Zeichen wird vorgelesen. Harus eigene Textantwort kann unvollständig oder falsch sein. Kein Verlauf und kein Tool-Calling. Als Hauptmodell für Hermes mit aktivierten Werkzeugen eignet sich dieser Modus nicht.

[Hermes Voice-Chat](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/voice-mode.md) · [STT und TTS](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/tts.md) · [API-Server](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/api-server.md) · [Profil-Routing](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/messaging/open-webui.md)

# Open WebUI mit VoxBridge

Öffne **Administrator → Einstellungen → Audio → Sprachanrufe**. Diese Werte betreffen den Server und können für alle Benutzer gelten. Wähle zunächst den direkten Gesprächsmodus.

| Feld | Wert |
| --- | --- |
| Anrufmodus | Echtzeit |
| Anbieter | OpenAI / kompatibel |
| API-Basis-URL | `http://<interne-IP>:8891/v1` oder die interne HTTPS-URL mit `/v1` |
| API-Schlüssel | Wert von `BRIDGE_API_KEY` |
| Echtzeit-Modell | `haru-4b` |
| Stimme | `emma` |
| Transkriptionsmodell für Eingaben | `whisper-1` |
| Eingabeparameter und Prompt-Vorlage | Beide leer lassen |

Speichern, einen neuen Chat öffnen und den Anruf starten. Den WebSocket baut der Open-WebUI-Server auf. Bei vorgeschaltetem Proxy müssen WebSocket-Upgrades erlaubt sein. Gib keine URL ein, die bereits auf `/realtime` endet.

Die direkte Haru-Verbindung verwendet die Persona, Sprache und Stimme von speech.cpp. Der Stimmenname ist hier ein Platzhalter. Für diesen Modus erzeugt VoxBridge kein Benutzertranskript. Haru erhält keine Agentenwerkzeuge oder Chat-Anweisungen aus Open WebUI.

## Gewähltes Chatmodell verwenden

Ändere das Echtzeit-Modell auf `openwebui` und belasse den Schlüssel. Aktiviere das Compose-Profil `voice` oder konfiguriere beide Sprachdienste. Die Bridge übergibt das erkannte Deutsch per `generate_chat_completion` an Open WebUI. Dort antwortet das ausgewählte Modell, beispielsweise Qwen. VoxBridge liest das Ergebnis mit dem konfigurierten TTS-Dienst vor. Die direkte Haru-Stimme kommt in diesem Modus nicht zum Einsatz.

## Weitere Optionen

- Für ein festes Backend kannst du `llm`, `hermes`, `openclaw` oder `homeassistant` zusammen mit dem jeweils [passenden Zielschlüssel](../../docs/API.md) wählen. Diese Modelle adressieren den Dienst direkt. Wer den Anruf nutzen darf, kann dessen Berechtigungen nutzen.
- Die getrennten Standardanbieter für Sprache-zu-Text und Text-zu-Sprache können dieselbe `/v1`-Basis verwenden. Nimm als Schlüssel `AUDIO_API_KEY` und als Modell `whisper-1` bzw. `piper` mit Stimme `thorsten`. Für direkte Anrufe müssen diese Felder nicht geändert werden.
- Ein Test mit „Welcher Wochentag folgt auf Montag?“ prüft die Antwort ohne eine Aktion auszulösen.

[Open WebUI Realtime Voice](https://docs.openwebui.com/features/voice/realtime-voice/) · [speech.cpp Server](https://github.com/nyosegawa/speech.cpp/blob/main/docs/server.md)

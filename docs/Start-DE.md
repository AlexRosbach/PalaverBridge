# VoxBridge auf einem Linux-Host

## 1. Starten

Du brauchst Docker mit Compose v2 und Zugriff auf das private Repository. Bei einem vorhandenen Checkout im Projektverzeichnis beginnen. Die folgenden Befehle gelten für einen abgeschotteten LAN-Host. Für eine Bindung auf localhost `--lan` weglassen.

```bash
git clone git@github.com:AlexRosbach/VoxBridge.git
cd VoxBridge
sh init.sh --lan --voice
grep '^BIND_IP=' .env
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

`init.sh` erzeugt einmalig getrennte Schlüssel und überschreibt keine bestehende `.env`. Bei mehreren Netzwerkkarten die LAN-IP explizit setzen, zum Beispiel `sh init.sh 192.168.1.12 --voice`. Falls der Download der Sprachmodelle noch läuft, siehst du den Fortschritt mit `docker compose logs -f voice`. Der erste Download braucht Internetzugang.

## 2. Oberfläche öffnen

Für das Mikrofon nutze HTTPS mit einem internen Proxy oder einen SSH-Tunnel. Beim Tunnel aus dem LAN die Beispiel-IP durch den Wert von `BIND_IP` ersetzen. Diesen Befehl auf dem eigenen Rechner starten.

```bash
ssh -NT -L 127.0.0.1:8891:192.168.1.12:8891 debian@192.168.1.12
```

Für eine Bindung auf localhost hinter dem ersten Port die `127.0.0.1` des Servers verwenden. Die Zugangsdaten stehen auf dem Server. Zeige sie nur in einer privaten Konsole an.

```bash
grep -E '^(ADMIN_API_KEY|UI_API_KEY|BRIDGE_API_KEY)=' .env
```

| Ziel | Adresse über Tunnel | Schlüssel |
| --- | --- | --- |
| Einstellungen | [localhost:8891/settings](http://127.0.0.1:8891/settings) | `ADMIN_API_KEY` |
| Telefonieren und Chatten | [localhost:8891](http://127.0.0.1:8891/) | `UI_API_KEY` |
| Open WebUI auf einem anderen Host | `http://<LAN-IP>:8891/v1` im vertrauenswürdigen Netz | `BRIDGE_API_KEY` |

Oben rechts wechselst du zwischen Deutsch und Englisch sowie zwischen dunklem und hellem Design.

Im Adminbereich kann jeder Anbieter einzeln konfiguriert werden. Bereits gespeicherte Geheimnisse werden nicht zurückgeschickt. Bei einem Serverwechsel den zugehörigen Schlüssel erneut eingeben oder ausdrücklich löschen. Die meisten Änderungen gelten nach dem Speichern sofort. Beende vorher aktive Gespräche.

## 3. Wer antwortet?

- **Haru** ist für direkte Audio-Gespräche mit speech.cpp gedacht. Der bereits gestartete Dienst auf `ws://127.0.0.1:8890/v1/dialogue` kann weiterlaufen. Seine Persona und Stimme kommen vom Modellserver. Leere die Adresse, wenn du diesen Dienst nicht brauchst.
- **Sprachmodell** verbindet eine OpenAI-kompatible API. Für Strata auf demselben Host als Basis `http://127.0.0.1:11434/v1` eintragen, sofern dieser Port stimmt. Mit `curl -fsS http://127.0.0.1:11434/v1/models` die genaue Modellkennung nachsehen. Die Kontextlänge, etwa 128k, bleibt am Modellserver eingestellt. Gesprochene Sitzungen halten höchstens acht abgeschlossene Dialogpaare im Speicher.
- **Hermes, OpenClaw und Home Assistant** bekommen nur den Auftrag, wenn du sie als Ziel wählst. Die API-Adresse und den Zugriff des jeweiligen Dienstes im entsprechenden Tab eintragen. Normale Sprachabfragen nutzen das CPU-Profil oder die eingestellten externen Sprachdienste. Deren Stimme unterscheidet sich von Haru.
- **Open WebUI** kann im Modus `openwebui` sein bereits ausgewähltes Modell verwenden. In diesem Fall braucht VoxBridge keine separate Strata-Verbindung.

## 4. Prüfen

```bash
docker compose exec bridge python probe.py
docker compose exec bridge python probe.py --voice
docker compose exec bridge python probe.py --haru
```

Den letzten Test nur mit freiem Haru ausführen. Er prüft den Audiofluss anhand stiller Frames. Der Sprachtest erzeugt einen kurzen deutschen Satz und transkribiert ihn. Bei externen Sprachdiensten geht dieser Satz an die eingetragenen Anbieter. Keiner der Tests gibt einem Agenten oder Gerät einen Auftrag.

**Grenze des Sprachtests**  
Der Test meldet Abweichungen und verlangt mindestens 60 % Wortfolgen-Übereinstimmung. Weil Piper denselben Satz jedes Mal etwas anders spricht, macht er bis zu drei Versuche. Ein positives Ergebnis beweist keine fehlerfreie Transkription. Bei der Überprüfung auf einem GitHub-Runner erkannte Whisper Base sieben von acht Wörtern, verwechselte aber „Sprachtest“ mit „Sprachdust“. Prüfe Namen, Zahlen und Verneinungen mit deinem Mikrofon. Für genauere Erkennung kannst du [ein größeres Whisper-Modell wählen](../voice/README.md#whisper-modell-wählen). Schütze kritische Aktionen zusätzlich durch Bestätigungen im jeweiligen Zielsystem.

## 5. Clients verbinden

Die Anleitungen für [Open WebUI](../integrations/openwebui/README.md), [Home Assistant](../integrations/homeassistant/README.md), [Hermes](../integrations/hermes/README.md) und [OpenClaw](../integrations/openclaw/README.md) beschreiben die jeweiligen Standardfunktionen. Für Home Assistant `WYOMING_BIND_IP` und `WYOMING_CLIENT_IP` in `.env` eintragen, danach `docker compose up -d` ausführen. Gerätebefehle zuerst mit einer reinen Statusabfrage ausprobieren.

### Häufige Probleme

| Beobachtung | Prüfen |
| --- | --- |
| Verbindung abgelehnt | Die IP muss vom jeweiligen Backend erreichbar sein. `127.0.0.1` in einem fremden Container zeigt auf diesen Container. |
| 401 oder 403 | Gültiger Schlüssel für genau dieses Ziel, Bearer-Header, bei einem Proxy ursprünglicher Hostname |
| Kein Mikrofon | HTTPS oder localhost, Browserfreigabe und WebSocket-Weiterleitung |
| Haru belegt | Anderen Anruf beenden. speech.cpp und Port 8890 prüfen. |
| Text geht, Sprache fehlt | `docker compose ps` und `docker compose logs --tail=80 voice`. Bei externem TTS wird Mono-WAV mit 16 Bit erwartet. |
| Satz endet zu früh | Mikrofonpegel und Sprachschwelle prüfen. Nach rund 640 ms Stille wird ein Beitrag abgeschlossen. |
| Befehle werden falsch verstanden | `VOICE_MODEL=medium` in der `.env` setzen oder einen externen Whisper-Dienst auf einer GPU eintragen. [Vergleich und Wartezeiten](../voice/README.md#whisper-modell-wählen) |
| Verzögerung unter Last | `VOICE_THREADS=1` ausprobieren. VRAM mit `nvidia-smi` prüfen. VoxBridge reserviert keine GPU und steuert den Modellserver nicht. |

[Mehr zu Updates und Datensicherung](Operations.md)

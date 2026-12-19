# Optionaler deutscher Sprachdienst

Whisper vergleicht bei der Decodierung fünf mögliche Wortfolgen (`beam_size=5`). Das kann zusätzliche CPU-Zeit kosten. Der Dienst wandelt gesprochene Aufträge in Text und fertige Antworten in Sprache um. Auf LLM‑02 rechnet er ausschließlich auf der CPU. Bei einem direkten Gespräch mit Haru kann er ausgeschaltet bleiben.

## Betrieb

Der Dienst verwendet das Hostnetz von Linux und lauscht ausschließlich auf `127.0.0.1:8892`. Die Bridge greift mit `VOICE_URL=http://127.0.0.1:8892/v1` und demselben `VOICE_TOKEN` zu. Wähle dafür einen eigenen, zufällig erzeugten Schlüssel mit mindestens 24 druckbaren ASCII-Zeichen ohne Leerzeichen. Kein Portforwarding und keine Freigabe am Reverse-Proxy erforderlich.

- `VOICE_THREADS` legt die Zahl der Whisper-CPU-Threads fest. Standard sind 2, erlaubt sind 1 bis 8. Bei konkurrierender Qwen-Last mit 1 beginnen.
- Plane mit `base` 1 bis 2 GiB RAM ein. Das ist ein Schätzwert, der Bedarf kann je nach Modell, Audiolänge und Antworttext höher liegen. Das Containerlimit `VOICE_MEMORY` steht auf 3 GiB.
- Beim ersten Start mit `base` lädt der Dienst ungefähr 211 MB von Hugging Face einschließlich dessen Downloadservern. Die Dateien werden unter `/models` im persistenten Volume abgelegt. Ohne beschreibbares Volume für UID/GID 10001 oder ohne anfänglichen Internetzugang schlägt der Start fehl. Bei schreibgeschütztem Container-Dateisystem zusätzlich ein beschreibbares tmpfs auf `/tmp` verwenden.
- Nach dem Erststart lädt der Dienst ausschließlich lokale Dateien, solange der Modellsatz vollständig bleibt. Er prüft die SHA‑256-Prüfsummen beider Gewichtsdateien. Bei einer Abweichung die gemeldete Datei aus dem Volume entfernen und den Dienst neu starten.
- Die Audiodaten bleiben bei der Inferenz auf dem Host. Größere Uploads können temporär in `/tmp` liegen. Das Zugriffsprotokoll ist deaktiviert. Für die Weitergabe von Transkripten an andere Systeme ist die Bridge zuständig.

## Whisper-Modell wählen

Setze `VOICE_MODEL` in der `.env` auf `base`, `small` oder `medium` und führe `docker compose up -d` aus. Ohne Angabe gilt `base`.

| Modell | Download | RAM für Whisper | Wortfehler | Fehlerfreie Sätze | Wartezeit pro Satz |
|---|---|---|---|---|---|
| `base` | 148 MB | 0,4 GiB | 16–18 % | 27 von 72 | 1–1,5 s |
| `small` | 486 MB | 0,7 GiB | 11–13 % | 36 von 72 | 3–4,5 s |
| `medium` | 1,5 GB | 1,6 GiB | 5 % | 52 von 72 | 9–13 s |

Gemessen im Dezember 2026 auf GitHub-Runnern mit zwei CPU-Threads (AMD EPYC 7763 und Arm Neoverse N2). Zwölf kurze Sätze, überwiegend Haussteuerung, wurden je dreimal mit der Piper-Stimme gesprochen. Die Werte zeigen das Verhältnis der Modelle. Mit deiner Stimme und deinem Mikrofon fallen sie anders aus. `large-v3-turbo` war im selben Test kaum genauer als `medium` und deutlich langsamer (14–21 s), deshalb steht es nicht zur Auswahl.

- Auch `medium` versteht nicht jeden Befehl richtig. Schütze kritische Aktionen weiterhin durch eine Bestätigung im Zielsystem.
- Für kürzere Wartezeiten `VOICE_THREADS` und `VOICE_CPUS` gemeinsam erhöhen, zum Beispiel auf 4. Mit dem Standard `VOICE_CPUS=2.0` bringen mehr Threads nichts.
- Schnell und genau wird es mit einer GPU. Trage dafür unter **Einstellungen → Sprache zu Text** einen OpenAI-kompatiblen Whisper-Dienst ein. `VOICE_MODEL` spielt dann keine Rolle.
- Größere Modelle liegen im Volume unter `/models/whisper-<Name>`. Ein nicht mehr benötigtes entfernst du mit `docker compose exec voice rm -r /models/whisper-medium`, nachdem du auf ein anderes gewechselt hast.

## Schnittstellen

Der Statusendpunkt ist nach dem Laden beider Modelle bereit.

```bash
curl -fsS http://127.0.0.1:8892/health
```

Beide POST-Routen erwarten `Authorization: Bearer <VOICE_TOKEN>`. Je ein Auftrag zur Erkennung und einer zur Ausgabe können gleichzeitig laufen. Ist das jeweilige Modell belegt, antwortet der Dienst mit HTTP 429.

| Route | Eingabe | Ausgabe |
|---|---|---|
| `POST /v1/audio/transcriptions` | Multipart-Feld `file` mit Dateinamen, optional `language=de`. Maximal 8 MiB für die Anfrage und 120 Sekunden Ton. WAV, WebM, Ogg, FLAC, MP3 oder MP4/M4A je nach Codec. | JSON mit Feld `text`. Stille kann leeren Text ergeben. |
| `POST /v1/audio/speech` | JSON mit `input` (1 bis 2500 Zeichen), `model=piper`, `voice=thorsten`, `response_format=wav` | WAV, 22.050 Hz, Mono, 16-Bit-PCM |

## Tests

Der Image-Build führt die HTTP-Tests mit Modellattrappen und einen PyAV-Test mit 24-kHz-PCM aus. Einen zusätzlichen Durchlauf mit den lokal vorhandenen Modellen kannst du im bereits gestarteten Sprachcontainer absetzen. Hierfür müssen beide Modelle vorübergehend zweimal in den Arbeitsspeicher passen. Für `medium` vorher `VOICE_MEMORY` auf mindestens `5g` setzen.

```bash
VOICE_TEST_MODELS=1 python -m unittest -v test_voice.ModelTest.test_real_models
```

## Quellen und Lizenzhinweise

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) und [Systran Whisper Base](https://huggingface.co/Systran/faster-whisper-base), [Small](https://huggingface.co/Systran/faster-whisper-small) und [Medium](https://huggingface.co/Systran/faster-whisper-medium) unter MIT. Verwendet wird das gewählte mehrsprachige Modell mit deutscher Erkennung und INT8 auf der CPU.
- [Piper](https://github.com/OHF-Voice/piper1-gpl) unter GPL-3.0-or-later. Die [deutsche Stimme Thorsten Medium](https://huggingface.co/rhasspy/piper-voices/blob/main/de/de_DE/thorsten/medium/MODEL_CARD) nennt CC0 für den Sprachdatensatz. Das Stimmen-Repository ist als MIT gekennzeichnet.
- Die Modelldateien stammen aus festgelegten Revisionen. Whisper ([Revisionen](service.py)) und [Thorsten](https://huggingface.co/rhasspy/piper-voices/commit/0ca208afc2a2ee102b1e961e72e0a7e4907be3d0) werden zur Laufzeit heruntergeladen und sind im Build-Kontext nicht enthalten.

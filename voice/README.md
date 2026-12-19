# Optionaler deutscher Sprachdienst

Whisper vergleicht bei der Decodierung fünf mögliche Wortfolgen (`beam_size=5`). Das kann zusätzliche CPU-Zeit kosten. Der Dienst wandelt gesprochene Aufträge in Text und fertige Antworten in Sprache um. Auf LLM‑02 rechnet er ausschließlich auf der CPU. Bei einem direkten Gespräch mit Haru kann er ausgeschaltet bleiben.

## Betrieb

Der Dienst verwendet das Hostnetz von Linux und lauscht ausschließlich auf `127.0.0.1:8892`. Die Bridge greift mit `VOICE_URL=http://127.0.0.1:8892/v1` und demselben `VOICE_TOKEN` zu. Wähle dafür einen eigenen, zufällig erzeugten Schlüssel mit mindestens 24 druckbaren ASCII-Zeichen ohne Leerzeichen. Kein Portforwarding und keine Freigabe am Reverse-Proxy erforderlich.

- `VOICE_THREADS` legt die Zahl der Whisper-CPU-Threads fest. Standard sind 2, erlaubt sind 1 bis 8. Bei konkurrierender Qwen-Last mit 1 beginnen.
- Plane für erste Tests 1 bis 2 GiB RAM ein. Das ist ein Schätzwert, der Bedarf kann je nach Audiolänge und Antworttext höher liegen.
- Beim ersten Start lädt der Dienst ungefähr 211 MB von Hugging Face einschließlich dessen Downloadservern. Die Dateien werden unter `/models` im persistenten Volume abgelegt. Ohne beschreibbares Volume für UID/GID 10001 oder ohne anfänglichen Internetzugang schlägt der Start fehl. Bei schreibgeschütztem Container-Dateisystem zusätzlich ein beschreibbares tmpfs auf `/tmp` verwenden.
- Nach dem Erststart lädt der Dienst ausschließlich lokale Dateien, solange der Modellsatz vollständig bleibt. Er prüft die SHA‑256-Prüfsummen beider Gewichtsdateien. Bei einer Abweichung die gemeldete Datei aus dem Volume entfernen und den Dienst neu starten.
- Die Audiodaten bleiben bei der Inferenz auf dem Host. Größere Uploads können temporär in `/tmp` liegen. Das Zugriffsprotokoll ist deaktiviert. Für die Weitergabe von Transkripten an andere Systeme ist die Bridge zuständig.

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

Der Image-Build führt die HTTP-Tests mit Modellattrappen und einen PyAV-Test mit 24-kHz-PCM aus. Einen zusätzlichen Durchlauf mit den lokal vorhandenen Modellen kannst du im bereits gestarteten Sprachcontainer absetzen. Hierfür müssen beide Modelle vorübergehend zweimal in den Arbeitsspeicher passen.

```bash
VOICE_TEST_MODELS=1 python -m unittest -v test_voice.ModelTest.test_real_models
```

## Quellen und Lizenzhinweise

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) und [Systran Whisper Base](https://huggingface.co/Systran/faster-whisper-base) unter MIT. Verwendet wird das mehrsprachige Base-Modell mit deutscher Erkennung und INT8 auf der CPU.
- [Piper](https://github.com/OHF-Voice/piper1-gpl) unter GPL-3.0-or-later. Die [deutsche Stimme Thorsten Medium](https://huggingface.co/rhasspy/piper-voices/blob/main/de/de_DE/thorsten/medium/MODEL_CARD) nennt CC0 für den Sprachdatensatz. Das Stimmen-Repository ist als MIT gekennzeichnet.
- Die Modelldateien stammen aus festgelegten Revisionen. [Whisper](https://huggingface.co/Systran/faster-whisper-base/commit/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66) und [Thorsten](https://huggingface.co/rhasspy/piper-voices/commit/0ca208afc2a2ee102b1e961e72e0a7e4907be3d0) werden zur Laufzeit heruntergeladen und sind im Build-Kontext nicht enthalten.

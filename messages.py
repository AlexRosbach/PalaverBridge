"""German source messages with an English rendering for API errors shown in the web console.

`{}` marks a value that is filled in at run time. tests/test_messages.py fails if a
`Problem` text has no translation here.
"""
import re

LABELS = {"Spracherkennung": "Speech recognition", "Sprachausgabe": "Speech synthesis"}

EN = {
    "Agent noch nicht eingerichtet": "Agent is not configured yet",
    "Anruf abgebrochen. Dienst und Zeitlimit prüfen.": "Call aborted. Check the service and the time limit.",
    "Anmeldung erforderlich oder Schlüssel ungültig": "Sign-in required or invalid key",
    "Antwort zu groß": "Response too large",
    "Audioausgabe zu groß.": "Audio output too large.",
    "Audioausgabe zu langsam": "Audio output too slow",
    "Audiodatei fehlt oder Sprache ungleich Deutsch": "Audio file missing or language other than German",
    "Audiodatei fehlt oder ist zu groß": "Audio file missing or too large",
    "Audioeingang zu schnell oder Verbindung gestaut": "Audio input too fast or connection congested",
    "Audiokonvertierung ausgelastet.": "Audio conversion is busy.",
    "Ausgabeformat muss mp3, wav, pcm, opus, flac oder aac sein.":
        "Output format must be mp3, wav, pcm, opus, flac or aac.",
    "Bitte zuerst laufende Sprachgespräche beenden": "End active voice calls first",
    "Das Passwort ist bereits festgelegt": "The password is already set",
    "Das Passwort ist falsch": "Wrong password",
    "Das Passwort konnte nicht gespeichert werden. Datenvolume prüfen.":
        "The password could not be saved. Check the data volume.",
    "Das Passwort muss 8 bis 256 Zeichen lang sein": "The password must have 8 to 256 characters",
    "Das gewählte Ziel erwartet zum Schluss eine Nutzernachricht": "The selected target expects a final user message",
    "Die Ersteinrichtung ist abgelaufen. Container bridge neu starten und innerhalb von 60 Minuten abschließen.":
        "The first setup has expired. Restart the bridge container and finish it within 60 minutes.",
    "Die Frage an Haru muss 1 bis 400 Zeichen lang sein": "A question for Haru must have 1 to 400 characters",
    "Die gesprochene Frage ist länger als 30 Sekunden": "The spoken question is longer than 30 seconds",
    "Dieser Schlüssel ist für dieses Ziel gesperrt": "This key may not access this target",
    "Direktgespräch ist deaktiviert": "Direct calls are disabled",
    "Einstellungen konnten nicht gespeichert werden. Datenvolume prüfen.":
        "Settings could not be saved. Check the data volume.",
    "Erwartet wird PCM16 mit 24000 Hz": "Expected PCM16 at 24000 Hz",
    "FFmpeg konnte das Audio nicht konvertieren.": "FFmpeg could not convert the audio.",
    "FFmpeg nicht verfügbar.": "FFmpeg is not available.",
    "Falsche Haru-Framegröße": "Unexpected Haru frame size",
    "Fehlendes oder unvollständiges PCM16-Audio.": "Missing or incomplete PCM16 audio.",
    "Für die Frage und Antwort ist die Gesprächsdauer zu kurz":
        "The call duration is too short for the question and answer",
    "Für die Sprachausgabe sind 1 bis 2500 Zeichen erlaubt": "Speech synthesis accepts 1 to 2500 characters",
    "Für dieses Ziel sind nur Textnachrichten möglich": "This target accepts text messages only",
    "Gesprächsdauer erreicht. Neuen Anruf starten.": "Call duration reached. Start a new call.",
    "Haru führt schon ein Gespräch": "Haru is already in a call",
    "Haru hat das Gespräch beendet. Status in speech.cpp prüfen.": "Haru ended the call. Check the speech.cpp status.",
    "Haru hat die Anfrage abgelehnt": "Haru rejected the request",
    "Haru hat die Verbindung beendet oder ungültig geantwortet":
        "Haru closed the connection or sent an invalid response",
    "Haru hat kein passendes Gespräch gestartet": "Haru did not start a compatible call",
    "Haru hat keine Textantwort geliefert": "Haru returned no text",
    "Haru ist deaktiviert": "Haru is disabled",
    "Haru ist nicht erreichbar. speech.cpp und Port 8890 prüfen.":
        "Haru is unreachable. Check speech.cpp and port 8890.",
    "Haru lehnt den Start ab. Gesprächsplatz und VRAM prüfen.":
        "Haru refused to start. Check the call slot and VRAM.",
    "Haru liefert zu viele Textdaten": "Haru returned too much text",
    "Haru startet nicht": "Haru does not start",
    "Haru-WebSocket HTTP {}": "Haru WebSocket HTTP {}",
    "Haru-WebSocket HTTP {}. Loopback und Port prüfen.": "Haru WebSocket HTTP {}. Check loopback and port.",
    "Home Assistant meldet einen Fehler oder eine unvollständige Ausführung. Gerätestatus prüfen.":
        "Home Assistant reported an error or an incomplete action. Check the device state.",
    "JSON-Objekt erwartet": "Expected a JSON object",
    "Keine freien Verbindungen": "No free connections",
    "Keine lesbare Antwort. Auftrag vor Wiederholung prüfen.":
        "No readable response. Check the request before repeating it.",
    "LLM lieferte keine Chat-Antwort": "The LLM returned no chat response",
    "LLM lieferte keinen Ereignisstrom (HTTP {})": "The LLM returned no event stream (HTTP {})",
    "LLM-Basisadresse und Modell fehlen": "LLM base URL and model are missing",
    "LLM-Verbindung fehlgeschlagen": "LLM connection failed",
    "Modellwechsel innerhalb des Anrufs ist nicht erlaubt": "The model cannot be changed during a call",
    "PCM16 mono mit 24000 Hz in Blöcken von maximal einer Sekunde senden":
        "Send mono PCM16 at 24000 Hz in blocks of at most one second",
    "Piper liefert keine gültigen Audiodaten": "Piper returned no valid audio",
    "SETTINGS_PATH für dauerhafte Einstellungen fehlt": "SETTINGS_PATH for persistent settings is missing",
    "Schlüssel ist für dieses Ziel gesperrt": "The key may not access this target",
    "Sprachaufnahme zu lang": "Recording too long",
    "Sprachdienst fehlt. Compose-Profil voice starten.":
        "Speech service missing. Start the voice Compose profile.",
    "TTS lieferte kein Mono-PCM16-WAV": "TTS returned no mono PCM16 WAV",
    "Text fehlt": "Text is missing",
    "Text muss 1 bis 8000 Zeichen lang sein": "Text must have 1 to 8000 characters",
    "Erzwungene Tools und strukturierte Ausgaben benötigen das Modell llm":
        "Forced tool calls and structured output require the llm model",
    "Der Name muss 1 bis 60 Zeichen lang sein": "The name must have 1 to 60 characters",
    "Mindestens eine gültige Berechtigung auswählen": "Select at least one valid permission",
    "Einen Token mit diesem Namen gibt es schon": "A token with this name already exists",
    "Zu viele API-Token. Bitte zuerst nicht mehr benötigte löschen.":
        "Too many API tokens. Delete those you no longer need first.",
    "Diesen Token gibt es nicht mehr": "This token no longer exists",
    "Die Datei tokens.json ist beschädigt. Datei löschen und Container neu starten.":
        "The file tokens.json is damaged. Delete it and restart the container.",
    "Die API-Token konnten nicht gespeichert werden. Datenvolume prüfen.":
        "The API tokens could not be saved. Check the data volume.",
    "Unbekannte Einstellung": "Unknown setting",
    "Unbekanntes Audioformat": "Unknown audio format",
    "Unbekanntes Chatmodell": "Unknown chat model",
    "Unbekanntes Echtzeitmodell": "Unknown realtime model",
    "Unbekanntes Ziel": "Unknown target",
    "Unerwartetes Haru-Ereignis": "Unexpected Haru event",
    "Ungültige Adresse, Schlüssel oder Zahlenangabe. Bitte Eingaben prüfen.":
        "Invalid address, key or number. Check your input.",
    "Ungültige Anfrage": "Invalid request",
    "Ungültige Audio-Konfiguration": "Invalid audio configuration",
    "Ungültige Base64-Audiodaten": "Invalid Base64 audio data",
    "Ungültige Herkunft. Proxy muss den Host erhalten.": "Invalid origin. The proxy must preserve the Host header.",
    "Ungültige Nachricht": "Invalid message",
    "Ungültige Nachrichten oder Streaming-Option": "Invalid messages or streaming option",
    "Ungültige Transkription": "Invalid transcription",
    "Ungültiger Schlüssel": "Invalid key",
    "Ungültiger Schlüssel für {}": "Invalid key for {}",
    "Ungültiger Wert für {}": "Invalid value for {}",
    "Ungültiges Chat-Ergebnis": "Invalid chat result",
    "Ungültiges JSON": "Invalid JSON",
    "Ungültiges JSON-Ereignis": "Invalid JSON event",
    "Verbindung zu Haru fehlgeschlagen": "Connection to Haru failed",
    "Verbindung zu Haru unterbrochen": "Connection to Haru interrupted",
    "Vorherige Anfrage läuft noch": "The previous request is still running",
    "Zeitlimit bei der Audiokonvertierung.": "Audio conversion timed out.",
    "Zeitlimit für die Haru-Antwort erreicht": "Haru did not answer in time",
    "Ziel geändert. Bitte {} erneut eingeben oder den Schlüssel bewusst löschen.":
        "Destination changed. Enter {} again or explicitly delete the key.",
    "Ziel noch nicht eingerichtet": "Target is not configured yet",
    "Zu viele Fehlversuche. Bitte in {} Minuten erneut versuchen.":
        "Too many failed attempts. Try again in {} minutes.",
    "Zu viele gleichzeitige Aufträge": "Too many concurrent requests",
    "Zu viele offene Anfragen": "Too many open requests",
    "application/json erforderlich": "application/json required",
    "multipart/form-data mit file erwartet": "Expected multipart/form-data with a file",
    "openwebui benötigt einen Open-WebUI-Anruf": "openwebui requires a call from Open WebUI",
    "{} antwortet mit HTTP {}": "{} responded with HTTP {}",
    "{} ist nicht konfiguriert": "{} is not configured",
    "{} nicht erreichbar oder ungültige Antwort. Status vor Wiederholung prüfen.":
        "{} unreachable or invalid response. Check the status before repeating.",
}
# Longest template first, so a generic one never shadows a more specific one.
_PATTERNS = [(re.compile("(.+?)".join(map(re.escape, source.split("{}")))), target)
             for source, target in sorted(EN.items(), key=lambda item: -len(item[0])) if "{}" in source]


def language(header):
    """Only an explicit first preference for English switches from the German default."""
    return "en" if (header or "").strip().lower()[:2] == "en" else "de"


def translate(text, lang):
    if lang != "en" or text in EN:
        return EN[text] if lang == "en" else text
    for pattern, target in _PATTERNS:
        found = pattern.fullmatch(text)
        if found:
            return target.format(*(LABELS.get(value, value) for value in found.groups()))
    return text


def error_body(problem, lang="de"):
    return {"type": "server_error" if problem.status >= 500 else "invalid_request_error",
            "message": translate(str(problem), lang), "code": problem.code}

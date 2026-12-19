# VoxBridge in Home Assistant

Für Assist und die Voice Preview Edition reicht die eingebaute Integration **Wyoming Protocol**. Du brauchst in Home Assistant weder HACS noch ein Add-on, YAML oder einen API-Schlüssel.

## 1. Assist direkt mit VoxBridge verbinden

### Auf LLM-02

Falls noch keine `.env` existiert, im Compose-Verzeichnis einmal `./init.sh --voice` ausführen. In der `.env` die folgenden Werte setzen. Ersetze beide IP-Adressen durch deine eigenen. Im Beispiel ist **192.168.1.12** LLM-02 und **192.168.1.23** der Home-Assistant-Server.

```dotenv
COMPOSE_PROFILES=voice
WYOMING_BIND_IP=192.168.1.12
WYOMING_PORT=10300
WYOMING_CLIENT_IP=192.168.1.23
WYOMING_DIALOGUE=0
```

**Sicherheit**  
Wyoming überträgt Audio und Text unverschlüsselt und ohne Anmeldung. Erlaube TCP 10300 in der Firewall ausschließlich vom Home-Assistant-Server. Keine Portfreigabe im Router. `WYOMING_CLIENT_IP` prüft zusätzlich die Quell-IP, die LLM-02 tatsächlich sieht. Das ist bei einer Voice PE normalerweise die IP von Home Assistant. Ohne diesen Eintrag können alle erreichbaren Clients zugreifen. Ein leerer Wert für `WYOMING_BIND_IP` schaltet den gesamten Dienst aus.

```sh
docker compose up -d --build
docker compose logs --tail=50 voice bridge
```

Beim ersten Start lädt der Sprachdienst Whisper und Piper herunter. Warte, bis er bereit ist. Bereits konfigurierte externe STT- und TTS-Ziele in VoxBridge haben Vorrang. Für rein lokale Verarbeitung müssen diese Felder leer sein.

### In Home Assistant

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Wyoming Protocol** öffnen. Host `192.168.1.12` und Port `10300` eintragen. Beide Sprachdienste nutzen denselben Eintrag. Der Host ist eine IP ohne Protokoll und Pfad.
2. Unter **Einstellungen → Sprachassistenten** einen Assistenten erstellen oder bearbeiten und Deutsch wählen.
3. Für **Sprache zu Text** und **Text zu Sprache** die folgenden Dienste auswählen. Für Haussteuerung bleibt der integrierte Konversationsagent zuständig.

| Feld | Auswahl für Haussteuerung | Auswahl für Haru |
|---|---|---|
| Konversationsagent | Home Assistant | VoxBridge Haru |
| Sprache zu Text | VoxBridge STT | VoxBridge STT |
| Text zu Sprache | VoxBridge TTS | VoxBridge TTS |

4. Den gewünschten Assistenten in der App oder am Sprachsatelliten auswählen. Mit „Wie spät ist es?“ die Haussteuerung testen. Für Geräteabfragen zuerst die Freigaben unter **Sprachassistenten → Freigeben** prüfen.

### Haru als eigener Konversationsagent

Dafür muss `speech.cpp` mit Haru erreichbar sein. Setze `WYOMING_DIALOGUE=1` und prüfe `HARU_WS_URL` (auf LLM-02 standardmäßig `ws://127.0.0.1:8890/v1/dialogue`). Danach `docker compose up -d` ausführen, den Wyoming-Eintrag in Home Assistant neu laden und in einem zweiten Assistenten **VoxBridge Haru** wählen. Der Agent setzt die Unterstützung des Wyoming-Dienstes `handle` voraus. Diese ist in Home Assistant Core 2026.12.2 enthalten. Testfrage „Erzähl mir eine kleine Geschichte über Hamburg.“

Haru beantwortet einzelne Fragen ohne Verlauf und ohne direkten Zugriff auf Geräte oder Werkzeuge. VoxBridge spricht den erkannten Text für Haru und gibt Harus Antworttext an Assist zurück. Die gewählte TTS-Stimme liest ihn vor. Das kann deutlich länger dauern als ein direkter Live-Anruf. Für Haru gelten maximal 400 Zeichen und 30 Sekunden gesprochener Fragetext. Ein laufender Haru-Anruf belegt den Dialogplatz. Für ein unterbrechbares Gespräch mit Harus Originalstimme nutze die Weboberfläche von VoxBridge.

**Fehlersuche**  
Bei Verbindungsfehlern die Adresse von LLM-02, die Quell-IP von Home Assistant, die Firewall und den freien TCP-Port prüfen. Bei einem Fehler nach der Spracherkennung die Protokolle von `voice` und `bridge` prüfen. Für den Rückbau einen anderen Sprachdienst auswählen, den Wyoming-Eintrag entfernen, `WYOMING_BIND_IP` leeren und `docker compose up -d` ausführen.

Die folgenden Abschnitte sind unabhängig von der Wyoming-Einrichtung. Sie betreffen die Gegenrichtung und optionale Kurzbefehle.

## 2. Optional aus VoxBridge mit Assist sprechen

1. In Home Assistant unter **Einstellungen → Sprachassistenten → Freigeben** prüfen, welche Entitäten Assist steuern darf. Für den ersten Versuch genügt eine Leuchte. Auch automatisch freigegebene Geräte und benutzerdefinierte Sätze prüfen.
2. Mit einem eigenen Benutzer ohne Administratorrechte unter **Profil → Sicherheit** ein langlebiges Zugriffstoken anlegen. Das Token hat die Rechte dieses Kontos. Die Freigaben für Assist schränken den allgemeinen API-Zugriff des Tokens nicht ein.
3. In der `.env` der Bridge die folgenden Werte ergänzen. Die Adresse muss vom Container aus erreichbar sein. Eine gültige interne HTTPS-Adresse ist die bevorzugte Wahl.

```dotenv
HA_URL=https://ha.example.invalid
HA_TOKEN=HIER_DAS_HA_ZUGRIFFSTOKEN_EINSETZEN
HA_AGENT_ID=conversation.home_assistant
HA_LANGUAGE=de
```

4. Die Dienste mit `docker compose up -d` aktualisieren. In der Bridge **Home Assistant** wählen. Zuerst eine Frage wie „Ist das Licht im Büro an?“ stellen. Der tatsächliche Lampenname und Raum müssen zu deinem System passen.

Die Bridge übergibt den erkannten oder eingetippten Satz an `POST /api/conversation/process`. Das eingebaute Assist verarbeitet ihn. Harus eigene Antworten sind keine Gerätebefehle. Bei unklarer Rückmeldung den Zustand in Home Assistant prüfen, bevor du einen Auftrag wiederholst.

## 3. Optional ein Gespräch aus dem Dashboard öffnen

In `dashboard.yaml` die interne HTTPS-Adresse der Bridge einsetzen und die YAML als **manuelle Karte** in ein Dashboard kopieren. Der Button öffnet die Bridge im Browser. Dort mit dem `UI_API_KEY` anmelden und das Mikrofon erlauben. Im Dashboard selbst steht kein Schlüssel. Ein unverschlüsselter Aufruf über eine LAN-IP kann die Mikrofonfreigabe verhindern. Im Reverse-Proxy die Weiterleitung von WebSocket-Verbindungen einschalten.

## 4. Optional eigene Sätze mit „Frag Haru“ und „Frag Hermes“

Für jedes Ziel gibt es ein separates Paket. Du kannst nur Haru, nur Hermes oder beide freischalten. Die Pakete nutzen die vorhandene Assist-Pipeline für Spracherkennung und Ausgabe und brauchen für diese Richtung weder `HA_TOKEN` noch `HA_URL`.

| Sprachbefehl | Datei | Schlüssel in der Bridge | Maximale Frage |
|---|---|---|---|
| „Frag Haru …“ | `haru_dialogue.yaml` | `HARU_TARGET_KEY` | 400 Zeichen |
| „Frag Hermes …“ | `haru_hermes.yaml` | `HERMES_TARGET_KEY` | 500 Zeichen |

**Haru** beantwortet jede Frage einzeln. Piper spricht den von Assist erkannten Text für Haru. Die Bridge sammelt die von Haru erzeugten Textteile seiner Antwort und gibt sie an Assist zurück. Home Assistant liest sie mit seiner eingestellten Stimme vor. Haru erhält weder Verlaufsdaten noch Werkzeugzugriff. Verlass dich bei Sachfragen nicht allein auf seine Antworten. Für Live-Gespräche mit Unterbrechungen verwende die Karte aus Abschnitt 3.

**Hermes** erhält den erkannten Fragetext und hat die Rechte des angebundenen Agentenprofils. Jede Person in Hörweite des Satelliten kann die Phrase sagen. Wähle möglichst ein Profil mit rein lesenden Werkzeugen.

### Bridge vorbereiten

- Für Haru müssen `speech.cpp` mit Haru und der lokale Piper-Dienst laufen. Setze in der `.env` der Bridge `COMPOSE_PROFILES=voice`. Starte im Compose-Verzeichnis `docker compose --profile voice up -d --build`. Warte, bis der Sprachdienst bereit ist. Haru kann nur eine Unterhaltung zugleich führen. Beende für den Test offene Haru-Anrufe.
- Für Hermes richte die [Hermes-Verbindung](../hermes/README.md) ein.
- Verwende pro aktiviertem Ziel den zugehörigen Schlüssel aus der `.env`. Falls er bei einer bestehenden Installation fehlt, erstelle mit `openssl rand -hex 32` je einen eigenen Wert, setze die jeweilige Variable und aktualisiere den Container mit `docker compose up -d`.

### Home Assistant vorbereiten

1. Für den Satelliten ein deutsches Assist-Profil mit dem Konversationsagenten **Home Assistant** auswählen. Für freie Fragen eignet sich Whisper, für lokale Sprachausgabe Piper. Beide lassen sich über **Wyoming Protocol** einbinden. Der offizielle OpenAI-Connector von Home Assistant akzeptiert keine beliebigen OpenAI-kompatiblen Server.
2. In jeder gewünschten Paketdatei `assist_satellite.bitte_ersetzen` durch die Entitäts-ID des gewünschten Satelliten ersetzen. Die ID findest du unter **Einstellungen → Geräte & Dienste → Entitäten**. Die Automation reagiert nur auf diesen Satelliten. REST-Anfragen ohne Satellitenkennung lösen keine Weiterleitung aus.
3. In der Home-Assistant-Datei `secrets.yaml` die gemeinsame URL des internen HTTPS-Reverse-Proxys sowie nur die gewünschten Schlüssel ergänzen. Das Wort `Bearer` mit Leerzeichen stehen lassen. Niemals den allgemeinen Bridge-Schlüssel oder das HA-Token an dieser Stelle verwenden.

```yaml
haru_ask_url: "https://stimme.example.invalid/api/ask"
haru_dialogue_auth: "Bearer HIER_DEN_HARU_TARGET_KEY_EINSETZEN"
haru_hermes_auth: "Bearer HIER_DEN_HERMES_TARGET_KEY_EINSETZEN"
```

4. Nur die gewünschten Paketdateien neben `configuration.yaml` legen. Die zugehörigen Zeilen in die bestehende Konfiguration einfügen. Für Haru allein die Zeile `haru_hermes: …` weglassen. Bereits vorhandene Schlüssel zusammenführen. Falls `packages: !include_dir_named packages` bereits eingerichtet ist, die gewünschten Dateien stattdessen in das vorhandene Paketverzeichnis kopieren und den folgenden Block überspringen.

```yaml
homeassistant:
  packages:
    haru_dialogue: !include haru_dialogue.yaml
    haru_hermes: !include haru_hermes.yaml
```

5. Die Konfiguration in Home Assistant prüfen und anschließend neu starten. Zum Test der Verbindung in **Werkzeuge → Aktionen** den gewünschten Aufruf ausführen.

**Haru**

```yaml
action: rest_command.haru_frage_haru
data:
  frage: "Erzähl mir eine kurze Geschichte über einen Hafen."
```

**Hermes**

```yaml
action: rest_command.haru_frage_hermes
data:
  frage: "Was ist der Unterschied zwischen WLAN und LAN?"
```

Danach am Satelliten z. B. „Frag Haru, erzähl mir eine kurze Geschichte über einen Hafen“ oder „Frag Hermes, was ist der Unterschied zwischen WLAN und LAN?“ sagen. Nur die Frage nach dem Auslöser wird übertragen. Die Vorleseantwort ist auf 800 Zeichen begrenzt.

Bei Haru wartet die Bridge bis zu 55 Sekunden auf eine Antwort. Der REST-Aufruf in Home Assistant hat 65 Sekunden Zeit. Konfiguriere einen dazwischenliegenden Proxy bei Bedarf mit mindestens 65 Sekunden Lesezeit. Bei Hermes endet die Wartezeit von Home Assistant nach 45 Sekunden. Hermes kann den Auftrag dennoch weiterbearbeiten.

**Rückbau** Die manuelle Karte und die nicht mehr verwendeten Pakete samt Einbindung und zugehörigen Geheimnissen entfernen und die Konfiguration prüfen. Nach dem Neustart das für die Bridge ausgestellte Token im Benutzerprofil widerrufen, wenn die Gerätesteuerung entfällt. Unbenutzte Schlüssel in der Bridge deaktivieren.

## Quellen

- [Wyoming-Protokoll](https://github.com/OHF-Voice/wyoming), [Diensterkennung in Home Assistant](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/components/wyoming/data.py) und [Konversationsagent](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/components/wyoming/conversation.py)
- [Conversation API](https://contributors.home-assistant.io/core/internals/conversation-api/) und [REST-Authentifizierung](https://contributors.home-assistant.io/core/internals/rest-api/)
- [Entitäten für Assist freigeben](https://www.home-assistant.io/voice_control/voice_remote_expose_devices/)
- [Dashboard-Aktionen](https://www.home-assistant.io/dashboards/actions/)
- [RESTful Command](https://www.home-assistant.io/integrations/rest_command/), [Paketkonfiguration](https://www.home-assistant.io/docs/configuration/packages/) und [Secrets](https://www.home-assistant.io/docs/configuration/secrets/)
- [Eigene Sätze für Assist](https://www.home-assistant.io/voice_control/custom_sentences/) und [Satelliten-ID und Platzhalter](https://www.home-assistant.io/docs/automation/trigger-data/#sentence-triggers)
- [Lokale Sprachpipeline](https://www.home-assistant.io/voice_control/voice_remote_local_assistant/), [Wyoming Protocol](https://www.home-assistant.io/integrations/wyoming/) und [OpenAI-Integration](https://www.home-assistant.io/integrations/openai_conversation/)

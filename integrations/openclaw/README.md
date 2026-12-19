# VoxBridge für OpenClaw Talk

Auf dem Handy oder Rechner genügt die vorhandene OpenClaw Control UI. Das Gateway verbindet sich mit VoxBridge. Beide Varianten verwenden mitgelieferte OpenClaw-Treiber. Du brauchst weder eine zusätzliche Client-App noch einen vLLM-Server.

| Wer soll antworten? | Einrichtung | OpenAI-Treiber mit eigener URL | vLLM-Omni-Treiber |
| --- | --- | --- | --- |
| Haru selbst | A | `talk-openai.patch.json` | `talk.patch.json` |
| Dein Agent mit seinen Werkzeugen | B und C | `talk-openai-agent.patch.json` | `talk-agent.patch.json` |

Wähle **eine** Talk-Datei. Ein Wechsel überschreibt das aktive Talk-Profil. Sichere die vorhandene Konfiguration. Prüfe folgende Punkte auf dem Gateway.

- Der ausgewählte Treiber `openai` oder `vllm` muss freigegeben sein. Die OpenAI-Patches erfordern eine Version, die `talk.realtime.providers.openai.baseUrl` für eigene WebSocket-Server unterstützt. Bei älteren oder unbekannten Versionen nutze die vLLM-Omni-Variante. Ältere OpenAI-Treiber könnten die eigene URL ignorieren und den lokalen Schlüssel an OpenAI senden.
- Das Gateway muss VoxBridge erreichen. Ersetze in der gewählten Datei `LLM-02` durch den passenden Host. Standardmäßig lauscht VoxBridge nur auf `127.0.0.1`. Bei einem gemeinsamen Linux-Host im Hostnetz nimm diese Adresse. Für getrennte Hosts nutze einen Tunnel oder einen TLS-Proxy mit `wss://` und WebSocket-Weiterleitung. Verwende `ws://` nur über Loopback, Tunnel oder im abgeschotteten Netz.
- Lass `transport` auf `gateway-relay`. Der OpenAI-Treiber setzt `?model=…` selbst an die vollständige URL `/v1/realtime`. Eigene Endpunkte funktionieren hier weder mit WebRTC noch mit GPT-Live oder parallelen Azure-Einstellungen. Ein vorhandener Wert in `talk.realtime.model` übersteuert die Modellwahl im Patch. Entferne den Vorrang bei Bedarf.
- Stelle den jeweiligen Schlüssel in der Dienstumgebung oder einer nur für das Dienstkonto lesbaren `~/.openclaw/.env` bereit. CLI und Gateway müssen die Variable sehen. Die OpenAI-Patches verwenden einen lokalen VoxBridge-Schlüssel. Ein OpenAI-Konto ist für diese Verbindung entbehrlich.

## A · OpenClaw Talk → Haru

Hier antwortet Haru selbst. Dein OpenClaw-Agent bleibt inaktiv und kann keine Aufträge ausführen. VoxBridge verbindet sich mit speech.cpp auf LLM-02. Stimme und Sprache kommen von Haru.

Setze auf dem OpenClaw-Host `HARU_BRIDGE_API_KEY` auf den Wert von `BRIDGE_API_KEY` aus VoxBridge. Kopiere die gewählte Talk-Datei zum Gateway. Führe die folgenden Befehle im Verzeichnis der Datei unter dem OpenClaw-Dienstkonto aus. Für den OpenAI-Treiber ändere die erste Zeile auf `PATCH=talk-openai.patch.json`.

```bash
PATCH=talk.patch.json
openclaw config patch --file "$PATCH" --dry-run &&
openclaw config patch --file "$PATCH" &&
openclaw config validate
```

Falls die CLI einen Neustart verlangt, führe `openclaw gateway restart` aus. Öffne in der Control UI über HTTPS oder localhost **Talk**, gib das Mikrofon frei und teste mit Kopfhörern. Beende vorher alle weiteren Haru-Gespräche. Die Verbindung beansprucht den Gesprächsplatz von speech.cpp.

## B · VoxBridge → OpenClaw-Agent per Text

**Sicherheitsgrenze**  Ein gemeinsames Gateway-Token gewährt volle Operatorrechte für die Instanz. Ein benannter Agent und ein zusätzlicher Scope-Header schränken dieses Token nicht ein. Nutze dafür bevorzugt eine getrennte Instanz mit minimalen Werkzeugrechten oder einen authentifizierenden Proxy, der die Rechte serverseitig begrenzt. Trage das Gateway-Token nur auf der Serverseite ein. Für A brauchst du es nicht.

Für Aufrufe von VoxBridge mit dem Ziel OpenClaw gibt es separat `OPENCLAW_TARGET_KEY` bzw. für die Bedienoberfläche `UI_API_KEY`. Erzeuge dafür unabhängige Zufallswerte und gib diese nur berechtigten Nutzern. Das Gateway-Token bleibt ausschließlich in `OPENCLAW_API_KEY` bei VoxBridge.

Der optionale Patch aktiviert Chat Completions und die zugehörigen Modell- und Embedding-Routen. Er lässt vorhandene Authentifizierung und Netzwerkbindung unverändert. Prüfe zuerst, dass nur autorisierte Clients das Gateway erreichen und die Authentifizierung aktiv ist.

```bash
openclaw config patch --file ./gateway.patch.json --dry-run &&
openclaw config patch --file ./gateway.patch.json &&
openclaw config validate
openclaw gateway status
```

OpenClaw lauscht standardmäßig auf dem eigenen Loopback-Port 18789. Wenn das Gateway auf einem anderen Rechner läuft, kannst du auf dem Linux-Host von VoxBridge einen Tunnel öffnen. Ersetze `benutzer@openclaw-host` durch das SSH-Ziel und lass das Terminal offen.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18789:127.0.0.1:18789 benutzer@openclaw-host
```

Ergänze für VoxBridge im Linux-Hostnetz die folgenden Werte in der privaten `.env` und erstelle den Container erneut. Ersetze den Platzhalter durch das separate Gateway-Token. In einem isolierten Docker-Netz bezeichnet `127.0.0.1` den Container selbst. Verwende dort eine intern erreichbare Adresse des Gateways oder Proxys.

```dotenv
OPENCLAW_BASE_URL=http://127.0.0.1:18789/v1
OPENCLAW_API_KEY=HIER_GATEWAY_TOKEN_EINTRAGEN
OPENCLAW_MODEL=openclaw:main
OPENCLAW_TARGET_KEY=HIER_EIGENEN_ZUFALLSWERT_EINTRAGEN
```

`openclaw:main` wählt den Agenten mit der ID `main`. Ersetze `main` bei Bedarf durch eine vorhandene Agenten-ID. Das Modell des Agenten und dessen Kontext bleiben in OpenClaw konfiguriert. Teste zunächst eine reine Textfrage ohne Geräteaktion. Zur Rücknahme bei vorher deaktiviertem Endpunkt dient `openclaw config set gateway.http.endpoints.chatCompletions.enabled false --strict-json`.

## C · Optional mit dem eigenen Agenten sprechen

Mit dem lokalen Sprachdienst schreibt Whisper deine Frage auf, dein OpenClaw-Agent antwortet und Piper liest seine Antwort vor. Haru bleibt dabei ungenutzt. Der Name `haru` in der vLLM-Omni-Datei bezeichnet das Verbindungsprofil. Dein Agent kann seine freigegebenen Werkzeuge nutzen. Aktiviere dieses Profil nur, wenn alle Talk-Nutzer diese Rechte bekommen sollen.

1. Richte **B** ein. Für den lokalen Sprachdienst setze in der VoxBridge-Datei `.env` den Wert `COMPOSE_PROFILES=voice`. Starte im Verzeichnis der `compose.yaml` die Dienste mit `docker compose up -d --build`.
2. Setze beim OpenClaw-Dienst und für die CLI `OPENCLAW_TARGET_KEY` auf denselben Wert wie in VoxBridge. Verwende dafür ausschließlich diesen Schlüssel. Das Gateway-Token bleibt bei VoxBridge.
3. Kopiere die gewählte Agenten-Datei zum Gateway. Beim vLLM-Omni-Treiber muss `?model=openclaw` in der URL bleiben. Für den OpenAI-Treiber ändere die erste Zeile im folgenden Befehlsblock auf `PATCH=talk-openai-agent.patch.json`.

```bash
PATCH=talk-agent.patch.json
openclaw config patch --file "$PATCH" --dry-run &&
openclaw config patch --file "$PATCH" &&
openclaw config validate
```

Starte bei Bedarf das Gateway neu. Öffne **Talk** und sage „Merk dir die Zahl 42“. Frage im selben Anruf „Welche Zahl habe ich genannt?“. VoxBridge verwendet pro Anruf eine eigene Sitzungskennung. Für Gespräche mit Haru wende wieder **A** an.

## Audioformate

Die vier Talk-Profile senden und empfangen **PCM16, mono, 24 kHz** über WebSocket. MP3 und Opus spielen bei diesen Gesprächen keine Rolle. Wenn du zusätzlich OpenClaws separate OpenAI-Sprachausgabe über `POST /v1/audio/speech` mit VoxBridge verbindest, verwende als Basis-URL `http://LLM-02:8891/v1` im geschützten Netz und als Schlüssel `AUDIO_API_KEY`. Der OpenAI-Treiber fordert standardmäßig `response_format=mp3` an, bei Sprachnachrichten `response_format=opus`. Mit der Einstellung `responseFormat` lässt sich auch `wav` wählen.

## Quellen

- [OpenAI-Treiber für eigene Endpunkte über Gateway-Relay](https://github.com/openclaw/openclaw/blob/7af7ef63930179a46546307b2f7608c8b3746180/extensions/openai/realtime-voice-provider-factory.ts) und [WebSocket-URL und Authentifizierung](https://github.com/openclaw/openclaw/blob/7af7ef63930179a46546307b2f7608c8b3746180/extensions/openai/realtime-voice-bridge.ts)
- [OpenClaw-Sprachausgabe und Audioformate](https://github.com/openclaw/openclaw/blob/7af7ef63930179a46546307b2f7608c8b3746180/extensions/openai/speech-provider.ts)
- [OpenClaw Talk mit vLLM-Omni](https://docs.openclaw.ai/providers/vllm#realtime-talk-with-vllm-omni)
- [WebSocket-Client im Quellcode](https://github.com/openclaw/openclaw/blob/7af7ef63930179a46546307b2f7608c8b3746180/extensions/vllm/realtime-voice-bridge.ts)
- [Konfigurations-Patches](https://docs.openclaw.ai/cli/config#config-patch) und [Umgebungsvariablen](https://docs.openclaw.ai/gateway/configuration/environment-variables)
- [Gateway, Ports und Tunnel](https://docs.openclaw.ai/gateway) und [Chat Completions, Authentifizierung und Agentenauswahl](https://docs.openclaw.ai/gateway/openai-http-api)

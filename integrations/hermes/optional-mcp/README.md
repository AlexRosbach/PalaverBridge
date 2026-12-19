# VoxBridge · Optionales MCP-Entwicklungsbeispiel

Dieses Beispiel bleibt deaktiviert. Hermes braucht es weder für Sprachgespräche noch für die Chat-API.

Die stdio-Demo setzt eine bestehende isolierte Python-Umgebung mit MCP-SDK voraus. Der Prozess muss die lokale VoxBridge unter `127.0.0.1:8891` erreichen. Nur der Werkzeugprozess darf seine Datei `haru.key` mit dem `HARU_TARGET_KEY` lesen. Wenn das Agentenprofil dieselben Dateirechte hat, bietet ein eigener Prozess allein keine solche Trennung.

`ask_haru(question)` schickt eine Frage mit bis zu 400 Zeichen an `POST /api/ask` mit festem Ziel `haru`. Der Server braucht das Profil `voice` und einen freien Haru-Dialog. Piper liest die Frage vor, Haru liefert eine ungeprüfte Textantwort ohne Verlauf. Das Werkzeug wartet maximal 65 Sekunden. Keine vertraulichen Daten senden oder Aktionen aus der Antwort ableiten.

`check_mcp.py` prüft das stdio-Protokoll mit einem temporären lokalen HTTP-Testserver und einem Testschlüssel. [Hermes MCP-Konfiguration](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/reference/mcp-config-reference.md) · [Getestetes SDK](https://pypi.org/project/mcp/1.29.0/)

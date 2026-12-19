"""API tokens for programs such as Hermes, OpenClaw or Home Assistant, managed in the web console."""
import hashlib
import json
import logging
import secrets
import time
from pathlib import Path

from services import DELEGATE, DIRECT, TARGETS, Problem
from storage import write_json

log = logging.getLogger("bridge")
PREFIX = "pb_"
MAX_TOKENS = 50
# A token never opens the console or its settings.
ACCESS = {"haru": {DIRECT, "haru"}, "audio": {"audio"}, DELEGATE: {DELEGATE}, **{name: {name} for name in TARGETS}}


def fingerprint(token):
    # The token is 256 random bits, so a fast hash is enough.
    return hashlib.sha256(token.encode("utf-8", "surrogateescape")).hexdigest()


class Tokens:
    def __init__(self, settings_path):
        self.path = Path(settings_path).with_name("tokens.json") if settings_path else None
        self.items = {}
        self.damaged = False
        if self.path and self.path.exists():
            try:
                for item in json.loads(self.path.read_text(encoding="utf-8")):
                    self.items[item["hash"]] = {
                        "id": str(item["id"]), "name": str(item["name"]), "hint": str(item["hint"]),
                        "access": [name for name in ACCESS if name in item["access"]],
                        "created": int(item["created"]), "last_used": int(item["last_used"])}
            except (OSError, ValueError, KeyError, TypeError):
                # Refuse every token and keep the file, instead of overwriting it with an empty list.
                log.error("%s ist unlesbar. Alle API-Token sind gesperrt.", self.path)
                self.items, self.damaged = {}, True

    def list(self):
        return sorted((dict(item) for item in self.items.values()), key=lambda item: (item["created"], item["name"]))

    def find(self, token):
        item = self.items.get(fingerprint(token))
        now = int(time.time())
        if item and now - item["last_used"] >= 3600:
            item["last_used"] = now
            try:
                self._write(self.items)
            except (OSError, ValueError):
                log.warning("Letzte Nutzung eines API-Tokens nicht gespeichert")
        return item

    def scopes(self, token):
        item = self.find(token)
        return frozenset().union(*(ACCESS[name] for name in item["access"])) if item else frozenset()

    def create(self, name, access):
        name = " ".join(name.split()) if isinstance(name, str) else ""
        if not 0 < len(name) <= 60 or not name.isprintable():
            raise Problem("Der Name muss 1 bis 60 Zeichen lang sein")
        if not isinstance(access, list) or not access or not all(isinstance(x, str) and x in ACCESS for x in access):
            raise Problem("Mindestens eine gültige Berechtigung auswählen")
        if any(item["name"].casefold() == name.casefold() for item in self.items.values()):
            raise Problem("Einen Token mit diesem Namen gibt es schon", 409, "token_exists")
        if len(self.items) >= MAX_TOKENS:
            raise Problem("Zu viele API-Token. Bitte zuerst nicht mehr benötigte löschen.", 409, "too_many_tokens")
        token = PREFIX + secrets.token_urlsafe(32)
        item = {"id": secrets.token_hex(8), "name": name, "hint": token[:7] + "…" + token[-4:],
                "access": [x for x in ACCESS if x in access], "created": int(time.time()), "last_used": 0}
        self._save({**self.items, fingerprint(token): item})
        return token, dict(item)

    def delete(self, identifier):
        rest = {key: item for key, item in self.items.items() if item["id"] != identifier}
        if len(rest) == len(self.items):
            raise Problem("Diesen Token gibt es nicht mehr", 404, "token_not_found")
        self._save(rest)

    def _write(self, items):
        write_json(self.path, [{**item, "hash": key} for key, item in items.items()])

    def _save(self, items):
        if not self.path:
            raise Problem("SETTINGS_PATH für dauerhafte Einstellungen fehlt", 503)
        if self.damaged:
            raise Problem("Die Datei tokens.json ist beschädigt. Datei löschen und Container neu starten.", 503)
        try:
            self._write(items)
        except (OSError, ValueError) as exc:
            raise Problem("Die API-Token konnten nicht gespeichert werden. Datenvolume prüfen.", 503) from exc
        self.items = items

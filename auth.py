"""Password and browser sessions for the web console. API clients keep using their bearer keys."""
import asyncio
import hashlib
import hmac
import json
import logging
import os
import secrets
import tempfile
import time
from pathlib import Path

from services import Problem

log = logging.getLogger("bridge")
COOKIE = "palaverbridge_session"
SESSION_SECONDS = 7 * 24 * 3600
# Nobody has claimed a new installation yet, so the first visitor may. Do not leave that open forever.
SETUP_SECONDS = 3600
MAX_FAILURES, FAILURE_WINDOW = 10, 15 * 60
SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1}


def digest(password, salt, n, r, p):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=64 * 1024 ** 2, dklen=32)


def password_file(settings_path):
    return Path(settings_path).with_name("auth.json") if settings_path else None


class Auth:
    """One password for the console. Sessions live in memory and end with the process."""

    def __init__(self, settings_path):
        self.path = password_file(settings_path)
        self.started = time.monotonic()
        self.sessions = {}
        self.failures = {}
        self.lock = asyncio.Lock()
        self.waiting = 0
        self.record = None
        if self.path and self.path.exists():
            try:
                record = json.loads(self.path.read_text(encoding="utf-8"))
                self.record = {"salt": bytes.fromhex(record["salt"]), "hash": bytes.fromhex(record["hash"]),
                               **{key: int(record[key]) for key in SCRYPT}}
            except (OSError, ValueError, KeyError, TypeError):
                # Stay locked. Offering the setup again would hand the console to the next visitor.
                log.error("%s ist unlesbar. Anmeldung gesperrt, siehe reset_password.py.", self.path)
                self.record = {}

    @property
    def configured(self):
        return self.record is not None

    @property
    def setup_open(self):
        return not self.configured and time.monotonic() - self.started < SETUP_SECONDS

    async def setup(self, password):
        async with self.lock:
            if self.configured:
                raise Problem("Das Passwort ist bereits festgelegt", 409, "already_configured")
            if not self.setup_open:
                raise Problem("Die Ersteinrichtung ist abgelaufen. Container bridge neu starten und "
                              "innerhalb von 60 Minuten abschließen.", 403, "setup_expired")
            await self._store(password)

    async def login(self, password, address):
        """Check the password. Only wrong ones count towards the limit."""
        now = time.monotonic()
        recent = [moment for moment in self.failures.get(address, ()) if now - moment < FAILURE_WINDOW]
        if len(recent) >= MAX_FAILURES:
            minutes = int((FAILURE_WINDOW - (now - recent[0])) // 60) + 1
            raise Problem(f"Zu viele Fehlversuche. Bitte in {minutes} Minuten erneut versuchen.", 429, "too_many_failures")
        if self.waiting >= 8:
            raise Problem("Zu viele gleichzeitige Aufträge", 429, "busy")
        self.waiting += 1
        try:
            async with self.lock:
                correct = await self._matches(password)
        finally:
            self.waiting -= 1
        if correct:
            self.failures.pop(address, None)
            return
        if len(self.failures) >= 1000:
            self.failures.clear()
        self.failures[address] = [*recent, now]
        log.warning("Fehlgeschlagene Anmeldung von %s", address)
        raise Problem("Das Passwort ist falsch", 401, "wrong_password")

    async def change(self, current, new, address):
        try:
            await self.login(current, address)
        except Problem as problem:
            if problem.code != "wrong_password":
                raise
            # 401 would tell the console that its session has ended.
            raise Problem("Das Passwort ist falsch", 400, "wrong_password") from None
        async with self.lock:
            await self._store(new)

    async def _matches(self, password):
        if not self.record or not isinstance(password, str) or len(password) > 256:
            return False
        values = {key: self.record[key] for key in SCRYPT}
        actual = await asyncio.to_thread(digest, password, self.record["salt"], **values)
        return hmac.compare_digest(actual, self.record["hash"])

    async def _store(self, password):
        if not isinstance(password, str) or not 8 <= len(password) <= 256:
            raise Problem("Das Passwort muss 8 bis 256 Zeichen lang sein", 400, "weak_password")
        if not self.path:
            raise Problem("SETTINGS_PATH für dauerhafte Einstellungen fehlt", 503)
        salt = secrets.token_bytes(16)
        record = {**SCRYPT, "salt": salt, "hash": await asyncio.to_thread(digest, password, salt, **SCRYPT)}
        temp = None
        try:
            # NamedTemporaryFile creates the file with mode 0600.
            with tempfile.NamedTemporaryFile("w", dir=self.path.parent, encoding="utf-8", delete=False) as f:
                temp = f.name
                json.dump({**record, "salt": salt.hex(), "hash": record["hash"].hex()}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, self.path)
            temp = None
        except OSError as exc:
            raise Problem("Das Passwort konnte nicht gespeichert werden. Datenvolume prüfen.", 503) from exc
        finally:
            if temp:
                Path(temp).unlink(missing_ok=True)
        self.record = record
        self.sessions.clear()

    def create_session(self):
        now = time.monotonic()
        self.sessions = {key: end for key, end in self.sessions.items() if end > now}
        if len(self.sessions) >= 100:
            self.sessions.pop(min(self.sessions, key=self.sessions.get))
        token = secrets.token_urlsafe(32)
        self.sessions[self._key(token)] = now + SESSION_SECONDS
        return token

    def valid(self, token):
        return bool(token) and self.sessions.get(self._key(token), 0) > time.monotonic()

    def end_session(self, token):
        if token:
            self.sessions.pop(self._key(token), None)

    @staticmethod
    def _key(token):
        return hashlib.sha256(token.encode("utf-8", "surrogateescape")).digest()

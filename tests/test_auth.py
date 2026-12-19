"""Console password, sessions and their limits over real HTTP."""
import asyncio
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import test_bridge as t
from aiohttp import WSServerHandshakeError
from aiohttp.test_utils import TestClient, TestServer

from app import AUTH, make_app
from auth import MAX_FAILURES, SETUP_SECONDS, Auth
from services import Config, Problem

PASSWORD = "ein gutes Passwort"
NEW = "noch ein Passwort"


class AuthTest(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = t.TestBridge.asyncSetUp
    asyncTearDown = t.TestBridge.asyncTearDown
    haru = t.TestBridge.haru
    models = t.TestBridge.models
    health = t.TestBridge.health
    stt = t.TestBridge.stt
    tts = t.TestBridge.tts
    agent = t.TestBridge.agent

    @property
    def file(self):
        return Path(self.env["SETTINGS_PATH"]).with_name("auth.json")

    async def post(self, path, status=200, client=None, headers=None, **data):
        r = await (client or self.client).post(path, json=data, headers=headers)
        self.assertEqual(r.status, status, await r.text())
        return r

    async def status(self, path="/api/status"):
        return (await self.client.get(path)).status

    async def session(self):
        return await (await self.client.get("/api/session")).json()

    async def other_client(self):
        client = TestClient(TestServer(make_app(Config(self.env))))
        await client.start_server()
        self.addAsyncCleanup(client.close)
        return client

    async def test_first_setup_signs_in_for_both_pages(self):
        self.assertEqual(await self.session(), {"configured": False, "setup_open": True, "authenticated": False})
        for path in ("/api/status", "/admin/settings"):
            self.assertEqual(await self.status(path), 401)
        for weak in ("", "1234567", "x" * 257, None, 12345678):
            await self.post("/api/setup", 400, password=weak)
        self.assertFalse(self.file.exists())
        r = await self.post("/api/setup", password=PASSWORD)
        cookie = r.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn("Secure", cookie)
        for path in ("/api/status", "/admin/settings"):
            self.assertEqual(await self.status(path), 200)
        self.assertEqual(await self.session(), {"configured": True, "setup_open": False, "authenticated": True})
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(PASSWORD, self.file.read_text())
        # A second visitor cannot replace the password.
        await self.post("/api/setup", 409, password=NEW)

    async def test_password_survives_restart_but_sessions_do_not(self):
        await self.post("/api/setup", password=PASSWORD)
        client = await self.other_client()
        client.session.cookie_jar.update_cookies(
            {c.key: c.value for c in self.client.session.cookie_jar}, client.make_url("/"))
        self.assertEqual((await client.get("/api/status")).status, 401)
        await self.post("/api/login", 401, client, password=NEW)
        await self.post("/api/login", client=client, password=PASSWORD)
        self.assertEqual((await client.get("/api/status")).status, 200)

    async def test_secure_cookie_behind_https(self):
        r = await self.post("/api/setup", headers={"X-Forwarded-Proto": "https"}, password=PASSWORD)
        self.assertIn("Secure", r.headers["Set-Cookie"])

    async def test_logout_and_password_change_end_sessions(self):
        await self.post("/api/setup", password=PASSWORD)
        await self.post("/api/password", 400, current="falsch falsch", password=NEW)
        await self.post("/api/password", 400, current=PASSWORD, password="kurz")
        old = {c.key: c.value for c in self.client.session.cookie_jar}
        await self.post("/api/password", current=PASSWORD, password=NEW)
        self.assertEqual(await self.status(), 200)
        current = {c.key: c.value for c in self.client.session.cookie_jar}
        self.assertNotEqual(old, current)
        self.client.session.cookie_jar.update_cookies(old, self.client.make_url("/"))
        self.assertEqual(await self.status(), 401)
        await self.post("/api/login", 401, password=PASSWORD)
        await self.post("/api/login", password=NEW)
        saved = {c.key: c.value for c in self.client.session.cookie_jar}
        await self.post("/api/logout")
        self.client.session.cookie_jar.update_cookies(saved, self.client.make_url("/"))
        self.assertEqual(await self.status(), 401)
        await self.post("/api/password", 401, current=NEW, password=PASSWORD)

    async def test_repeated_failures_are_blocked(self):
        await self.post("/api/setup", password=PASSWORD)
        await self.post("/api/logout")
        for _ in range(MAX_FAILURES):
            await self.post("/api/login", 401, password="geraten geraten")
        # The right password must not reveal itself while the address is blocked.
        await self.post("/api/login", 429, password=PASSWORD)
        self.client.app[AUTH].failures.clear()
        await self.post("/api/login", password=PASSWORD)

    async def test_setup_expires(self):
        self.client.app[AUTH].started -= SETUP_SECONDS
        self.assertFalse((await self.session())["setup_open"])
        await self.post("/api/setup", 403, password=PASSWORD)
        self.assertFalse(self.file.exists())

    async def test_damaged_file_stays_locked(self):
        for content in ("", "{}", '{"salt": "zz"}', "[]"):
            self.file.write_text(content)
            auth = Auth(self.env["SETTINGS_PATH"])
            self.assertTrue(auth.configured)
            for action in (auth.setup(PASSWORD), auth.login(PASSWORD, "x")):
                with self.assertRaises(Problem):
                    await action

    async def test_reset_command(self):
        await self.post("/api/setup", password=PASSWORD)
        script = Path(__file__).resolve().parents[1] / "reset_password.py"
        for _ in range(2):
            await asyncio.to_thread(subprocess.run, [sys.executable, str(script)], check=True, capture_output=True,
                                    env={**os.environ, "SETTINGS_PATH": self.env["SETTINGS_PATH"]})
        self.assertFalse(self.file.exists())
        self.assertTrue(Auth(self.env["SETTINGS_PATH"]).setup_open)

    async def test_cookie_needs_the_own_origin(self):
        await self.post("/api/setup", password=PASSWORD)
        foreign = {"Origin": "http://127.0.0.1:1"}
        r = await self.client.put("/admin/settings", headers=foreign, json={"values": {"VAD_RMS": "500"}})
        self.assertEqual(r.status, 403)
        with self.assertRaises(WSServerHandshakeError) as err:
            await self.client.ws_connect("/v1/realtime?model=hermes", origin=foreign["Origin"])
        self.assertEqual(err.exception.status, 403)
        self.assertFalse(Path(self.env["SETTINGS_PATH"]).exists())

    async def test_api_keys_stay_separate(self):
        await self.post("/api/setup", password=PASSWORD)
        # An explicit key always decides alone, also next to a valid cookie.
        r = await self.client.get("/admin/settings", headers=t.auth(t.UI))
        self.assertEqual(r.status, 403)
        r = await self.client.get("/api/status", headers={"Authorization": "Bearer " + PASSWORD})
        self.assertEqual(r.status, 401)
        self.assertNotIn(PASSWORD, json.dumps(await (await self.client.get("/admin/settings")).json()))


if __name__ == "__main__":
    unittest.main()

"""A complete call in Chromium with a synthetic microphone. Skipped without Playwright."""
import importlib.util
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path

import test_bridge as t

PLAYWRIGHT = importlib.util.find_spec("playwright")


def microphone(path):
    """Two seconds that loop: 0.8 s tone, then silence so that the turn ends."""
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 48000, 0, "NONE", "NONE"))
        wav.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(math.tau * 300 * i / 48000)) * (i < 38400))
                                 for i in range(96000)))


@unittest.skipUnless(PLAYWRIGHT, "Playwright ist nicht installiert")
class BrowserCallTest(unittest.IsolatedAsyncioTestCase):
    asyncTearDown = t.TestBridge.asyncTearDown
    haru = t.TestBridge.haru
    models = t.TestBridge.models
    health = t.TestBridge.health
    stt = t.TestBridge.stt
    tts = t.TestBridge.tts
    agent = t.TestBridge.agent

    async def asyncSetUp(self):
        from playwright.async_api import async_playwright
        await t.TestBridge.asyncSetUp(self)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        sound = Path(folder.name) / "microphone.wav"
        microphone(sound)
        manager = async_playwright()
        pw = await manager.__aenter__()
        self.addAsyncCleanup(manager.__aexit__, None, None, None)
        browser = await pw.chromium.launch(args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
            f"--use-file-for-fake-audio-capture={sound}", "--autoplay-policy=no-user-gesture-required"])
        self.addAsyncCleanup(browser.close)
        context = await browser.new_context(locale="de-DE", permissions=["microphone"])
        self.page = await context.new_page()
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        # A CSP violation is reported on the console.
        self.page.on("console", lambda msg: self.errors.append(msg.text) if msg.type == "error" else None)
        await self.page.goto(str(self.client.make_url("/")))
        # A new installation asks for a password first.
        await self.page.fill("#password", "test-password")
        await self.page.fill("#repeat", "test-password")
        await self.page.click("#enter")

    async def test_calls(self):
        from playwright.async_api import expect
        page, log = self.page, self.page.locator("#messages")
        with self.subTest("Haru"):
            await page.click("#start")
            await expect(log).to_contain_text("Guten Morgen!", timeout=15000)
            self.assertTrue(self.received)
            await page.click("#stop")
            await expect(page.locator("#label")).to_have_text("Bereit")
        with self.subTest("Agent"):
            await page.click('[data-target="hermes"]')
            await page.click("#start")
            await expect(log).to_contain_text("Wie spät ist es?", timeout=15000)
            await expect(log).to_contain_text("Hier ist die Antwort.", timeout=15000)
            await page.click("#mute")
            await expect(page.locator("#label")).to_have_text("Mikrofon aus")
            await page.click("#stop")
            await expect(page.locator("#start")).to_be_enabled()
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()

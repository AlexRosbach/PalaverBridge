"""Render documentation screenshots in Chromium with fully isolated demo fixtures."""
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services import Config
from settings import describe


def main():
    demo = describe(Config({
        "BRIDGE_API_KEY": "example-gateway-for-rendering-only",
        "VOICE_TOKEN": "example-internal-voice-service",
        "LLM_BASE_URL": "http://192.0.2.10:11434/v1", "LLM_MODEL": "qwen4",
        "HERMES_BASE_URL": "http://192.0.2.11:8642/v1", "HERMES_API_KEY": "sample-hermes",
        "HA_URL": "http://192.0.2.12:8123", "HA_TOKEN": "sample-assist",
        "OPENCLAW_BASE_URL": "http://192.0.2.13:18789/v1", "OPENCLAW_API_KEY": "sample-openclaw",
        "BIND_IP": "192.0.2.10", "WYOMING_BIND_IP": "192.0.2.10",
    }))
    status = {"haru": True, "busy": False, "voice": True,
              "targets": {m: True for m in ("llm", "hermes", "openclaw", "homeassistant")}}
    url = "http://127.0.0.1:8891"
    output = ROOT / "docs" / "screenshots"
    output.mkdir(exist_ok=True)

    def serve(route):
        path = route.request.url.removeprefix(url)
        if path in ("/", "/settings", "/logo.svg"):
            file = {"/": "index.html", "/settings": "settings.html", "/logo.svg": "logo.svg"}[path]
            route.fulfill(path=ROOT / "web" / file)
        elif path == "/api/status":
            route.fulfill(json=status)
        elif path == "/admin/settings":
            route.fulfill(json=demo)
        else:
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 840}, locale="de-DE")
        page.route("**/*", serve)
        for path, submit, ready, filename in (
                ("/", "#connect", "#choices", "calls"),
                ("/settings", "#enter", "#panel", "settings")):
            page.goto(url + path)
            page.fill("#key", "only-for-local-demonstration")
            page.click(submit)
            expect(page.locator(ready)).to_be_visible()
            if path == "/settings":
                page.locator("#nav button").nth(4).click()
                expect(page.locator("#LLM_MODEL")).to_be_visible()
            page.wait_for_timeout(300)
            page.screenshot(path=output / f"voxbridge-{filename}.png", animations="disabled")
        browser.close()


if __name__ == "__main__":
    main()

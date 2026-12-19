"""Render documentation screenshots in Chromium with fully isolated demo fixtures."""
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import ASSETS  # noqa: E402
from services import Config  # noqa: E402
from settings import describe  # noqa: E402
from version import VERSION  # noqa: E402

URL = "http://127.0.0.1:8891"
OUTPUT = ROOT / "docs" / "screenshots"
DESKTOP = {"width": 1440, "height": 860}
PHONE = {"width": 390, "height": 844}
STATUS = {"haru": True, "busy": False, "voice": True, "version": VERSION,
          "targets": dict.fromkeys(("llm", "hermes", "openclaw", "homeassistant"), True)}
SETTINGS = {"version": VERSION, **describe(Config({
    "BRIDGE_API_KEY": "example-gateway-for-rendering-only",
    "VOICE_TOKEN": "example-internal-voice-service",
    "LLM_BASE_URL": "http://192.0.2.10:11434/v1", "LLM_MODEL": "qwen4",
    "HERMES_BASE_URL": "http://192.0.2.11:8642/v1", "HERMES_API_KEY": "sample-hermes",
    "HA_URL": "http://192.0.2.12:8123", "HA_TOKEN": "sample-assist",
    "OPENCLAW_BASE_URL": "http://192.0.2.13:18789/v1", "OPENCLAW_API_KEY": "sample-openclaw",
    "BIND_IP": "192.0.2.10", "WYOMING_BIND_IP": "192.0.2.10"}))}
TOKENS = [{"id": str(number), "name": name, "hint": hint, "access": access, "created": 1796000000, "last_used": used}
          for number, (name, hint, access, used) in enumerate((
              ("Hermes", "pb_4Kd9…x2Qf", ["haru", "audio"], 1797600000),
              ("OpenClaw", "pb_Wm7t…Lr0a", ["haru"], 1797600000),
              ("Home Assistant", "pb_9cZe…Vh3k", ["haru"], 0)))]
QUESTION = {"de": "Welche Lampen sind noch an?", "en": "Which lights are still on?"}
ANSWER = {"de": "Im Wohnzimmer brennt noch die Stehlampe. Alle anderen Lampen sind aus.",
          "en": "The floor lamp in the living room is still on. All other lights are off."}


def serve(route, lang, signed_in):
    path = route.request.url.removeprefix(URL)
    if path in ASSETS:
        route.fulfill(path=ROOT / "web" / ASSETS[path])
    elif path == "/api/session":
        route.fulfill(json={"configured": signed_in, "authenticated": signed_in, "setup_open": not signed_in})
    elif path == "/api/status":
        route.fulfill(json=STATUS)
    elif path == "/api/ask":
        route.fulfill(json={"answer": ANSWER[lang]})
    elif path == "/admin/settings":
        route.fulfill(json=SETTINGS)
    elif path == "/api/tokens":
        route.fulfill(json={"tokens": TOKENS})
    else:
        route.abort()


def shoot(browser, name, path, lang="en", theme="dark", viewport=DESKTOP, prepare=None, signed_in=True):
    context = browser.new_context(viewport=viewport, locale=lang, reduced_motion="reduce")
    context.add_init_script(f"localStorage.setItem('palaverbridge-lang', '{lang}');"
                            f"localStorage.setItem('palaverbridge-theme', '{theme}')")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("**/*", lambda route: serve(route, lang, signed_in))
    page.goto(URL + path)
    if signed_in:
        expect(page.locator("#title" if path == "/" else "#panel")).not_to_be_empty()
    else:
        expect(page.locator("#repeat")).to_be_visible()
    if prepare:
        prepare(page, lang)
    page.wait_for_timeout(300)
    assert not errors, errors[0]
    page.screenshot(path=OUTPUT / f"palaverbridge-{name}.png", animations="disabled")
    context.close()


def conversation(page, lang):
    page.click('[data-target="homeassistant"]')
    page.fill("#question", QUESTION[lang])
    page.click("#send")
    expect(page.locator("#messages")).to_contain_text(ANSWER[lang])


def language_model(page, _):
    page.locator("#nav button").nth(4).click()
    expect(page.locator("#LLM_MODEL")).to_be_visible()


def api_tokens(page, _):
    page.locator("#nav button").nth(8).click()
    expect(page.locator("#tokenList li")).to_have_count(len(TOKENS))


def main():
    OUTPUT.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        shoot(browser, "calls", "/", prepare=conversation)
        shoot(browser, "settings", "/settings", prepare=language_model)
        shoot(browser, "tokens", "/settings", prepare=api_tokens)
        shoot(browser, "light", "/", lang="de", theme="light", prepare=conversation)
        shoot(browser, "setup", "/", signed_in=False)
        shoot(browser, "mobile", "/", lang="de", viewport=PHONE)
        browser.close()


if __name__ == "__main__":
    main()

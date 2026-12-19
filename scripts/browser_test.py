"""Smoke-test the local PalaverBridge instance with Playwright Chromium, without a model call."""
import os
import sys

from playwright.sync_api import expect, sync_playwright

HOST = "http://127.0.0.1:8891"


def check_width(page):
    assert page.evaluate("[document.documentElement, document.querySelector('main')]"
                         ".every(node => node.scrollWidth <= node.clientWidth + 1)"), (
        f"Horizontal overflow at {page.viewport_size['width']} px"
    )


def main(admin_key, ui_key):
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 390, "height": 844}, locale="de-DE")
        page.set_default_timeout(12000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        def sign_in(key, submit, expected):
            expect(page.locator("#login")).to_be_visible()
            check_width(page)
            field = page.locator("#key")
            field.fill(key)
            page.locator(submit).click()
            expect(page.locator(expected)).to_be_visible(timeout=12000)
            expect(field).to_have_value("")
            check_width(page)

        page.goto(HOST + "/")
        sign_in(ui_key, "#connect", "#choices")
        expect(page.locator('#choices [data-target="haru"]')).to_be_visible()
        page.locator("#logout").click()
        expect(page.locator("#login")).to_be_visible()
        page.locator('.auth-foot a[href="/settings"]').click()
        sign_in(admin_key, "#enter", "#panel")

        # Language and theme apply at once and survive a reload. The key must not.
        root, title = page.locator("html"), page.locator("#panel h1")
        expect(title).to_have_text("Einstellungen")
        page.locator("#topbar [data-role=language]").click()
        page.locator("#topbar [data-role=theme]").click()
        expect(title).to_have_text("Settings")
        page.reload()
        expect(root).to_have_class("light")
        expect(root).to_have_attribute("lang", "en")
        sign_in(admin_key, "#enter", "#panel")
        expect(title).to_have_text("Settings")
        page.locator("#topbar [data-role=language]").click()
        page.locator("#topbar [data-role=theme]").click()

        page.locator("#menuOpen").click()
        expect(page.locator("#sidebar nav a").first).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#sidebar nav a").first).not_to_be_visible()
        for width, height in ((390, 844), (1440, 900)):
            page.set_viewport_size({"width": width, "height": height})
            tabs = page.locator("#nav button")
            assert tabs.count() >= 8
            for tab in tabs.all():
                tab.click()
                expect(tab).to_have_attribute("aria-pressed", "true")
                check_width(page)
            tabs.first.click()

        rms = page.locator("#HARU_RMS")
        previous = rms.input_value()
        sample = "66" if previous != "66" else "65"
        try:
            rms.fill(sample)
            with page.expect_response(lambda r: r.url == HOST + "/admin/settings"
                                      and r.request.method == "PUT") as saved:
                page.locator("#save").click()
            assert saved.value.ok
            assert saved.value.request.post_data_json == {"values": {"HARU_RMS": sample}}
            expect(page.locator("#saved")).to_be_visible()
            page.reload()
            sign_in(admin_key, "#enter", "#panel")
            expect(rms).to_have_value(sample)
        finally:
            # Even a failed reload must not leave the test value in the gateway.
            restored = page.request.put(HOST + "/admin/settings",
                                        headers={"Authorization": "Bearer " + admin_key},
                                        data={"values": {"HARU_RMS": previous}})
            assert restored.ok and restored.json()["values"]["HARU_RMS"] == previous
        page.locator("#logout").click()
        expect(page.locator("#login")).to_be_visible()
        assert not errors, "Browser error: " + errors[0]
        browser.close()
    print("PalaverBridge browser smoke passed: logins, languages, themes, menu, settings, reload, restore, mobile + desktop")


if __name__ == "__main__":
    admin = os.environ.get("ADMIN_API_KEY")
    ui = os.environ.get("UI_API_KEY")
    if not admin or not ui:
        sys.exit("Set ADMIN_API_KEY and UI_API_KEY for the test instance.")
    try:
        main(admin, ui)
    except Exception as exc:
        # Playwright call logs may include a fill action.
        msg = str(exc).replace(admin, "[redacted]").replace(ui, "[redacted]")
        sys.exit(f"Browser test failed ({type(exc).__name__}): {msg}")

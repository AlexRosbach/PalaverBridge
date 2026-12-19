"""Smoke-test the local PalaverBridge instance with Playwright Chromium, without a model call."""
import secrets
import sys

from playwright.sync_api import expect, sync_playwright

HOST = "http://127.0.0.1:8891"


def check_width(page):
    assert page.evaluate("[document.documentElement, document.querySelector('main')]"
                         ".every(node => node.scrollWidth <= node.clientWidth + 1)"), (
        f"Horizontal overflow at {page.viewport_size['width']} px"
    )


def main(password):
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 390, "height": 844}, locale="de-DE")
        page.set_default_timeout(12000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        note = page.locator("#loginNote")

        def sign_in(expected):
            expect(page.locator("#login")).to_be_visible()
            check_width(page)
            page.locator("#password").fill(password)
            page.locator("#enter").click()
            expect(page.locator(expected)).to_be_visible(timeout=12000)
            expect(page.locator("#password")).to_have_value("")
            check_width(page)

        # First setup: the password has to be repeated correctly.
        page.goto(HOST + "/")
        expect(page.locator("#repeat")).to_be_visible()
        check_width(page)
        page.locator("#password").fill(password)
        page.locator("#repeat").fill("something else")
        page.locator("#enter").click()
        expect(note).to_be_visible()
        page.locator("#repeat").fill(password)
        page.locator("#enter").click()
        expect(page.locator("#choices")).to_be_visible()
        expect(page.locator('#choices [data-target="haru"]')).to_be_visible()

        # The same session opens the settings, also after a reload.
        page.goto(HOST + "/settings")
        root, title = page.locator("html"), page.locator("#panel h1")
        expect(title).to_have_text("Einstellungen")
        page.locator("#topbar [data-role=language]").click()
        page.locator("#topbar [data-role=theme]").click()
        expect(title).to_have_text("Settings")
        page.reload()
        expect(root).to_have_class("light")
        expect(root).to_have_attribute("lang", "en")
        expect(title).to_have_text("Settings")
        page.locator("#topbar [data-role=language]").click()
        page.locator("#topbar [data-role=theme]").click()

        # Signing out ends the session for both pages. A wrong password is refused.
        page.locator("#logout").click()
        expect(page.locator("#login")).to_be_visible()
        expect(page.locator("#repeat")).not_to_be_visible()
        page.locator("#password").fill("wrong-password")
        page.locator("#enter").click()
        expect(note).to_have_text("Das Passwort ist falsch")
        sign_in("#panel")

        page.locator("#menuOpen").click()
        expect(page.locator("#sidebar nav a").first).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#sidebar nav a").first).not_to_be_visible()
        for width, height in ((390, 844), (1440, 900)):
            page.set_viewport_size({"width": width, "height": height})
            tabs = page.locator("#nav button")
            assert tabs.count() == 10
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
            expect(page.locator("#panel")).to_be_visible()
            expect(rms).to_have_value(sample)
        finally:
            # Even a failed reload must not leave the test value in the gateway.
            restored = page.request.put(HOST + "/admin/settings",
                                        headers={"Origin": HOST},
                                        data={"values": {"HARU_RMS": previous}})
            assert restored.ok and restored.json()["values"]["HARU_RMS"] == previous

        # Create an API token, use it like another program and delete it again.
        tabs.nth(8).click()
        page.get_by_role("button", name="Home Assistant", exact=True).last.click()
        expect(page.locator("#tokenName")).to_have_value("Home Assistant")
        page.locator("#createToken").click()
        expect(page.locator("#tokenResult")).to_be_visible()
        check_width(page)
        bearer = {"Authorization": "Bearer " + page.locator("#newToken").input_value()}
        program = pw.request.new_context()
        answer = program.get(HOST + "/v1/models", headers=bearer)
        assert answer.ok and "haru-4b" in [model["id"] for model in answer.json()["data"]]
        row = page.locator("#tokenList li")
        expect(row).to_contain_text("Home Assistant")
        page.once("dialog", lambda dialog: dialog.accept())
        row.get_by_role("button").click()
        expect(page.locator("#saved")).to_have_text("Token gelöscht.")
        expect(page.locator("#newToken")).to_have_value("")
        assert program.get(HOST + "/v1/models", headers=bearer).status == 401
        program.dispose()

        # Change the password and use the new one.
        tabs.last.click()
        for field, value in (("#currentPassword", password), ("#newPassword", password + "2"),
                             ("#newPasswordRepeat", password + "2")):
            page.locator(field).fill(value)
        page.locator("#changePassword").click()
        expect(page.locator("#saved")).to_have_text("Passwort geändert.")
        password += "2"
        page.locator("#logout").click()
        sign_in("#panel")
        page.locator("#logout").click()
        expect(page.locator("#login")).to_be_visible()
        assert not errors, "Browser error: " + errors[0]
        browser.close()
    print("PalaverBridge browser smoke passed: first setup, sign-in, API token, password change, languages, themes, menu, settings, reload, restore, mobile + desktop")


if __name__ == "__main__":
    # Needs a fresh instance without a password. This one is only for the test.
    secret = secrets.token_urlsafe(16)
    try:
        main(secret)
    except Exception as exc:
        # Playwright call logs may include a fill action.
        sys.exit(f"Browser test failed ({type(exc).__name__}): " + str(exc).replace(secret, "[redacted]"))

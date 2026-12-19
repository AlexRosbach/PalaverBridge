# Development and verification

## Local checks

Use Python 3.12 with the [development requirements](../requirements-dev.txt), Node.js 22 or later and FFmpeg. Run the following in a clean checkout.

```bash
python scripts/check_project.py
ruff check .
node --test tests/web.test.mjs
python -m unittest discover -s tests -v
python -m unittest voice.test_voice -v
```

The gateway tests use actual loopback HTTP, WebSocket and Wyoming TCP connections, simulated backends and real FFmpeg codecs. They cover separate key scopes, provider settings, SSE delivery, direct and delegated audio, target isolation, cancellation, timeouts and busy responses. `tests/test_browser.py` runs calls through the real gateway in Chromium with a synthetic microphone and is skipped without Playwright. The voice tests skip PyAV or model checks if they are unavailable.

For a real local worker run `sh init.sh --voice` once, then `docker compose up -d --build --wait --wait-timeout 600`. Check `docker compose exec bridge python probe.py --voice` and run `docker compose exec -e VOICE_TEST_MODELS=1 voice python -m unittest test_voice -v`. The optional Haru server is checked separately by `probe.py --haru`.

## CI

```mermaid
flowchart LR
    Start((Change)) --> Lint["Lint and static checks"]
    Start --> Tests["Protocol and browser tests"]
    Start --> Security["Secret scan, Bandit, Semgrep"]
    Lint --> Gate{All passed?}
    Tests --> Gate
    Security --> Gate
    Gate -- Yes --> AMD["Images amd64"]
    Gate -- Yes --> ARM["Images arm64"]
    AMD --> Done(("Verified, SBOM stored"))
    ARM --> Done
```

- [PR validation](../.github/workflows/pr-validation.yml) runs for pull requests, pushes to main and manual dispatch. It lints the project and tests the protocols, Compose, the web console, both languages and the mobile layout using a fresh local test configuration.
- [Docker build and scan](../.github/workflows/docker-build.yml) starts once all source checks pass. It builds both runtime images natively on amd64 and arm64, exercises Whisper and Piper, checks startup, scans for fixable high and critical vulnerabilities and stores a CycloneDX bill of materials for 14 days.
- [Security checks](../.github/workflows/security.yml) runs a repository secret scan and static analysis. Every Monday it also rebuilds and scans the images, because new vulnerabilities appear without a commit.
- [Dependabot](../.github/dependabot.yml) proposes grouped updates once a month. Python stays on 3.12, because 3.13 removed the `audioop` module used by the audio path.

Workflows request read-only repository access. They do not publish images or deploy to a homelab. To publish later, add a separate job after `docker` in PR validation that runs only for pushes to main, uses its own GitHub environment and pushes the images that passed the scan.

The browser test changes a setting and restores it. Use a disposable instance with test keys, not live credentials. A green run cannot verify a private user's microphones, GPUs, agent permissions, TLS proxy or device controls.

## Before updating the version

Change [VERSION](../VERSION), image tags in [Compose](../compose.yaml), the README badge and [changelog](../CHANGELOG.md). Run the static check and the complete protocol suite. Verify real clients on a staging host before promoting a release.

## Web console

The console in `web/` uses plain ES modules without a build step. `shell.js` renders the sidebar and top bar, `calls.js` and `settings.js` implement the two pages. Colors and components in `app.css` follow the LanLens design tokens.

- Add every new file to `ASSETS` in [app.py](../app.py). Other paths are not served.
- Add interface texts in both languages to `i18n.js`, and an English text for each new `Problem` message to [messages.py](../messages.py). Tests fail for a missing text.
- The Content Security Policy blocks inline scripts and styles.

## Refresh the product screenshots

With Playwright and its Chromium binary installed, run `python scripts/screenshots.py` from the repository root. Every browser request is intercepted and fulfilled with the checked-out HTML and synthetic demo configuration. The script does not read a live gateway, settings file or user key. The validation workflow keeps the resulting images as a short-lived artifact.

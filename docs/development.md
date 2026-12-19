# Development

## Run the checks

You need Python 3.12, Node.js 22 or later and FFmpeg.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium

python scripts/check_project.py
ruff check .
node --test tests/web.test.mjs
python -m unittest discover -s tests -v
python -m unittest voice.test_voice -v
```

The tests use real local HTTP, WebSocket and Wyoming connections with simulated services, and real FFmpeg codecs. `tests/test_browser.py` makes complete calls in Chromium with a synthetic microphone. It is skipped without Playwright. Tests that need PyAV or the speech models are skipped outside the voice container.

`scripts/browser_test.py` sets a password and changes settings on a running gateway. Use a fresh test instance.

To test the real speech models:

```bash
docker compose up -d --build --wait --wait-timeout 600
docker compose exec bridge python probe.py --voice
docker compose exec -e VOICE_TEST_MODELS=1 voice python -m unittest test_voice -v
```

This loads the models a second time. With `VOICE_MODEL=medium`, set `VOICE_MEMORY=5g` first.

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

- [PR validation](../.github/workflows/pr-validation.yml) runs for pull requests and pushes to `main`.
- [Docker build and scan](../.github/workflows/docker-build.yml) builds both images on amd64 and arm64, runs the real `base` and `small` models, blocks fixable high and critical vulnerabilities and keeps the bills of materials for 14 days.
- [Security checks](../.github/workflows/security.yml) also rebuild and scan the images every Monday, because new vulnerabilities appear without a commit.
- [Dependabot](../.github/dependabot.yml) proposes updates once a month. Python stays on 3.12, because 3.13 removed the `audioop` module that the audio path needs.

The workflows only read the repository. They do not publish images. To add that later, create a separate job after `docker` that runs only on `main`, uses its own GitHub environment and pushes the scanned images.

## Release a version

1. Change [VERSION](../VERSION), the image tags in [compose.yaml](../compose.yaml), the README badge and the [changelog](../CHANGELOG.md). `check_project.py` finds mismatches.
2. Test the real clients and devices on your own installation.

## Web console

The console in `web/` uses plain ES modules without a build step. `shell.js` renders the sidebar and top bar, `calls.js` and `settings.js` implement the two pages. Colors and components in `app.css` follow [LanLens](https://github.com/AlexRosbach/LanLens).

- Add every new file to `ASSETS` in [app.py](../app.py). Other paths are not served.
- Add interface texts in both languages to `i18n.js`, and an English text for each new `Problem` message to [messages.py](../messages.py). Tests fail for a missing text.
- The Content Security Policy blocks inline scripts and styles.

## Screenshots

`python scripts/screenshots.py` renders the screenshots with demonstration data. It does not contact a gateway. CI also stores them as an artifact for seven days.

# Development and verification

## Local checks

Use Python 3.12 with the [gateway requirements](../requirements.txt) and FFmpeg. Run the following in a clean checkout.

```bash
python scripts/check_project.py
python -m unittest discover -s tests -v
python -m unittest voice.test_voice -v
```

The gateway tests use actual loopback HTTP, WebSocket and Wyoming TCP connections, simulated backends and real FFmpeg codecs. They cover separate key scopes, provider settings, SSE delivery, direct and delegated audio, target isolation, cancellation, timeouts and busy responses. The voice tests skip PyAV or model checks if they are unavailable.

For a real local worker run `sh init.sh --voice` once, then `docker compose up -d --build --wait --wait-timeout 600`. Check `docker compose exec bridge python probe.py --voice` and run `docker compose exec -e VOICE_TEST_MODELS=1 voice python -m unittest test_voice -v`. The optional Haru server is checked separately by `probe.py --haru`.

## CI

- [PR validation](../.github/workflows/pr-validation.yml) runs for pull requests, pushes to main and manual dispatch. It tests Python, Compose, the web console and mobile layout using a fresh local test configuration.
- [Docker build and scan](../.github/workflows/docker-build.yml) builds both runtime images, exercises Whisper and Piper, checks startup and scans for fixable high and critical vulnerabilities.
- [Security checks](../.github/workflows/security.yml) runs a repository secret scan and static analysis. Workflows request read-only repository access. They do not publish images or deploy to a homelab.

The browser test changes a setting and restores it. Use a disposable instance with test keys, not live credentials. A green run cannot verify a private user's microphones, GPUs, agent permissions, TLS proxy or device controls.

## Before updating the version

Change [VERSION](../VERSION), image tags in [Compose](../compose.yaml) and the Docker workflow, the README badge and [changelog](../CHANGELOG.md). Run the static check and the complete protocol suite. Verify real clients on a staging host before promoting a release.

## Refresh the product screenshots

With Playwright and its Chromium binary installed, run `python scripts/screenshots.py` from the repository root. Every browser request is intercepted and fulfilled with the checked-out HTML and synthetic demo configuration. The script does not read a live gateway, settings file or user key. The validation workflow keeps the resulting images as a short-lived artifact.

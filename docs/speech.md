# Speech service

The optional `voice` container recognizes German with Whisper and speaks with Piper. Everything runs on the CPU of your host. You do not need it for direct calls with Haru, or if both speech functions use external services.

Start it by setting `COMPOSE_PROFILES=voice` in `.env`, or use `sh init.sh --voice` for a new installation. It listens on `127.0.0.1:8892` only.

## Choose a Whisper model

Set `VOICE_MODEL` in `.env` and run `docker compose up -d`. The default is `base`.

| Model | Download | RAM for Whisper | Word errors | Sentences without errors | Time per sentence |
| --- | --- | --- | --- | --- | --- |
| `base` | 148 MB | 0.4 GiB | 16–18 % | 27 of 72 | 1–1.5 s |
| `small` | 486 MB | 0.7 GiB | 11–13 % | 36 of 72 | 3–4.5 s |
| `medium` | 1.5 GB | 1.6 GiB | 5 % | 52 of 72 | 9–13 s |

Measured in December 2026 on GitHub runners with two CPU threads (AMD EPYC 7763 and Arm Neoverse N2). The Piper voice spoke twelve short German sentences, mostly smart home commands, three times on each machine. The table shows how the models compare. Your voice and microphone will give different values. `large-v3-turbo` was hardly more accurate than `medium` and slower (14–21 s), so it is not offered.

- Even `medium` misunderstands some commands. Require a confirmation for critical actions in the target system.
- For both speed and accuracy, run an OpenAI-compatible Whisper service on a GPU and enter it under **Settings → Speech to text**. `VOICE_MODEL` then has no effect.
- Larger models are stored in `/models/whisper-<name>`. After switching away, free the space with `docker compose exec voice rm -r /models/whisper-medium`.

## Resources

| Setting | Default | Notes |
| --- | --- | --- |
| `VOICE_THREADS` | `2` | 1 to 8 threads. Use 1 if a language model shares the CPU. |
| `VOICE_CPUS` | `2.0` | CPU limit of the container. Raise it together with the threads. |
| `VOICE_MEMORY` | `3g` | Memory limit. A container with `medium` used 2.1 GiB in our test. |

## Models and privacy

The first start downloads the models from Hugging Face in fixed revisions. Weights are checked against SHA-256 checksums on every start. After that the service works offline. If it reports a damaged file, delete that file from the volume and restart.

Audio stays on the host. Larger uploads can be stored in `/tmp` temporarily. Access logs are off.

## API

The gateway uses this API with `VOICE_TOKEN`. Other clients should use the [gateway API](api.md).

| Route | Input | Output |
| --- | --- | --- |
| `GET /health` | none | Ready once both models are loaded |
| `POST /v1/audio/transcriptions` | Form field `file` in WAV, WebM, Ogg, FLAC, MP3 or MP4, up to 8 MiB and 120 s | JSON with `text`, which can be empty for silence |
| `POST /v1/audio/speech` | JSON with `input` up to 2,500 characters | WAV, 22,050 Hz, mono, 16 bit |

One recognition and one synthesis can run at the same time. Otherwise the service answers with HTTP 429.

## Licenses

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) and the Systran conversions of Whisper [Base](https://huggingface.co/Systran/faster-whisper-base), [Small](https://huggingface.co/Systran/faster-whisper-small) and [Medium](https://huggingface.co/Systran/faster-whisper-medium) use the MIT license. [Piper](https://github.com/OHF-Voice/piper1-gpl) uses GPL-3.0-or-later. The model card of the [Thorsten voice](https://huggingface.co/rhasspy/piper-voices/blob/main/de/de_DE/thorsten/medium/MODEL_CARD) lists its dataset as CC0.

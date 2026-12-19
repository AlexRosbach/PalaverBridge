# Third-party components

This repository contains the gateway code, configuration examples and tests. The following dependencies are obtained separately at build or run time. Review their upstream licenses and the exact installed versions before redistribution.

| Component | Purpose | Upstream |
| --- | --- | --- |
| CPython, aiohttp | Runtime, HTTP and WebSockets | [Python](https://www.python.org/), [aiohttp](https://github.com/aio-libs/aiohttp) |
| Debian FFmpeg, PyAV | Encoding and decoding | [FFmpeg](https://ffmpeg.org/legal.html), [PyAV](https://github.com/PyAV-Org/PyAV) |
| faster-whisper, CTranslate2, ONNX Runtime | Local inference | [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [CTranslate2](https://github.com/OpenNMT/CTranslate2), [ONNX Runtime](https://github.com/microsoft/onnxruntime) |
| Piper | Speech synthesis | [Piper](https://github.com/OHF-Voice/piper1-gpl) |
| Whisper Base, Small or Medium and Thorsten Medium | Downloaded model data | [Whisper](https://huggingface.co/Systran/faster-whisper-base), [Thorsten](https://huggingface.co/rhasspy/piper-voices/tree/main/de/de_DE/thorsten/medium) |

The two [dependency lists](requirements.txt) and [voice pins](voice/requirements.txt) identify direct Python dependencies. See [the downloader](voice/service.py) for exact model revisions. Model weights, client source trees, speech.cpp, Haru and Qwen are not included. The optional development-only MCP example uses [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk).

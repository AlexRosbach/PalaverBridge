# Third-party components

The [MIT License](LICENSE) covers the code in this repository. The components below are not part of it. They are downloaded when you build or start the containers and have their own licenses. Before you distribute built images, check the licenses of the installed versions. Piper and parts of the Debian FFmpeg package use the GPL, which requires you to offer the corresponding source code.

| Component | Purpose | Upstream |
| --- | --- | --- |
| CPython, aiohttp | Runtime, HTTP and WebSockets | [Python](https://www.python.org/), [aiohttp](https://github.com/aio-libs/aiohttp) |
| Debian FFmpeg, PyAV | Encoding and decoding | [FFmpeg](https://ffmpeg.org/legal.html), [PyAV](https://github.com/PyAV-Org/PyAV) |
| faster-whisper, CTranslate2, ONNX Runtime | Local inference | [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [CTranslate2](https://github.com/OpenNMT/CTranslate2), [ONNX Runtime](https://github.com/microsoft/onnxruntime) |
| Piper, GPL-3.0-or-later | Speech synthesis | [Piper](https://github.com/OHF-Voice/piper1-gpl) |
| Whisper Base, Small or Medium and Thorsten Medium | Downloaded model data | [Whisper](https://huggingface.co/Systran/faster-whisper-base), [Thorsten](https://huggingface.co/rhasspy/piper-voices/tree/main/de/de_DE/thorsten/medium) |

The two [dependency lists](requirements.txt) and [voice pins](voice/requirements.txt) identify direct Python dependencies. See [the downloader](voice/service.py) for exact model revisions. Speech models, client applications, speech.cpp and Haru are not included. The optional development-only MCP example uses [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk).

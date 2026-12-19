FROM python:3.12.16-slim-bookworm

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp \
    HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgomp1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o 10001 -g 10001 -m 0750 /models
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: -r requirements.txt \
    && pip check \
    && python -m pip uninstall -y --disable-pip-version-check --root-user-action=ignore pip \
    && rm -rf "$(python -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')/ensurepip" \
    && python -c "from faster_whisper import WhisperModel; from piper_tts import PiperVoice; import av, aiohttp"
COPY service.py test_voice.py ./
ARG PALAVERBRIDGE_COMMIT=unknown
LABEL org.opencontainers.image.title="PalaverBridge voice worker" \
      org.opencontainers.image.description="Local German speech recognition and synthesis for PalaverBridge" \
      org.opencontainers.image.source="https://github.com/AlexRosbach/PalaverBridge" \
      org.opencontainers.image.revision=$PALAVERBRIDGE_COMMIT
USER 10001:10001
RUN python -m unittest -v test_voice.py
HEALTHCHECK --interval=30s --timeout=4s --start-period=10m --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8892/health',timeout=3).close()"]
CMD ["python", "service.py"]

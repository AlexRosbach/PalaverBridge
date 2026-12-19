FROM python:3.12.16-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o 10001 -g 10001 -m 0700 /data
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: -r requirements.txt && pip check
COPY app.py services.py realtime.py probe.py gateway.py dialogue.py settings.py formats.py wyoming_server.py ./
COPY web/index.html web/settings.html web/logo.svg web/
COPY init.sh .env.example ./
COPY tests/ tests/
USER 10001:10001
RUN python -m unittest discover -s tests -v
HEALTHCHECK --interval=20s --timeout=5s --start-period=8s --retries=3 CMD ["python","probe.py","--health"]
CMD ["python","app.py"]


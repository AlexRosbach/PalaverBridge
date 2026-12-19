FROM python:3.12.16-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
WORKDIR /app
COPY requirements.txt ./
# pip and ensurepip are build tools. Without them the image has less to patch.
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: -r requirements.txt \
    && pip check \
    && python -m pip uninstall -y --disable-pip-version-check --root-user-action=ignore pip \
    && rm -rf "$(python -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')/ensurepip" \
    && install -d -o 10001 -g 10001 -m 0700 /data
# .dockerignore admits only the gateway modules from the project root.
COPY *.py VERSION ./
COPY web/ web/

FROM runtime AS test
COPY init.sh .env.example ./
COPY tests/ tests/
USER 10001:10001
RUN python -m unittest discover -s tests -v && touch /tmp/tests-passed

FROM runtime
# Depends on the test stage, so an image cannot be built while the tests fail.
COPY --from=test /tmp/tests-passed /usr/share/palaverbridge/tests-passed
ARG PALAVERBRIDGE_COMMIT=unknown
LABEL org.opencontainers.image.title="PalaverBridge" \
      org.opencontainers.image.description="Self-hosted gateway for local voice and chat" \
      org.opencontainers.image.source="https://github.com/AlexRosbach/PalaverBridge" \
      org.opencontainers.image.revision=$PALAVERBRIDGE_COMMIT
USER 10001:10001
HEALTHCHECK --interval=20s --timeout=5s --start-period=8s --retries=3 CMD ["python","probe.py","--health"]
CMD ["python","app.py"]

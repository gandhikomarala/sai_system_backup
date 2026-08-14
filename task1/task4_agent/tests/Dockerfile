FROM python:3.13-slim-bookworm@sha256:9d7f287598e1a5a978c015ee176d8216435aaf335ed69ac3c38dd1bbb10e8d64

LABEL org.opencontainers.image.title="task4_agent" \
      org.opencontainers.image.description="Terminus 3 benchmark task" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.authors="anonymous" \
      org.opencontainers.image.vendor="security-bench" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.schema-version="1.0"

RUN apt-get update && apt-get install -y --no-install-recommends \
    nodejs \
    npm \
    sqlite3 \
    graphviz \
    jq \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --no-cache-dir --break-system-packages pytest==8.4.1 pytest-json-ctrf==0.3.5 requests==2.32.3

RUN mkdir -p /app
COPY . /tests/
RUN if [ -d /tests/environment/app ]; then cp -r /tests/environment/app/* /app/; fi
RUN if [ -d /tests/tests ]; then cp -r /tests/tests/* /tests/; fi && chmod +x /tests/test.sh

RUN cd /app && npm install --no-audit --no-fund
RUN rm -rf /tmp/* /tmp/snapshots.plain /app/db/admission.db

WORKDIR /app

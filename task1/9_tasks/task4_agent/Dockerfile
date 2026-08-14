FROM python:3.13-slim-bookworm@sha256:d30f7b534b172a3e0f0dfc838e55e093952d4314c11b15102558f62f8319694e

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        graphviz \
        sqlite3 \
        jq \
        nodejs \
        npm \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5 requests==2.32.3

RUN mkdir -p /app

WORKDIR /app

FROM node:20-bookworm-slim@sha256:2cf067cfed83d5ea958367df9f966191a942351a2df77d6f0193e162b5febfc0

LABEL org.opencontainers.image.title="task4_agent" \
      org.opencontainers.image.description="Terminus 3 benchmark task" \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.authors="anonymous" \
      org.opencontainers.image.vendor="security-bench" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.schema-version="1.0"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        graphviz \
        sqlite3 \
        git \
        gnupg \
        python3 \
        python3-pip \
        python3-pytest \
        jq \
        tmux \
        asciinema \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --no-cache-dir --break-system-packages pytest==8.4.1 pytest-json-ctrf==0.3.5 requests==2.32.3

WORKDIR /app

COPY app /app

RUN npm install --prefix /app --no-audit --no-fund

CMD ["node", "/app/src/server.js"]

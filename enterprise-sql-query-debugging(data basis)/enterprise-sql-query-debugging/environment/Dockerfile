FROM python:3.13-slim-bookworm@sha256:e853aef5a8b52fb7d636b7b545aea2fb90f41c27101ee1d2f25789f29a7b5cf8

LABEL org.opencontainers.image.source="https://example.com/terminus3/task" \
      org.opencontainers.image.revision="0000000" \
      org.opencontainers.image.created="2026-01-01T00:00:00Z"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tmux \
        asciinema \
        sqlite3 \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5

WORKDIR /app

# Schema, seed data, broken query and reference results are part of the environment
COPY schema.sql seed.sql broken_query.sql expected_results.csv /app/

# Build the SQLite database at image build time
RUN sqlite3 /app/analytics.db < /app/schema.sql \
    && sqlite3 /app/analytics.db < /app/seed.sql \
    && touch /app/fixed_query.sql

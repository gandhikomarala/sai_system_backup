FROM python:3.13-slim-bookworm@sha256:e853aef5a8b52fb7d636b7b545aea2fb90f41c27101ee1d2f25789f29a7b5cf8

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        sqlite3 \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5

WORKDIR /app

COPY schema.sql seed.sql expected_results.csv /app/
COPY test.sh test_outputs.py /tests/
RUN chmod +x /tests/test.sh

RUN sqlite3 /app/analytics.db < /app/schema.sql \
    && sqlite3 /app/analytics.db < /app/seed.sql \
    && touch /app/fixed_query.sql

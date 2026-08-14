FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:01f42367a0a94ad4bc17111776fd66e3500c1d87c15bbd6055b7371d39c124fb

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        tmux \
        asciinema \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    pytest==8.4.1 \
    pytest-json-ctrf==0.3.5 \
    pytest-asyncio==0.23.6 \
    httpx==0.27.0

COPY frontend/package.json /app/frontend/
RUN cd /app/frontend && npm install

COPY setup.sh /app/setup.sh
RUN chmod +x /app/setup.sh

COPY backend /app/backend
COPY frontend /app/frontend

ENV PYTHONPATH=/app/backend

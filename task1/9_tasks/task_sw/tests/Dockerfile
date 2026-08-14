FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:01f42367a0a94ad4bc17111776fd66e3500c1d87c15bbd6055b7371d39c124fb

RUN python -m pip install --no-cache-dir \
    pytest==8.4.1 \
    pytest-json-ctrf==0.3.5 \
    httpx==0.27.0 \
    fastapi==0.111.0 \
    uvicorn==0.29.0 \
    sqlalchemy==2.0.36

RUN mkdir -p /app
RUN mkdir -p /app/frontend/src
RUN mkdir -p /tests
RUN mkdir -p /logs/verifier

COPY test_outputs.py /tests/test_outputs.py
COPY test.sh /tests/test.sh
RUN chmod +x /tests/test.sh

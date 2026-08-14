FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:de572b33eae61a53675a87bbd02b5e365df7b6b2b06c9276124e965cec08c452

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tmux \
        asciinema \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pytest==8.4.1 pytest-json-ctrf==0.3.5

RUN mkdir -p /app
RUN mkdir -p /app/output

WORKDIR /tests

COPY . /tests/
RUN chmod +x /tests/test.sh

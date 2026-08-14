FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:01f42367a0a94ad4bc17111776fd66e3500c1d87c15bbd6055b7371d39c124fb

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        git \
        curl \
        unzip \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt

WORKDIR /app
COPY app/ /app/app/
COPY model-policies/ /app/model-policies/
COPY governance/ /app/governance/
RUN mkdir -p /app/generated

ENV PYTHONPATH="/app/app"
CMD ["/bin/bash"]

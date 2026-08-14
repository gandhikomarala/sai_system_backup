FROM python:3.11-slim

# Install opa cli
ENV OPA_VERSION=1.8.0
RUN apt-get update && apt-get install -y curl ca-certificates jq && rm -rf /var/lib/apt/lists/* \
  && curl -sSL -o /tmp/opa https://openpolicyagent.org/downloads/v${OPA_VERSION}/opa_linux_amd64_static \
  && chmod +x /tmp/opa && mv /tmp/opa /usr/local/bin/opa

WORKDIR /app
COPY . /app

RUN chmod +x /app/solution/solve.sh /app/tests/test.sh

# Python deps
RUN pip install --no-cache-dir -r /app/requirements.txt || true

CMD ["bash"]


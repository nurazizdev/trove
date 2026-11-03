# Worker image: pulls jobs from Postgres and runs the engine. Mount the host Docker socket (or use a
# sibling sandbox host) so the worker can create secure sandboxes for untrusted task code.
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      g++ nodejs git bash ca-certificates coreutils curl docker.io \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

WORKDIR /app
COPY packages/engine /app/packages/engine
COPY apps/worker /app/apps/worker
RUN uv pip install --system /app/packages/engine /app/apps/worker

ENV PYTHONUNBUFFERED=1 TROVE_SANDBOX=docker
ENTRYPOINT ["trove-worker"]

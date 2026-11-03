# Engine image: the trove CLI with the Docker sandbox available inside (docker-in-docker at runtime).
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      g++ nodejs git bash ca-certificates coreutils curl \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

WORKDIR /app
COPY packages/engine /app/packages/engine
RUN uv pip install --system /app/packages/engine

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["trove"]
CMD ["doctor"]

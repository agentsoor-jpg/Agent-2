# agents/openhands/Dockerfile (بديل - clone method)
FROM python:3.11-slim

ARG OPENHANDS_REPO=https://github.com/All-Hands-AI/OpenHands.git
ARG OPENHANDS_REF=main

ENV PYTHONUNBUFFERED=1 PORT=3001

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git curl ca-certificates libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
RUN git clone --depth 1 --branch ${OPENHANDS_REF} ${OPENHANDS_REPO} /tmp/openhands
WORKDIR /tmp/openhands
RUN pip install --no-cache-dir -e .

RUN pip install --no-cache-dir "uvicorn[standard]"

WORKDIR /app
EXPOSE 3001
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:${PORT:-3001}/health || exit 1

CMD sh -c 'python -m openhands --http-server --host 0.0.0.0 --port ${PORT:-3001}'

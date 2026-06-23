# agents/openhands/Dockerfile (fixed for pip direct URL syntax)
FROM python:3.11-slim

ARG OPENHANDS_REPO=https://github.com/All-Hands-AI/OpenHands.git
ARG OPENHANDS_REF=main

ENV PYTHONUNBUFFERED=1 \
    PORT=3001

# system deps for building packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git curl ca-certificates libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ensure pip tooling is recent
RUN pip install --upgrade pip setuptools wheel

# Install OpenHands via PEP-508 direct URL syntax (includes extras)
RUN pip install --no-cache-dir "openhands[server] @ git+${OPENHANDS_REPO}@${OPENHANDS_REF}"

# Ensure uvicorn is available (safe fallback)
RUN pip install --no-cache-dir "uvicorn[standard]"

EXPOSE 3001

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:${PORT:-3001}/health || exit 1

# Use PORT env supplied by Render; expand at runtime
CMD sh -c 'python -m openhands --http-server --host 0.0.0.0 --port ${PORT:-3001}'

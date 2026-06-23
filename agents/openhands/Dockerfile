# agents/openhands/Dockerfile - Render-ready (uses Python 3.12)
FROM python:3.12-slim

ARG OPENHANDS_REPO=https://github.com/All-Hands-AI/OpenHands.git
ARG OPENHANDS_REF=main

ENV PYTHONUNBUFFERED=1 \
    PORT=3001

# Install system deps needed to build wheels and run common libs
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git curl ca-certificates libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Ensure pip/tools recent
RUN pip install --upgrade pip setuptools wheel

# Install OpenHands package from Git using PEP-508 direct URL syntax.
# Use the package name that OpenHands exposes on install (openhands-ai).
# The extras [server] are kept if supported by the package.
RUN pip install --no-cache-dir "openhands-ai[server] @ git+${OPENHANDS_REPO}@${OPENHANDS_REF}"

# Ensure uvicorn available as fallback if the package requires it
RUN pip install --no-cache-dir "uvicorn[standard]"

EXPOSE 3001

# Healthcheck (optional)
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:${PORT:-3001}/health || exit 1

# Start using the OpenHands CLI module (expand PORT at runtime)
CMD sh -c 'python -m openhands --http-server --host 0.0.0.0 --port ${PORT:-3001}'

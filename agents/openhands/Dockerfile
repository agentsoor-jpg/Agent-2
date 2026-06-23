# agents/openhands/Dockerfile (recommended for Render)
FROM python:3.11-slim

ARG OPENHANDS_REPO=https://github.com/All-Hands-AI/OpenHands.git
ARG OPENHANDS_REF=main

ENV PYTHONUNBUFFERED=1 \
    PORT=3001

# system deps for building python packages and running curl
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    ca-certificates \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Ensure pip tooling is recent
RUN pip install --upgrade pip setuptools wheel

# Install OpenHands from the repo (editable not needed for runtime)
# You can pin OPENHANDS_REF to a tag if you want reproducible builds.
RUN pip install --no-cache-dir "git+${OPENHANDS_REPO}@${OPENHANDS_REF}#egg=openhands[server]"

# If uvicorn is needed by OpenHands, ensure it's present (safe to include)
RUN pip install --no-cache-dir "uvicorn[standard]"

# Expose default port (Render sets actual PORT env var)
EXPOSE 3001

# Simple HTTP healthcheck (Render also supports its own health checks)
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:${PORT:-3001}/health || exit 1

# Start command: expand PORT at runtime. Use the known OpenHands CLI entry.
# If the package exposes a different module, replace `openhands` accordingly.
CMD sh -c 'python -m openhands --http-server --host 0.0.0.0 --port ${PORT:-3001}'

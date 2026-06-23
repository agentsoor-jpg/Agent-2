# ============================================================
# OpenHands Agent - Local Build (Method B)
# ============================================================
# Clones and builds OpenHands from source
# ============================================================

FROM python:3.11-slim

ARG OPENHANDS_REPO=https://github.com/All-Hands-AI/OpenHands
ARG OPENHANDS_BRANCH=main

WORKDIR /app

# Install dependencies
RUN apt-get update && apt-get install -y \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Clone OpenHands
RUN git clone --depth 1 --branch ${OPENHANDS_BRANCH} ${OPENHANDS_REPO} /openhands

WORKDIR /openhands

# Install Python dependencies
RUN pip install --no-cache-dir -e .

EXPOSE 3001

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:3001/health || exit 1

# تشغيل OpenHands بالطريقة الصحيحة
CMD ["python", "-m", "openhands", "--http-server", "--port", "3001"]

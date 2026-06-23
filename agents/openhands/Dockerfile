# ============================================================
# OpenHands Agent - Default (Pull Method)
# ============================================================
# Uses Method A: Pull from official public GitHub Container Registry
# Source: ghcr.io/all-hands-ai/openhands (public)
# ============================================================

FROM ghcr.io/all-hands-ai/openhands:latest

# Expose the agent API port
EXPOSE 3001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:3001/health || exit 1

# Default command - start OpenHands in API mode
CMD ["openhands", "--http-server", "--port", "3001"]

# ============================================================
# OpenHands Agent - Default (Pull Method)
# ============================================================
# This is the DEFAULT Dockerfile used by docker-compose.yml
# Uses Method A: Pull from official public GitHub Container Registry
#
# TO SWITCH METHODS:
#   Method A (Pull): Uses ghcr.io/all-hands-ai/openhands:latest (default)
#   Method B (Local): Use Dockerfile.local instead
#
# Source: ghcr.io/all-hands-ai/openhands (public)
# ============================================================

FROM ghcr.io/all-hands-ai/openhands:latest

# Expose the agent API port
EXPOSE 3001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:3001/health || exit 1

# Default command - start OpenHands in API mode
CMD ["python", "-m", "openhands", "--http-server", "--port", "3001"]

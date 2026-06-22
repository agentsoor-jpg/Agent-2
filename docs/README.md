# Agent Project - Quickstart

This commit adds skeleton components required to run the orchestrator and agents locally.

Environment variables required:
- OPENHANDS_URL - base URL for agent services
- REDIS_URL - Redis connection string (e.g., redis://localhost:6379)
- AGENT_TOKEN - optional bearer token for agent HTTP calls
- DATABASE_URL - Postgres connection string

Run locally with docker-compose:

  docker-compose up --build

Notes:
- The implementations are minimal and intended as safe scaffolding. Replace/extend adapters and services as needed.
- Do not store secrets in plaintext. Use repository secrets on GitHub or Render secrets.

FROM ghcr.io/all-hands-ai/openhands:latest

EXPOSE 3001

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:3001/health || exit 1

# تشغيل خادم HTTP مباشرة
CMD ["uvicorn", "openhands.server:app", "--host", "0.0.0.0", "--port", "3001"]

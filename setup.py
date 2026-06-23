from setuptools import setup, find_packages

setup(
    name="ai-engineering-os",
    version="7.1.0",
    description="Multi-agent orchestration system for AI-driven software engineering",
    packages=find_packages(exclude=["tests*", "frontend*", "node_modules*", "*.git*"]),
    python_requires=">=3.11",
    install_requires=[
        "flask>=3.0",
        "requests>=2.31",
        "httpx>=0.27",
        "redis>=5.0",
        "loguru>=0.7",
        "tenacity>=8.2",
        "sqlalchemy>=2.0",
        "pydantic>=2.6",
        "pyyaml>=6.0",
    ],
    extras_require={
        "dev": ["pytest>=8.0", "pytest-asyncio>=0.23"],
        "docker": ["docker>=7.0"],
        "vector": ["chromadb>=0.5"],
        "postgres": ["psycopg2-binary>=2.9"],
    },
    entry_points={
        "console_scripts": [
            "aios-orchestrator=orchestrator.app:main",
        ],
    },
)

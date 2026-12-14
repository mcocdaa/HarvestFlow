# HarvestFlow Backend

FastAPI + SQLite backend powered by `pydantic-settings`, `AppContainer` dependency injection, and typed plugin protocols.

## Directory Layout

```text
backend/
├── api/
│   ├── __init__.py           # Explicit API version router mounting
│   └── v1/                   # FastAPI routers (collector, curator, exporter, plugins, reviewer, session)
├── core/
│   ├── settings.py           # Typed pydantic-settings configuration + CLI parser
│   ├── container.py          # AppContainer owning isolated service lifecycles
│   ├── dependencies.py       # FastAPI Depends providers reading app.state.container
│   ├── protocols.py          # Typed plugin protocols & PluginRegistry
│   ├── plugin_manager.py     # Plugin discovery, loading, and atomic plugins.yaml updates
│   ├── database_manager.py   # Single SQLite data access layer (WAL 1-writer + 4-8-reader pool)
│   ├── db.py                 # DatabasePool & Keyset cursor helpers
│   ├── secrets_manager.py    # Local + pluggable external secrets provider with TTL cache
│   ├── auth.py               # Optional Bearer API key validation
│   ├── constants.py          # SessionStatus, ExportFormat, MIN_SCORE/MAX_SCORE
│   └── parsers.py            # Multi-format session parsers (JSON, OpenAI, ShareGPT, Alpaca)
├── managers/                 # Business logic (Session, Collector, Curator, Reviewer, Exporter)
├── tests/                    # Unit, API, plugin, contract, and architecture-guard tests
├── main.py                   # create_app() factory and uvicorn CLI entrypoint
├── pyproject.toml            # uv project manifest
└── uv.lock                   # Reproducible dependency lockfile
```

## Development Commands

```bash
cd backend
uv sync
uv run ruff check . ../plugins
uv run pytest -q
```

To run the backend locally with `.env` and `plugins/` resolved from the repository root:

```bash
cd ..
./scripts/start.sh local backend
```

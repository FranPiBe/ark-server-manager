# Development

## Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Layout

- Source: `src/ark_server_manager/`
- Tests: `tests/` (`pytest`, `pythonpath = src` in `pyproject.toml`)

## Quality gates

```bash
ruff check src tests
black src tests
mypy src
pytest
```

## Configuration in tests

Prefer `AppSettings.model_validate({...})` with explicit dicts to avoid coupling tests to developer `.env` files.

## Adding a command

1. Implement or extend a **service** or **core** function.
2. Wire **Typer** in `cli/main.py`.
3. Document in `README.md` if user-facing.
4. Add **tests** (CLI via `CliRunner`, services with tmp paths).

RCON protocol helpers live under `infra/rcon/`; see `tests/test_source_rcon.py` for packet/auth/execute coverage.

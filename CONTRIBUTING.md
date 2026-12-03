# Contributing

Thanks for helping. repolight is intentionally small: Python standard library only, one HTML page, no build step.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install --require-hashes -r requirements-dev.lock
pip install --no-deps -e .
pytest && ruff check .
```

## Dependencies are pinned

There are no runtime dependencies. Everything else is exact: dev tools in `requirements-dev.lock` (hashes included),
the build backend in `pyproject.toml`, and the GitHub Actions by commit SHA. To refresh the lock after changing
`[project.optional-dependencies]`:

```bash
uv pip compile pyproject.toml --extra dev --universal --python-version 3.10 --generate-hashes -o requirements-dev.lock
```

## Ground rules

- **No runtime dependencies.** If a change needs one, open an issue first.
- **Read-only by default.** The explorer must never write to the repository it shows. The only exception is
  `.repolight/map.json`, and only from `repolight init`.
- **Security changes need a test.** Anything touching `safety.py`, `server.py` path handling or Host/Origin checks
  gets a test in `tests/test_safety.py` or `tests/test_server.py`.
- **Keep keys out of everything.** Never print, log or return an API key, even in error paths.
- **English is the default language** of the UI, CLI and docs. Spanish is the second language (`README.es.md`, `--lang es`).

## Commits and pull requests

- Small, atomic commits with a short imperative subject (`fix: …`, `feat: …`, `docs: …`, `test: …`, `chore: …`).
- One logical change per pull request, with tests and a line in `CHANGELOG.md` under *Unreleased*.
- CI runs `ruff` and `pytest` on Python 3.10 to 3.13.

## Adding a provider

A provider is one entry in `PROVIDERS` in `src/repolight/providers.py`. If it speaks the OpenAI chat-completions
protocol, no other code is needed. Add it to the README key table and to `tests/test_config_providers.py`.

## Improving category detection

Roles live in the `ROLES` table in `src/repolight/mapping.py`. Add tokens or a new row, plus a case in
`tests/test_mapping.py` that shows the layout you are fixing.

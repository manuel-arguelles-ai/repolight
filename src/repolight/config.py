"""Load API keys from the process environment and from a user-level env file (never from the analysed repository)."""

from __future__ import annotations

import os
from pathlib import Path


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    if not base and os.name == "nt":
        base = os.environ.get("APPDATA")  # %APPDATA%/repolight/env on Windows
    return (Path(base) if base else Path.home() / ".config") / "repolight"


def env_file() -> Path:
    return config_dir() / "env"


def parse_env(text: str) -> dict[str, str]:
    """Parse `KEY=value` lines. Comments, blank lines, `export ` and simple quotes are accepted."""
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def load_env(environ: dict[str, str] | None = None) -> dict[str, str]:
    """Environment variables win over the env file."""
    environ = dict(os.environ if environ is None else environ)
    path = env_file()
    merged: dict[str, str] = {}
    try:
        if path.is_file():
            merged.update(parse_env(path.read_text(encoding="utf-8")))
    except OSError:
        pass
    merged.update({k: v for k, v in environ.items() if v})
    return merged

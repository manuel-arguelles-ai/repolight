"""Decide which files must never be listed, served or sent to a model."""

from __future__ import annotations

import fnmatch
import re

# Directories that are never walked when the project is not a git repository.
EXCLUDED_DIRS = frozenset({
    ".git", "node_modules", ".next", ".nuxt", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", "dist", "build", "target", "coverage", ".turbo", ".cache", ".gradle", ".idea", ".vscode",
    "test-results", "playwright-report", "mlruns", ".terraform", ".tox", ".eggs",
})

# File-name patterns that look like credentials. They are hidden from the tree, never served, never sent to a model.
SECRET_PATTERNS = (
    ".env", ".env.*", "*.local.json", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore", "*.jks",
    "id_rsa*", "id_ed25519*", "*secret*", "*credentials*", "*.tfstate", "*.tfstate.*", "*.tfvars",
    ".npmrc", ".pypirc", ".netrc", "service-account*.json", "*key.js",
)
# Templates that are meant to be committed and read.
ALLOWED = frozenset({".env.example", ".env.sample", ".env.template"})

# "secretary" / "secretaría" are ordinary words, not credentials.
_FALSE_FRIEND = re.compile(r"secretar(y|ies|i[ao]s?)")

MAX_FILE_BYTES = 600_000


def is_secret(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    if name in ALLOWED:
        return False
    lowered = _FALSE_FRIEND.sub("", name.lower())
    return any(fnmatch.fnmatch(lowered, pattern) for pattern in SECRET_PATTERNS)

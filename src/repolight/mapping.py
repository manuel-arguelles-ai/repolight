"""Categories: a business-level map of a repository (e.g. "Chat & agent", "Ingestion & RAG", "Portal").

`detect` proposes categories from the layout alone (no model, no network). `refine` optionally asks a model to
rename and merge them. The result lives in `<repo>/.repolight/map.json`, a plain file you can edit by hand.
"""

from __future__ import annotations

import fnmatch
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

MAP_PATH = Path(".repolight") / "map.json"
SCHEMA_VERSION = 1
MAX_CATEGORIES = 10
MIN_FILES = 2

# Directories whose children are the real units (monorepo layouts).
CONTAINERS = frozenset({"apps", "services", "packages", "libs", "modules", "plugins", "crates", "cmd", "internal",
                        "pkg", "features", "domains", "workspaces", "projects", "components"})
# Directories that wrap a single source tree: `src/`, `lib/`, `app/`.
WRAPPERS = frozenset({"src", "lib", "source"})
DOT_DIRS = frozenset({".github", ".circleci", ".gitlab", ".tours", ".devcontainer"})

# (name tokens) -> (label, icon, description). The first row with a token in the directory name wins.
ROLES: tuple[tuple[frozenset[str], str, str, str], ...] = (
    (frozenset({"test", "tests", "e2e", "spec", "specs", "__tests__", "eval", "evals", "qa", "benchmarks", "bench"}),
     "Tests & evals", "🧪", "Automated tests, evaluations and benchmarks."),
    (frozenset({"docs", "doc", "documentation", "adr", "wiki", "guides", "tours", ".tours"}),
     "Docs", "📚", "Documentation, decisions and guides."),
    (frozenset({"infra", "infrastructure", "deploy", "deployment", "terraform", "k8s", "kubernetes", "helm", "ops",
                "docker", "ci", ".github", ".circleci", ".gitlab", ".devcontainer", "cdk", "bicep", "pulumi"}),
     "Infra & CI", "🏗️", "Infrastructure as code, deployment and CI/CD."),
    (frozenset({"db", "database", "migrations", "schema", "schemas", "sql", "prisma", "models", "dbt", "warehouse"}),
     "Database", "🗄️", "Schema, migrations and data access."),
    (frozenset({"agent", "agents", "llm", "ai", "chat", "prompts", "assistant", "copilot", "mcp"}),
     "Chat & agents", "🤖", "LLM agents, prompts and chat."),
    (frozenset({"ingest", "ingestion", "etl", "elt", "pipeline", "pipelines", "dags", "airflow", "jobs", "workers",
                "worker", "streaming"}),
     "Ingestion & pipelines", "📥", "Data ingestion, jobs and pipelines."),
    (frozenset({"rag", "search", "retrieval", "embeddings", "index", "indexer", "vector"}),
     "Search & retrieval", "🔎", "Search, retrieval and embeddings."),
    (frozenset({"auth", "authn", "authz", "login", "session", "iam", "security", "permissions", "rbac"}),
     "Auth & security", "🔐", "Authentication, authorization and security."),
    (frozenset({"web", "ui", "frontend", "client", "portal", "pages", "views", "site", "public", "static",
                "dashboard", "app", "components", "mobile", "ios", "android"}),
     "Frontend", "🖥️", "User interface and client application."),
    (frozenset({"api", "server", "backend", "routes", "controllers", "handlers", "gateway", "graphql", "rest"}),
     "API & backend", "🔌", "HTTP API and backend services."),
    (frozenset({"contracts", "types", "proto", "protos", "shared", "common", "core", "interfaces", "dto"}),
     "Contracts & shared", "📜", "Shared types, contracts and core utilities."),
    (frozenset({"scripts", "tools", "tooling", "bin", "cli", "utils", "tasks", "makefiles"}),
     "Scripts & tooling", "🛠️", "Scripts, CLI and developer tooling."),
    (frozenset({"config", "configs", "configuration", "settings", "env"}),
     "Config", "⚙️", "Configuration."),
    (frozenset({"data", "datasets", "fixtures", "seeds", "samples", "notebooks", "analysis"}),
     "Data & notebooks", "📊", "Datasets, fixtures and notebooks."),
)


@dataclass
class Category:
    id: str
    name: str
    icon: str
    description: str
    paths: list[str]

    def to_json(self) -> dict:
        return {"id": self.id, "name": self.name, "icon": self.icon, "description": self.description, "paths": self.paths}


# -- matching ---------------------------------------------------------------------------------------------------------
def pattern_matches(path: str, pattern: str) -> bool:
    """`dir/**` and `dir` match everything under `dir`; other patterns are `fnmatch` globs on the whole path."""
    pattern = pattern.strip().removeprefix("./")
    if pattern.endswith("/**"):
        pattern = pattern[:-3]
    if not pattern:
        return False
    if any(c in pattern for c in "*?["):
        return fnmatch.fnmatchcase(path, pattern)
    return path == pattern or path.startswith(pattern + "/")


def assign(files: list[str], categories: list[Category]) -> list[int]:
    """For each file, the index of the category with the most specific (longest) matching pattern, or -1."""
    result = []
    for path in files:
        best, best_len = -1, -1
        for i, cat in enumerate(categories):
            for pattern in cat.paths:
                if pattern_matches(path, pattern) and len(pattern) > best_len:
                    best, best_len = i, len(pattern)
        result.append(best)
    return result


# -- detection --------------------------------------------------------------------------------------------------------
def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "category"


ACRONYMS = frozenset({"api", "lms", "rag", "ui", "db", "ci", "cli", "etl", "sql", "mcp", "ai", "sdk", "ml", "llm", "ocr"})


def _title(name: str) -> str:
    words = [w for w in re.split(r"[-_.\s]+", name) if w]
    return " ".join(w.upper() if w.lower() in ACRONYMS else w.capitalize() for w in words) or name


def _role(name: str) -> tuple[str, str, str] | None:
    tokens = set(re.split(r"[-_.\s]+", name.lower())) | {name.lower()}
    for names, label, icon, description in ROLES:
        if tokens & names:
            return label, icon, description
    return None


def _children(files: list[str], prefix: str) -> dict[str, int]:
    """Immediate subdirectories of `prefix` with the number of files below each."""
    counts: dict[str, int] = {}
    cut = len(prefix) + 1 if prefix else 0
    for path in files:
        if prefix and not path.startswith(prefix + "/"):
            continue
        rest = path[cut:]
        if "/" in rest:
            head = rest.split("/", 1)[0]
            counts[head] = counts.get(head, 0) + 1
    return counts


def _units(files: list[str]) -> list[tuple[str, int]]:
    """Candidate units as (path prefix, file count), expanding monorepo containers and `src/` wrappers."""
    units: list[tuple[str, int]] = []

    def visit(prefix: str, depth: int) -> None:
        for child, count in sorted(_children(files, prefix).items()):
            path = f"{prefix}/{child}" if prefix else child
            if child.startswith(".") and child not in DOT_DIRS:
                continue
            expandable = depth < 2 and (child in CONTAINERS or (child in WRAPPERS and not prefix))
            if expandable and _children(files, path):
                visit(path, depth + 1)
            else:
                units.append((path, count))

    visit("", 0)
    # `src/<package>/` is a wrapper around one package: look inside it when it is the only child.
    expanded: list[tuple[str, int]] = []
    for path, count in units:
        parts = path.split("/")
        only_child = len(parts) == 2 and parts[0] in WRAPPERS and sum(1 for p, _ in units if p.startswith(parts[0] + "/")) == 1
        inner = _children(files, path) if only_child else {}
        # Look inside only when the package really splits into several parts; a flat package stays one unit.
        if sum(1 for n in inner.values() if n >= MIN_FILES) < 2:
            inner = {}
        if inner:
            expanded.extend((f"{path}/{c}", n) for c, n in sorted(inner.items()))
        else:
            expanded.append((path, count))
    return expanded


def _readme_summary(root: Path | None, directory: str) -> str:
    if root is None:
        return ""
    for name in ("README.md", "README.rst", "README.txt", "README"):
        candidate = root / directory / name
        try:
            if candidate.is_file():
                for line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                    text = line.strip()
                    if text and not text.startswith(("#", "!", "[", "<", "=", "-", "```")):
                        return re.sub(r"[*_`]", "", text)[:140]
        except OSError:
            pass
    return ""


def detect(files: list[str], root: Path | None = None) -> list[Category]:
    """Propose categories from the directory layout. Deterministic, offline, no model."""
    merged: dict[str, Category] = {}
    sizes: dict[str, int] = {}
    for path, count in _units(files):
        if count < MIN_FILES:
            continue
        leaf = path.rsplit("/", 1)[-1]
        role = _role(leaf)
        if role:
            label, icon, description = role
        else:
            label, icon, description = _title(leaf), "📦", ""
        key = _slug(label)
        category = merged.get(key)
        if category is None:
            category = merged[key] = Category(key, label, icon, description, [])
        category.paths.append(f"{path}/**")
        sizes[key] = sizes.get(key, 0) + count
        if not role or not category.description:
            summary = _readme_summary(root, path)
            if summary and (not category.description or not role):
                category.description = summary
    ranked = sorted(merged.values(), key=lambda c: -sizes[c.id])[:MAX_CATEGORIES]
    for category in ranked:
        if not category.description:
            category.description = f"{sizes[category.id]} files under {', '.join(p[:-3] for p in category.paths[:3])}"
    # Present in a stable, readable order: by size.
    return ranked


# -- optional model refinement ----------------------------------------------------------------------------------------
REFINE_SYSTEM = (
    "You organise source repositories into 4 to 8 business-level categories that a newcomer would use to find their way "
    "(for example 'Chat & agent', 'Ingestion & RAG', 'Portal'). Answer with JSON only, no prose, in this exact shape: "
    '{"categories":[{"name":"...","icon":"<one emoji>","description":"<one short sentence>","paths":["dir/**"]}]}. '
    "Rules: every path must be a directory prefix such as `services/api/**` or a glob that exists in the file list; "
    "never invent paths; names are short (max 3 words) and describe responsibility, not folder names; every top-level "
    "area with real code should belong to one category; write names and descriptions in English."
)


def build_refine_prompt(files: list[str], proposal: list[Category], root: Path | None, budget: int = 12_000) -> str:
    tree = "\n".join(files)
    if len(tree) > budget:
        tree = tree[:budget] + "\n… (truncated)"
    readmes = []
    if root is not None:
        for name in ("README.md", "README.rst"):
            try:
                readmes.append((root / name).read_text(encoding="utf-8", errors="replace")[:2500])
                break
            except OSError:
                continue
    draft = json.dumps({"categories": [c.to_json() for c in proposal]}, ensure_ascii=False)
    return (f"## File list\n{tree}\n\n## README (start)\n{''.join(readmes) or '(none)'}\n\n"
            f"## Draft categories from directory layout\n{draft}\n\nImprove the draft: rename for clarity, merge or split where it "
            f"helps, keep paths real.")


def parse_refined(text: str, files: list[str]) -> list[Category] | None:
    """Validate a model answer. Returns None when it is unusable so the caller can keep the heuristic proposal."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        raw = json.loads(match.group(0)).get("categories")
    except (json.JSONDecodeError, AttributeError):
        return None
    if not isinstance(raw, list):
        return None
    out: list[Category] = []
    used: set[str] = set()
    for item in raw[:MAX_CATEGORIES]:
        if not isinstance(item, dict) or not str(item.get("name") or "").strip():
            continue
        paths = [p for p in (item.get("paths") or []) if isinstance(p, str) and any(pattern_matches(f, p) for f in files)]
        if not paths:
            continue
        name = str(item["name"]).strip()[:40]
        cid = _slug(name)
        if cid in used:
            continue
        used.add(cid)
        icon = str(item.get("icon") or "").strip()
        icon = icon if 0 < len(icon) <= 4 else "📦"
        out.append(Category(cid, name, icon, str(item.get("description") or "").strip()[:160], paths))
    return out or None


def refine(files: list[str], proposal: list[Category], root: Path | None, ask: Callable[[str, str], str]) -> list[Category]:
    """`ask(system, prompt)` returns the model's text. Any failure falls back to the heuristic proposal."""
    try:
        answer = ask(REFINE_SYSTEM, build_refine_prompt(files, proposal, root))
    except Exception:  # network, quota, bad key: the offline proposal is still useful
        return proposal
    return parse_refined(answer, files) or proposal


# -- persistence ------------------------------------------------------------------------------------------------------
def load(root: Path) -> list[Category]:
    try:
        data = json.loads((root / MAP_PATH).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    out = []
    for item in data.get("categories", []) if isinstance(data, dict) else []:
        if isinstance(item, dict) and item.get("name") and isinstance(item.get("paths"), list):
            out.append(Category(str(item.get("id") or _slug(str(item["name"]))), str(item["name"]), str(item.get("icon") or "📦"),
                                str(item.get("description") or ""), [str(p) for p in item["paths"]]))
    return out


def save(root: Path, categories: list[Category]) -> Path:
    target = root / MAP_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": SCHEMA_VERSION, "categories": [c.to_json() for c in categories]}
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target

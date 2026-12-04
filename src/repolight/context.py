"""Build the prompt context sent with every question."""

from __future__ import annotations

import re

from .mapping import Category, assign
from .providers import Provider
from .repo import Repo
from .safety import MAX_FILE_BYTES
from .tours import Tours

STOPWORDS = frozenset(
    ["the", "a", "an", "of", "to", "in", "is", "it", "what", "how", "where", "which", "why", "does", "do", "this", "that", "these", "those", "for", "with", "from", "and", "or", "not", "are", "was", "be", "file", "code", "el", "la", "los", "las", "un", "una", "de", "del", "que", "como", "donde", "cual", "por", "para", "con", "es", "esto", "este", "esta", "archivo", "codigo"])

LANGUAGES = {
    "en": "Answer in English.",
    "es": "Answer in neutral Spanish (use «tú», never «vos»).",
    "auto": "Answer in the language of the user's question.",
}

SYSTEM = """You are repolight, an assistant that explains the code of a repository to the person who is reading it.
Be direct and concrete.
Rules:
- Rely on the context provided (file tree, open file, files named in the conversation, files imported by the open file, selected fragment, search matches). If you need a file that is not in the context, name its full path: it will be included in the next turn.
- Always cite locations as `path/to/file.ext:line` (no prefixes) so they can be opened with a click.
- Explain the why as well as the what: design decisions, risks, alternatives. Do not invent functions or files.
- Use short code blocks only when they add something.
- If a guided tour is active, answer within that step and connect it with the previous and next steps.
- If a category is active, favour files that belong to it and say when the answer leaves it.
"""


# Answer styles chosen with the «Short answer» switch of the chat panel. Only these keys are accepted.
STYLES = {
    "full": "",
    "concise": """Answer style: SHORT.
- Start with the direct answer in one or two plain sentences, then at most three short bullets if they really help.
- Use everyday words; if a technical term is unavoidable, explain it in a few words.
- Keep the `path/to/file.ext:line` citations, but no code blocks longer than three lines and no alternatives or side notes unless they change the answer.
- Stay under about 120 words.""",
}


def system_prompt(lang: str, style: str | None) -> str:
    """Base rules + language + (optional) answer style. Unknown styles fall back to the full answer."""
    extra = STYLES.get(style if isinstance(style, str) else "full", "") or ""
    return SYSTEM + "\n" + LANGUAGES.get(lang, LANGUAGES["en"]) + ("\n\n" + extra if extra else "")

def keywords(text: str, limit: int = 4) -> list[str]:
    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_\-.]{2,}", text)
    ranked = sorted(tokens, key=lambda t: (-(any(c.isupper() for c in t[1:]) or "_" in t or "." in t), -len(t)))
    seen: set[str] = set()
    out = []
    for token in ranked:
        low = token.lower()
        if low in STOPWORDS or low in seen:
            continue
        seen.add(low)
        out.append(token)
    return out[:limit]


def tour_context(tours: Tours | None, request) -> str | None:
    """The browser sends only `{id, step}`; the text of the step is always read on the server."""
    if not tours or not isinstance(request, dict):
        return None
    tour = tours.get(str(request.get("id") or ""))
    try:
        n = int(request.get("step") or 0)
    except (TypeError, ValueError):
        return None
    if not tour or not 1 <= n <= len(tour["steps"]):
        return None
    step = tour["steps"][n - 1]
    where = "(no file)"
    if step["file"]:
        where = f"{step['file']}:{step['from']}"
        if step["to"] and step["to"] != step["from"]:
            where += f"-{step['to']}"
    index = "\n".join(f"{'→' if s['n'] == n else ' '} {s['n']}. {s['title']} ({s['file'] or 'text'})" for s in tour["steps"])
    return (f"## Active tour: «{tour['title']}» · step {n} of {len(tour['steps'])}\n"
            f"The user is following this guided tour and is on this step. If the question is ambiguous (\"this\", \"this step\", \"why like that\"), "
            f"it refers to this step.\n### Step {n}: {step['title']}\nLocation: {where}\n{step['description'][:3000]}\n"
            f"### Steps of the tour\n{index[:2500]}")


MAX_RELATED = 4  # extra files besides the open one (named in the conversation first, then imports)
IMPORT_RE = re.compile(r"""(?:from\s+|import\s*\(?\s*|require\(\s*)["'](\.{1,2}/[^"']+)["']""")


def mentioned_files(text: str, files: list[str]) -> list[str]:
    """Repository files named in a text, by full path (`src/tipos.ts`) or by a unique file name (`tipos.ts`)."""
    known = set(files)
    by_name: dict[str, list[str]] = {}
    for f in files:
        by_name.setdefault(f.rsplit("/", 1)[-1], []).append(f)
    out: list[str] = []
    for token in re.findall(r"[\w@.\-/]+\.[A-Za-z0-9]+", text):
        token = token.strip("./`'\"").removeprefix("./")
        hit = token if token in known else (by_name[token][0] if "/" not in token and len(by_name.get(token, [])) == 1 else None)
        if hit and hit not in out:
            out.append(hit)
    return out


def imported_files(path: str, text: str, files: list[str]) -> list[str]:
    """Files of the repository that the open file imports with a relative path (TS/JS `./x.js` resolves to `x.ts`)."""
    known = set(files)
    base = path.rsplit("/", 1)[0] if "/" in path else ""
    out: list[str] = []
    for spec in IMPORT_RE.findall(text):
        parts = [p for p in (base.split("/") if base else [])]
        for piece in spec.split("/"):
            if piece == "..":
                parts = parts[:-1]
            elif piece not in (".", ""):
                parts.append(piece)
        stem = "/".join(parts)
        root = re.sub(r"\.(m?js|cjs|jsx)$", "", stem)
        for cand in (stem, root + ".ts", root + ".tsx", root + ".js", root + ".mjs", root + "/index.ts", root + "/index.js"):
            if cand in known and cand != path and cand not in out:
                out.append(cand)
                break
    return out


def build(repo: Repo, provider: Provider, categories: list[Category], path: str | None, selection: str | None,
          question: str, tour: str | None = None, category_id: str | None = None, recent: str = "") -> str:
    parts = []
    info = repo.info()
    head = f"Repository: {info['name']}"
    if repo.is_git:
        head += f" (branch {info.get('branch')}, {info.get('commits')} commits; last: {info.get('last')})"
    parts.append(head)
    if categories:
        parts.append("## Categories of this repository\n" + "\n".join(
            f"- {c.icon} {c.name}: {c.description} [{', '.join(c.paths)}]" for c in categories))
    active = next((c for c in categories if c.id == category_id), None)
    if active:
        parts.append(f"## Active category: {active.name}\nThe user is focusing on this category.")
    if tour:
        parts.append(tour)

    files = repo.files()
    if active:  # put the active category's files first so a truncated tree keeps them
        flags = assign(files, categories)
        index = categories.index(active)
        files = [f for f, c in zip(files, flags, strict=False) if c == index] + [f for f, c in zip(files, flags, strict=False) if c != index]
    tree = "\n".join(files)
    if len(tree) > provider.tree_budget:
        tree = tree[: provider.tree_budget] + "\n… (tree truncated)"
    parts.append("## Repository files\n" + tree)

    if path:
        target = repo.resolve(path)
        if target and target.stat().st_size <= MAX_FILE_BYTES:
            try:
                text = target.read_text(encoding="utf-8")
                numbered = "\n".join(f"{i + 1:>4}| {line}" for i, line in enumerate(text.splitlines()))
                if len(numbered) > provider.file_budget:
                    numbered = numbered[: provider.file_budget] + "\n… (file truncated)"
                parts.append(f"## Open file: {path}\n```\n{numbered}\n```")
            except UnicodeDecodeError:
                parts.append(f"## Open file: {path} (binary)")
    # Other files the assistant needs: the ones named in the question or in the last messages, then the open file's imports.
    # Only files that the repository lists (never ignored or secret files), each one with a smaller budget.
    listed = repo.files()
    named = [f for f in mentioned_files(question + "\n" + recent, listed) if f != path]
    imports: list[str] = []
    if path and (target := repo.resolve(path)) and target.stat().st_size <= MAX_FILE_BYTES:
        try:
            imports = [f for f in imported_files(path, target.read_text(encoding="utf-8"), listed) if f not in named]
        except UnicodeDecodeError:
            imports = []
    budget = max(2000, provider.file_budget // 3)
    for label, rel in [("Referenced file", f) for f in named] + [("Imported by the open file", f) for f in imports]:
        if (named + imports).index(rel) >= MAX_RELATED:
            break
        target = repo.resolve(rel)
        if not target or target.stat().st_size > MAX_FILE_BYTES:
            continue
        try:
            body = "\n".join(f"{i + 1:>4}| {line}" for i, line in enumerate(target.read_text(encoding="utf-8").splitlines()))
        except UnicodeDecodeError:
            continue
        if len(body) > budget:
            body = body[:budget] + "\n… (file truncated)"
        parts.append(f"## {label}: {rel}\n```\n{body}\n```")

    if selection:
        parts.append(f"## Fragment selected by the user\n```\n{selection[:4000]}\n```")

    hits: list[str] = []
    for word in keywords(question + " " + (selection or "")):
        for hit in repo.search(word, limit=6):
            if hit["path"] != path:
                hits.append(f"{hit['path']}:{hit['line']}: {hit['text'].strip()}")
    if hits:
        parts.append("## Matches in other files (git grep for words in the question)\n" + "\n".join(dict.fromkeys(hits))[:4000])
    return "\n\n".join(parts)

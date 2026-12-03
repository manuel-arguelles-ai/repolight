"""Guided walkthroughs in CodeTour format (`.tour` JSON), so the same files work in VS Code with the CodeTour extension."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .repo import Repo

_ID = re.compile(r"[A-Za-z0-9._\-]+")


class Tours:
    """Tours are read from `<repo>/.tours` and optionally from an extra directory.

    The id coming from the browser is only looked up in the listing; a path is never built from it.
    """

    def __init__(self, repo: Repo, extra: Path | None = None):
        self.repo = repo
        # The extra directory goes first, so drafts can be viewed against a clean checkout.
        self.dirs = [d for d in (extra, repo.root / ".tours") if d and d.is_dir()]

    def _files(self) -> dict[str, Path]:
        seen: dict[str, Path] = {}
        for directory in self.dirs:
            for f in sorted(directory.glob("*.tour")):
                if f.is_file() and _ID.fullmatch(f.stem):
                    seen.setdefault(f.stem, f)
        return seen

    @staticmethod
    def _read(f: Path) -> dict | None:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) and isinstance(data.get("steps"), list) else None

    def list(self) -> list[dict]:
        out = []
        for tour_id, f in self._files().items():
            data = self._read(f)
            if data:
                out.append({"id": tour_id, "title": data.get("title") or tour_id,
                            "description": data.get("description") or "", "steps": len(data["steps"])})
        return sorted(out, key=lambda t: t["title"])

    def _step(self, n: int, raw: dict) -> dict:
        step = {"n": n, "title": str(raw.get("title") or f"Step {n}"), "description": str(raw.get("description") or ""),
                "file": None, "from": None, "to": None, "broken": False, "reason": None}
        file = raw.get("file")
        if not file:
            return step  # a text-only (or directory) step: nothing to open
        file = str(file).replace("\\", "/")
        file = file[2:] if file.startswith("./") else file
        step["file"] = file
        selection = raw.get("selection") if isinstance(raw.get("selection"), dict) else {}
        sel_start = selection.get("start", {}).get("line")
        sel_end = selection.get("end", {}).get("line")
        line = raw.get("line") or sel_start
        target = self.repo.resolve(file)
        if not target:
            return {**step, "broken": True, "reason": "the file does not exist in the repository"}
        try:
            lines = target.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            return {**step, "broken": True, "reason": "the file cannot be read as text"}
        total = max(len(lines), 1)

        def clamp(value: int) -> int:
            return max(1, min(int(value), total))

        if raw.get("pattern"):
            try:
                rx = re.compile(str(raw["pattern"]))
                found = next((i for i, text in enumerate(lines, 1) if rx.search(text)), None)
            except re.error:
                found, step["reason"] = None, "the pattern is not a valid regular expression"
            if found is None:
                step["broken"] = True
                step["reason"] = step["reason"] or "the pattern no longer appears in the file"
            else:
                # With a pattern the matched line wins and the selection range shifts with it.
                delta = found - (line or found)
                start = sel_start + delta if sel_start else found
                end = sel_end + delta if sel_end else start
                step["from"], step["to"] = clamp(start), clamp(max(end, start))
                return step
        if line:
            start, end = (sel_start, sel_end) if sel_start else (line, line)
            step["from"], step["to"] = clamp(start), clamp(end or start)
            if int(line) > len(lines) and not step["broken"]:
                step["broken"], step["reason"] = True, "the saved line is past the end of the file"
        return step

    def get(self, tour_id: str) -> dict | None:
        f = self._files().get(tour_id)
        data = self._read(f) if f else None
        if not data:
            return None
        steps = [self._step(i, s if isinstance(s, dict) else {}) for i, s in enumerate(data["steps"], 1)]
        return {"id": tour_id, "title": data.get("title") or tour_id, "description": data.get("description") or "",
                "steps": steps, "broken": sum(1 for s in steps if s["broken"])}

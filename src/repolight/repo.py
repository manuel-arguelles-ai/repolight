"""Read-only view of a local repository: file list, history, search, safe path resolution."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from .safety import EXCLUDED_DIRS, is_secret


class Repo:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.is_git = (self.root / ".git").exists()

    # -- git helpers -----------------------------------------------------------------------------
    def git(self, *args: str, timeout: int = 15) -> str:
        try:
            done = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=timeout)
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return done.stdout if done.returncode == 0 else ""

    # -- files -----------------------------------------------------------------------------------
    def files(self) -> list[str]:
        """Tracked and untracked-but-not-ignored files (git), or a filtered walk when there is no git."""
        if self.is_git:
            found = self.git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
        else:
            found = []
            for base, dirs, names in os.walk(self.root):
                dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
                found.extend(Path(base, n).relative_to(self.root).as_posix() for n in names)
        return sorted(
            p for p in found
            if p and not is_secret(p) and not any(part in EXCLUDED_DIRS for part in p.split("/")[:-1])
            and (self.root / p).is_file()
        )

    def resolve(self, path: str) -> Path | None:
        """Absolute path of a repo file, or None when it is missing, outside the repo or looks like a secret."""
        path = path.strip("/")
        if not path or is_secret(path):
            return None
        target = (self.root / path).resolve()
        if self.root not in target.parents or not target.is_file():
            return None
        return target

    # -- metadata --------------------------------------------------------------------------------
    def info(self) -> dict:
        data: dict = {"name": self.root.name, "git": self.is_git}
        if self.is_git:
            data["branch"] = self.git("rev-parse", "--abbrev-ref", "HEAD").strip()
            data["commits"] = self.git("rev-list", "--count", "HEAD").strip()
            data["last"] = self.git("log", "-1", "--format=%h · %s · %ar").strip()
            # Never leak credentials embedded in a remote URL.
            data["remote"] = re.sub(r"https://[^@/]+@", "https://", self.git("remote", "get-url", "origin").strip())
        return data

    def activity(self) -> dict[str, int]:
        """Number of commits that touched each directory (shows what has real history versus placeholders)."""
        if not self.is_git:
            return {}
        seen: dict[str, set[str]] = {}
        current = None
        for line in self.git("log", "--name-only", "--format=@%h", timeout=30).splitlines():
            if line.startswith("@"):
                current = line[1:]
            elif line.strip() and current:
                parts = line.strip().split("/")[:-1]
                for i in range(1, len(parts) + 1):
                    seen.setdefault("/".join(parts[:i]), set()).add(current)
        return {directory: len(commits) for directory, commits in seen.items()}

    def log(self, path: str, limit: int = 8) -> list[dict]:
        if not self.is_git:
            return []
        out = self.git("log", f"-{limit}", "--format=%h%x1f%an%x1f%ar%x1f%s", "--", path or ".")
        keys = ("hash", "author", "when", "title")
        return [dict(zip(keys, line.split("\x1f"), strict=False)) for line in out.splitlines() if line]

    # -- search ----------------------------------------------------------------------------------
    def _scan(self, query: str) -> str:
        """Portable fallback for folders without git (no external grep, so it also works on Windows)."""
        needle, lines = query.lower(), []
        for path in self.files():
            target = self.root / path
            try:
                if target.stat().st_size > 600_000:
                    continue
                for number, text in enumerate(target.read_text(encoding="utf-8").splitlines(), 1):
                    if needle in text.lower():
                        lines.append(f"{path}:{number}:{text}")
            except (OSError, UnicodeDecodeError):
                continue
            if len(lines) >= 400:
                break
        return "\n".join(lines)

    def search(self, query: str, limit: int = 150) -> list[dict]:
        if not query.strip():
            return []
        if self.is_git:
            out = self.git("grep", "-n", "-I", "-i", "-F", "--untracked", "-e", query, timeout=20)
        else:
            out = self._scan(query)
        results = []
        for line in out.splitlines():
            m = re.match(r"^(?:\./)?(.+?):(\d+):(.*)$", line)
            if m and not is_secret(m.group(1)):
                results.append({"path": m.group(1), "line": int(m.group(2)), "text": m.group(3)[:240]})
            if len(results) >= limit:
                break
        return results

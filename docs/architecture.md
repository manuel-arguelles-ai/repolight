# Architecture

```text
browser (static/index.html)  ──HTTP──▶  server.py ──▶ repo.py     files, git log, git grep, safe path resolution
                                              │  ├──▶ mapping.py   categories: detect / refine / load / save / assign
                                              │  ├──▶ tours.py     CodeTour files with regex anchors
                                              │  ├──▶ context.py   prompt assembly for one question
                                              │  └──▶ providers.py streaming calls to the model (keys stay here)
cli.py ── serve | init | doctor ── config.py (env + ~/.config/repolight/env)
safety.py ── which files are secrets (used by repo.py and the server)
```

## Design decisions

- **Standard library only.** Installing a developer tool should never be the hard part. HTTP, argparse, JSON and
  `urllib` are enough; the page loads highlight.js, marked and DOMPurify from a CDN.
- **A server, not a static page.** Exploring a repository needs file reads and `git grep`, and keeping the API key
  on the server means it never reaches the browser. The server binds to `127.0.0.1` and checks `Host` and `Origin`.
- **Git as the source of truth for files.** `git ls-files --cached --others --exclude-standard` respects `.gitignore`;
  without git, a filtered directory walk is used.
- **Secrets are filtered once, centrally** (`safety.is_secret`) and applied to listing, serving, search and model context.
- **Categories are data, not code.** The UI knows nothing about any project; it renders what `/api/tree` returns.
  Detection is deterministic and offline; the model is an optional editor of the result, and its output is validated.
- **Tours store a regex.** Line numbers rot; patterns survive edits.

## HTTP API (internal, may change before 1.0)

| Route                      | Returns                                                                 |
| -------------------------- | ----------------------------------------------------------------------- |
| `GET /api/info`            | repo name, branch, commits, last commit, provider and model              |
| `GET /api/tree`            | `files`, `activity`, `categories`, `file_category` (parallel to `files`) |
| `GET /api/file?path=`      | `text`, or `binary` / `large`                                            |
| `GET /raw?path=`           | raw bytes                                                                |
| `GET /api/log?path=`       | recent commits for a path                                                |
| `GET /api/search?q=`       | `git grep` results                                                       |
| `GET /api/tours`, `/api/tour?id=` | tour list and resolved steps                                      |
| `POST /api/ask`            | server-sent events: `context`, `t` (text), `usage`, `error`, `fin`       |

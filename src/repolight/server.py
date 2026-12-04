"""Local HTTP server. It listens on 127.0.0.1 only and keeps the API key on the server."""

from __future__ import annotations

import json
import mimetypes
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import parse_qs, urlparse

from . import context, mapping, providers
from .repo import Repo
from .safety import MAX_FILE_BYTES
from .tours import Tours

MAX_BODY = 200_000


@dataclass
class App:
    repo: Repo
    provider: providers.Provider | None
    key: str | None
    model: str | None
    tours: Tours | None = None
    lang: str = "en"
    categories: list[mapping.Category] = field(default_factory=list)


def allowed_origin(headers) -> bool:
    """Only the page served by this very server may call the API (blocks other sites and DNS rebinding)."""
    host = headers.get("Host", "")
    name, _, port = host.rpartition(":") if ":" in host else (host, "", "")
    if name not in ("127.0.0.1", "localhost"):
        return False
    origin = headers.get("Origin")
    return origin is None or origin == f"http://{host}"


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "repolight"

        def log_message(self, *args):  # keep the terminal quiet
            pass

        def _json(self, data, code: int = 200):
            body = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not allowed_origin(self.headers):
                return self._json({"error": "origin not allowed"}, 403)
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            repo = app.repo
            if url.path == "/":
                page = resources.files("repolight").joinpath("static/index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                return self.wfile.write(page)
            if url.path == "/favicon.ico":
                self.send_response(204)
                return self.end_headers()
            if url.path == "/api/info":
                data = repo.info()
                data.update(provider=app.provider.name if app.provider else None, model=app.model, lang=app.lang)
                return self._json(data)
            if url.path == "/api/tree":
                files = repo.files()
                return self._json({
                    "files": files, "activity": repo.activity(),
                    "categories": [{"id": c.id, "name": c.name, "icon": c.icon, "description": c.description} for c in app.categories],
                    "file_category": mapping.assign(files, app.categories) if app.categories else [],
                })
            if url.path == "/api/tours":
                return self._json({"tours": app.tours.list() if app.tours else []})
            if url.path == "/api/tour":
                tour = app.tours.get(q.get("id", "")) if app.tours else None
                return self._json(tour) if tour else self._json({"error": "tour not found"}, 404)
            if url.path == "/api/log":
                return self._json({"commits": repo.log(q.get("path", ""))})
            if url.path == "/api/search":
                return self._json({"results": repo.search(q.get("q", ""))})
            if url.path in ("/api/file", "/raw"):
                target = repo.resolve(q.get("path", ""))
                if not target:
                    return self._json({"error": "not found"}, 404)
                if url.path == "/raw":
                    body = target.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "application/octet-stream")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    return self.wfile.write(body)
                size = target.stat().st_size
                if size > MAX_FILE_BYTES:
                    return self._json({"path": q["path"], "size": size, "large": True})
                body = target.read_bytes()
                if b"\0" in body[:8000]:
                    return self._json({"path": q["path"], "size": size, "binary": True})
                return self._json({"path": q["path"], "size": size, "text": body.decode("utf-8", "replace")})
            return self._json({"error": "unknown route"}, 404)

        def do_POST(self):
            if not allowed_origin(self.headers):
                return self._json({"error": "origin not allowed"}, 403)
            if urlparse(self.path).path != "/api/ask":
                return self._json({"error": "unknown route"}, 404)
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length > MAX_BODY:
                return self._json({"error": "question too long"}, 413)
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._json({"error": "invalid JSON"}, 400)
            thread = [m for m in data.get("thread", []) if isinstance(m, dict) and m.get("role") in ("user", "assistant")][-12:]
            if not thread or thread[-1]["role"] != "user":
                return self._json({"error": "missing question"}, 400)

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            def emit(obj):
                self.wfile.write(f"data: {json.dumps(obj, ensure_ascii=False)}\n\n".encode())
                self.wfile.flush()

            if not app.provider or app.key is None:
                emit({"error": "No model key found. Set ANTHROPIC_API_KEY, OPENAI_API_KEY, DEEPSEEK_API_KEY, GROQ_API_KEY or "
                               "OPENROUTER_API_KEY (or run a local Ollama with --provider ollama). Run `repolight doctor` for help."})
                return
            try:
                tour = context.tour_context(app.tours, data.get("tour"))
                text = context.build(app.repo, app.provider, app.categories, data.get("path"), data.get("selection"),
                                     str(thread[-1]["content"]), tour, data.get("category"),
                                     recent="\n".join(str(m.get("content", ""))[:4000] for m in thread[-4:-1]))
            except Exception as error:  # never leave the page with an empty answer
                emit({"error": f"Could not prepare the context ({type(error).__name__}: {error})."})
                emit({"fin": True})
                return
            system = context.system_prompt(app.lang, data.get("style")) + "\n\n" + text
            messages = [{"role": m["role"], "content": str(m.get("content", ""))[:8000]} for m in thread]
            emit({"context": {"path": data.get("path"), "chars": len(text), "model": app.model, "tour": bool(tour)}})
            try:
                providers.stream(app.provider, app.key, app.model, system, messages, emit)
            except Exception as error:  # network, quota, bad key
                emit({"error": providers.describe_error(error)})
            emit({"fin": True})

    return Handler


def create(app: App, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))

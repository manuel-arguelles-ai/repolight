"""Model providers. Keys are read on the server from the environment and never reach the browser or any log."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from . import __version__

Emit = Callable[[dict], None]


@dataclass(frozen=True)
class Provider:
    name: str
    api: str                 # "openai" (chat completions compatible) or "anthropic"
    url: str
    key_env: str | None      # None: no key needed (local model)
    default_model: str
    file_budget: int         # characters of the open file sent as context
    tree_budget: int         # characters of the file tree sent as context
    signup: str


PROVIDERS: dict[str, Provider] = {p.name: p for p in (
    Provider("anthropic", "anthropic", "https://api.anthropic.com/v1/messages", "ANTHROPIC_API_KEY",
             "claude-haiku-5-5", 60_000, 16_000, "https://console.anthropic.com/settings/keys"),
    Provider("openai", "openai", "https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY",
             "gpt-4.1-mini", 60_000, 16_000, "https://platform.openai.com/api-keys"),
    Provider("deepseek", "openai", "https://api.deepseek.com/chat/completions", "DEEPSEEK_API_KEY",
             "deepseek-chat", 40_000, 12_000, "https://platform.deepseek.com/api_keys"),
    Provider("groq", "openai", "https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY",
             "openai/gpt-oss-120b", 9_000, 3_000, "https://console.groq.com/keys"),
    Provider("openrouter", "openai", "https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY",
             "openai/gpt-4.1-mini", 40_000, 12_000, "https://openrouter.ai/keys"),
    Provider("ollama", "openai", "http://localhost:11434/v1/chat/completions", None,
             "qwen2.5-coder", 12_000, 4_000, "https://ollama.com/download"),
)}

# Order tried by `--provider auto`. Ollama is never picked automatically: it must be asked for.
AUTO_ORDER = ("anthropic", "openai", "deepseek", "groq", "openrouter")


def get_key(provider: Provider, env: dict[str, str] | None = None) -> str | None:
    env = os.environ if env is None else env
    if provider.key_env is None:
        return ""
    value = (env.get(provider.key_env) or "").strip()
    return value or None


def choose(name: str = "auto", env: dict[str, str] | None = None) -> Provider | None:
    """Resolve `--provider`. Returns None when no key is available (the explorer still works, the assistant does not)."""
    if name == "auto":
        return next((PROVIDERS[n] for n in AUTO_ORDER if get_key(PROVIDERS[n], env)), None)
    provider = PROVIDERS[name]
    return provider if get_key(provider, env) is not None else None


def model_for(provider: Provider, override: str | None = None, env: dict[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    return override or env.get("REPOLIGHT_MODEL") or provider.default_model


def scrub(text: str) -> str:
    """Remove anything that looks like an API key from text that is about to be shown to the user."""
    return re.sub(r"(sk-[A-Za-z0-9_\-]{8,}|gsk_[A-Za-z0-9_\-]{8,}|AIza[A-Za-z0-9_\-]{10,})", "<key>", text)


def _request(provider: Provider, key: str, model: str, system: str, messages: list[dict]) -> urllib.request.Request:
    if provider.api == "anthropic":
        body = {"model": model, "max_tokens": 4096, "system": system, "messages": messages, "stream": True, "temperature": 0.2}
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    else:
        body = {"model": model, "messages": [{"role": "system", "content": system}, *messages], "stream": True, "temperature": 0.2}
        headers = {"Authorization": f"Bearer {key}"} if key else {}
    headers["Content-Type"] = "application/json"
    # Some providers sit behind Cloudflare, which rejects the default "Python-urllib" agent with a 403 (error 1010).
    headers["User-Agent"] = f"repolight/{__version__}"
    return urllib.request.Request(provider.url, data=json.dumps(body).encode(), headers=headers, method="POST")


def _events(response) -> Iterator[dict]:
    for raw in response:
        line = raw.decode("utf-8", "replace").strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            return
        try:
            yield json.loads(payload)
        except json.JSONDecodeError:
            continue


def stream(provider: Provider, key: str, model: str, system: str, messages: list[dict], emit: Emit) -> None:
    """Call the model and `emit({"t": text})` per delta (and `{"usage": ...}` when reported). Raises on HTTP/network errors."""
    with urllib.request.urlopen(_request(provider, key, model, system, messages), timeout=120) as response:
        for event in _events(response):
            if provider.api == "anthropic":
                if event.get("type") == "content_block_delta":
                    text = event.get("delta", {}).get("text")
                    if text:
                        emit({"t": text})
                elif event.get("type") == "message_delta" and event.get("usage"):
                    emit({"usage": event["usage"]})
            else:
                text = (event.get("choices") or [{}])[0].get("delta", {}).get("content")
                if text:
                    emit({"t": text})
                if event.get("usage"):
                    emit({"usage": event["usage"]})


def complete(provider: Provider, key: str, model: str, system: str, prompt: str) -> str:
    """Non-interactive helper: collect the whole answer."""
    chunks: list[str] = []
    stream(provider, key, model, system, [{"role": "user", "content": prompt}],
           lambda e: chunks.append(e["t"]) if "t" in e else None)
    return "".join(chunks)


def describe_error(error: Exception) -> str:
    if isinstance(error, urllib.error.HTTPError):
        body = scrub(error.read().decode("utf-8", "replace")[:300])
        return f"The provider answered {error.code}: {body}"
    return f"Could not reach the model ({type(error).__name__})."

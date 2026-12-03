"""Command line: `repolight [serve] PATH`, `repolight init PATH`, `repolight doctor`."""

from __future__ import annotations

import argparse
import contextlib
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

from . import __version__, config, mapping, providers, server
from .repo import Repo
from .tours import Tours

KEY_HELP = """\
repolight needs ONE model key for the assistant panel. Browsing, search, tours and categories work without any key.

  Provider     Environment variable    Where to create a key
  -----------  ----------------------  ------------------------------------------
  anthropic    ANTHROPIC_API_KEY       https://console.anthropic.com/settings/keys
  openai       OPENAI_API_KEY          https://platform.openai.com/api-keys
  deepseek     DEEPSEEK_API_KEY        https://platform.deepseek.com/api_keys
  groq         GROQ_API_KEY            https://console.groq.com/keys
  openrouter   OPENROUTER_API_KEY      https://openrouter.ai/keys
  ollama       (no key, local model)   https://ollama.com/download

Export it in your shell, or put `KEY=value` lines in {env_file} (outside any repository).
"""


def _open(url: str) -> None:
    if sys.platform == "darwin":
        subprocess.run(["open", url], check=False)
    else:
        webbrowser.open(url)


def _resolve_root(value: str) -> Path | None:
    root = Path(value).expanduser().resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return None
    return root


def _ask_factory(provider: providers.Provider, key: str, model: str):
    return lambda system, prompt: providers.complete(provider, key, model, system, prompt)


def cmd_serve(args: argparse.Namespace) -> int:
    root = _resolve_root(args.path)
    if root is None:
        return 1
    extra = Path(args.tours).expanduser().resolve() if args.tours else None
    if extra and not extra.is_dir():
        print(f"error: {extra} is not a directory", file=sys.stderr)
        return 1
    env = config.load_env()
    provider = providers.choose(args.provider, env)
    key = providers.get_key(provider, env) if provider else None
    model = providers.model_for(provider, args.model, env) if provider else None
    repo = Repo(root)
    categories = mapping.load(root)
    if not categories and not args.no_map:
        categories = mapping.detect(repo.files(), root)
        origin = "suggested from the layout (run `repolight init` to review and save)"
    else:
        origin = "from .repolight/map.json" if categories else "off"
    tours = Tours(repo, extra)
    app = server.App(repo, provider, key, model, tours, args.lang, categories)
    try:
        httpd = server.create(app, args.port)
    except OSError as error:
        print(f"error: cannot listen on 127.0.0.1:{args.port} ({error.strerror}). Try --port.", file=sys.stderr)
        return 1
    url = f"http://127.0.0.1:{args.port}/"
    assistant = f"{provider.name} · {model}" if provider else "off (no key: run `repolight doctor`)"
    print(f"repolight {__version__} · {root.name} · {url}\n  assistant: {assistant}\n  categories: {len(categories)} {origin}\n"
          f"  tours: {len(tours.list())}", flush=True)
    if not args.no_open:
        threading.Timer(0.6, _open, args=(url,)).start()
    with contextlib.suppress(KeyboardInterrupt):
        httpd.serve_forever()
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    root = _resolve_root(args.path)
    if root is None:
        return 1
    repo = Repo(root)
    files = repo.files()
    proposal = mapping.detect(files, root)
    if args.ai:
        env = config.load_env()
        provider = providers.choose(args.provider, env)
        if not provider:
            print("note: --ai needs a model key (run `repolight doctor`); using the offline proposal.", file=sys.stderr)
        else:
            key = providers.get_key(provider, env) or ""
            model = providers.model_for(provider, args.model, env)
            print(f"asking {provider.name} ({model}) to refine {len(proposal)} categories…", flush=True)
            proposal = mapping.refine(files, proposal, root, _ask_factory(provider, key, model))
    if not proposal:
        print("No categories found: the repository is too small or too flat. Write .repolight/map.json by hand (see docs/categories.md).")
        return 0
    flags = mapping.assign(files, proposal)
    print(f"\nSuggested categories for {root.name}:\n")
    for i, category in enumerate(proposal):
        count = sum(1 for f in flags if f == i)
        print(f"  {category.icon}  {category.name}  ({count} files)\n      {category.description}\n      {', '.join(category.paths)}")
    left = sum(1 for f in flags if f == -1)
    print(f"\n  {left} of {len(files)} files are not in any category.")
    target = root / mapping.MAP_PATH
    if args.dry_run:
        print("\n--dry-run: nothing written.")
        return 0
    if target.exists() and not args.force:
        print(f"\n{target} already exists. Re-run with --force to overwrite it.")
        return 1
    mapping.save(root, proposal)
    print(f"\nSaved {target}. Edit it freely (rename, merge, change icons or paths) and run `repolight {root}`.")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    env = config.load_env()
    print(f"repolight {__version__}\nenv file: {config.env_file()} ({'found' if config.env_file().is_file() else 'not found'})\n")
    found = False
    for provider in providers.PROVIDERS.values():
        ok = providers.get_key(provider, env)
        found = found or bool(ok) and provider.key_env is not None
        state = "local (no key needed)" if provider.key_env is None else ("key found" if ok else "no key")
        print(f"  {provider.name:<11} {state:<24} default model: {provider.default_model}")
    chosen = providers.choose("auto", env)
    print(f"\nWith --provider auto the assistant uses: {chosen.name if chosen else 'nothing'}")
    if not found:
        print("\n" + KEY_HELP.format(env_file=config.env_file()))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="repolight", description="Put a spotlight on any codebase: a local explorer with categories, guided tours and an assistant.")
    parser.add_argument("--version", action="version", version=f"repolight {__version__}")
    sub = parser.add_subparsers(dest="command")

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--provider", choices=["auto", *providers.PROVIDERS], default="auto", help="model provider (default: auto)")
        p.add_argument("--model", help="model name (default: provider default or $REPOLIGHT_MODEL)")

    serve = sub.add_parser("serve", help="open the explorer (default command)")
    serve.add_argument("path", nargs="?", default=".", help="repository folder (default: current directory)")
    serve.add_argument("--port", type=int, default=8790)
    serve.add_argument("--lang", choices=["en", "es", "auto"], default="en", help="language of the assistant's answers (default: en)")
    serve.add_argument("--tours", metavar="DIR", help="extra folder with .tour files (besides <repo>/.tours)")
    serve.add_argument("--no-open", action="store_true", help="do not open the browser")
    serve.add_argument("--no-map", action="store_true", help="do not suggest categories when there is no .repolight/map.json")
    common(serve)
    serve.set_defaults(func=cmd_serve)

    init = sub.add_parser("init", help="read the repository and suggest categories")
    init.add_argument("path", nargs="?", default=".")
    init.add_argument("--ai", action="store_true", help="ask a model to rename and merge the suggestions")
    init.add_argument("--dry-run", action="store_true", help="print the suggestions without writing .repolight/map.json")
    init.add_argument("--force", action="store_true", help="overwrite an existing map")
    common(init)
    init.set_defaults(func=cmd_init)

    doctor = sub.add_parser("doctor", help="show which model keys are available and how to set them up")
    doctor.set_defaults(func=cmd_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    # Windows consoles often use a legacy code page: never crash on an emoji, print a replacement instead.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    commands = {"serve", "init", "doctor", "-h", "--help", "--version"}
    if not argv or argv[0] not in commands:
        argv = ["serve", *argv]  # `repolight path/to/repo` is the common case
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

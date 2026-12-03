# repolight

**Put a spotlight on any codebase.**

[![CI](https://github.com/manuel-arguelles-ai/repolight/actions/workflows/ci.yml/badge.svg)](https://github.com/manuel-arguelles-ai/repolight/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen)

English · [Español](README.es.md)

repolight is a local, read-only explorer for a Git repository. It reads your code, **suggests business-level categories**
(for example *Chat & agent*, *Ingestion & RAG*, *Portal*), and gives you a file tree, search, **guided tours** and an
**assistant that answers questions about the code you are looking at**. Nothing leaves your machine except the question
you ask the model.

```text
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ my-repo  main   [search code…]                              🧭 Tours   ◐             │
├───────────────────┬──────────────────────────────────────────┬───────────────────────┤
│ 🏫 Mock LMS       │  src/agent/loop.ts                       │ 💡 repolight          │
│ 📥 Ingestion      │  1  export async function run(…) {       │ How does the agent    │
│ 🤖 Chat & agent   │  2    const tools = …                    │ decide which tool…?   │
│ 🖥️ Portal         │                                          │ → src/agent/loop.ts:2 │
│ ▸ src/            │                                          │                       │
└───────────────────┴──────────────────────────────────────────┴───────────────────────┘
```

## Features

- **Categories from your own layout.** `repolight init` reads the repository and proposes categories. Click a category
  chip to filter the tree to it. The result is a plain file, `.repolight/map.json`, that you can edit.
- **File tree and viewer.** Syntax highlighting, clickable line numbers, rendered Markdown, images, recent commits per
  file, and per-folder activity from `git log`.
- **Search.** `git grep` across the whole repository.
- **Guided tours.** Step-by-step walkthroughs in the [CodeTour](https://marketplace.visualstudio.com/items?itemName=vsls-contrib.codetour)
  format, so the same `.tour` files also work in VS Code. Steps use a regex `pattern` and survive edits.
- **An assistant that sees what you see.** Each question carries the file tree, the open file with line numbers, your
  selection, the active tour step, the active category and `git grep` hits for the words in your question. Answers stream,
  and every `path/to/file:line` in them becomes a link that opens the file at that line.
- **Bring your own model.** Anthropic, OpenAI, DeepSeek, Groq, OpenRouter, or a local model with Ollama.
- **No runtime dependencies.** Python standard library only, so there is nothing to pin or audit at install time. Development tools are pinned exactly in `requirements-dev.lock` (with hashes), the build backend and the GitHub Actions are pinned too. One page of HTML, no build step.

## Quick start

```bash
pipx install repolight            # or: pip install repolight
repolight doctor                  # shows which model keys it can find, and how to add one
repolight init path/to/repo       # read the repo and suggest categories (add --ai to refine them with a model)
repolight path/to/repo            # open the explorer at http://127.0.0.1:8790
```

Run `repolight` inside a repository to explore the current directory. Everything works without a model key except the
assistant panel.

## API keys

The assistant needs **one** key. repolight reads it on the server, from your environment, and never sends it to the
browser, prints it, or stores it in the repository.

| Provider     | Environment variable   | Create a key at                              | Default model            |
| ------------ | ---------------------- | -------------------------------------------- | ------------------------ |
| `anthropic`  | `ANTHROPIC_API_KEY`    | <https://console.anthropic.com/settings/keys> | `claude-haiku-5-5`       |
| `openai`     | `OPENAI_API_KEY`       | <https://platform.openai.com/api-keys>        | `gpt-4.1-mini`           |
| `deepseek`   | `DEEPSEEK_API_KEY`     | <https://platform.deepseek.com/api_keys>      | `deepseek-chat`          |
| `groq`       | `GROQ_API_KEY`         | <https://console.groq.com/keys>               | `openai/gpt-oss-120b`    |
| `openrouter` | `OPENROUTER_API_KEY`   | <https://openrouter.ai/keys>                  | `openai/gpt-4.1-mini`    |
| `ollama`     | none (local)           | <https://ollama.com/download>                 | `qwen2.5-coder`          |

Set it in one of two ways:

```bash
# 1. Export it in your shell (add it to ~/.zshrc or ~/.bashrc to keep it)
export ANTHROPIC_API_KEY="your-key"

# 2. Or put it in a user-level file that lives outside any repository
mkdir -p ~/.config/repolight
echo 'ANTHROPIC_API_KEY=your-key' >> ~/.config/repolight/env
chmod 600 ~/.config/repolight/env
```

Then run `repolight doctor` to confirm. Variables in the environment win over the file.

- **Choosing a provider.** `--provider auto` (default) uses the first key it finds, in the order Anthropic, OpenAI,
  DeepSeek, Groq, OpenRouter. Force one with `--provider deepseek`. Override the model with `--model` or `REPOLIGHT_MODEL`.
- **Local and private.** `repolight --provider ollama` talks to `http://localhost:11434`, so no code leaves your machine.
- **Free tiers.** Groq's free tier has a small per-minute token limit, so repolight sends less context to it.
- **Cost.** One question sends the file tree (truncated), the open file and a few search hits: typically a few thousand
  tokens. `repolight init` without `--ai` makes **no** model call.

## Categories

```bash
repolight init            # print suggestions and write .repolight/map.json
repolight init --dry-run  # print only
repolight init --ai       # a model renames and merges the suggestions (validated; falls back to the offline result)
```

`init` detects monorepo layouts (`apps/*`, `services/*`, `packages/*`, `src/<package>/*`) and recognises common roles
(API, frontend, database, auth, agents, ingestion, tests, docs, infrastructure…). Edit the file freely:

```json
{
  "version": 1,
  "categories": [
    { "id": "chat-agents", "name": "Chat & agent", "icon": "🤖", "description": "The agent loop, tools and prompts.",
      "paths": ["src/modules/agent/**", "prompts/**"] }
  ]
}
```

A file belongs to the category with the **most specific** matching path. Without a saved map, `repolight` suggests
categories on the fly and tells you so. See [docs/categories.md](docs/categories.md).

## Guided tours

Put CodeTour files in `<repo>/.tours/*.tour` (or pass `--tours DIR`). Open them from the **Tours** button, move with
← →, and ask the assistant about the current step. Details in [docs/tours.md](docs/tours.md).

## Security model

repolight is built to be safe to point at a repository that contains secrets.

- Listens on `127.0.0.1` only. Requests whose `Host` or `Origin` is not the server itself are refused (other websites and
  DNS-rebinding attacks cannot use it).
- Files that look like credentials (`.env*` except templates, `*.pem`, `*.key`, `*secret*`, `*credentials*`, `*.tfstate`…)
  are not listed, served, searched, or sent to a model. Paths outside the repository return 404.
- Read-only: it never writes to the repository, except `.repolight/map.json` when you run `repolight init`.
- The only network traffic is the question you ask, to the provider you chose.

Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## Command reference

```text
repolight [serve] [PATH]   open the explorer (default command)
    --port N                 port (default 8790)
    --provider NAME          auto | anthropic | openai | deepseek | groq | openrouter | ollama
    --model NAME             model name
    --lang en|es|auto        language of the assistant's answers (default en)
    --tours DIR              extra folder of .tour files
    --no-map                 do not suggest categories
    --no-open                do not open the browser
repolight init [PATH]      suggest categories and write .repolight/map.json  (--ai, --dry-run, --force)
repolight doctor           show which keys are available and how to set them up
```

## Development

```bash
git clone https://github.com/manuel-arguelles-ai/repolight && cd repolight
python -m venv .venv && source .venv/bin/activate
pip install --require-hashes -r requirements-dev.lock
pip install --no-deps -e .
pytest && ruff check .
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/architecture.md](docs/architecture.md).

## License

[MIT](LICENSE)

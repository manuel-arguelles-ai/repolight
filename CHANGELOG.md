# Changelog

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- "Copy answer" button in the assistant panel: copies the last finished answer (raw Markdown) to the clipboard, with a fallback for non-secure contexts.
- "Short answer" switch in the chat panel (off by default, remembered between visits): asks for a brief, direct answer in plain words; the server only accepts the `full` and `concise` styles.
- The assistant now also reads the files named in the conversation (question and last answers, by path or unique file name) and the files the open file imports with a relative path, up to 4 extra files and only files the repository lists.

## [0.1.0] - 2026-12-03

### Added
- Local read-only explorer: file tree, syntax-highlighted viewer, rendered Markdown, `git grep` search, per-file history.
- Categories: `repolight init` suggests business-level categories from the repository layout (offline) and can refine
  them with a model (`--ai`). Saved as `.repolight/map.json`. Clickable category chips filter the tree.
- Guided tours in CodeTour format, with regex `pattern` anchors that survive edits.
- Assistant panel with streaming answers and clickable `path:line` citations.
- Providers: Anthropic, OpenAI, DeepSeek, Groq, OpenRouter and local Ollama. Keys come from the environment or
  `~/.config/repolight/env`; `repolight doctor` shows what is configured.
- `--lang en|es|auto` for the language of the assistant's answers.

### Security
- Listens on `127.0.0.1` only; strict Host and Origin checks; secret-looking files are never listed, served,
  searched or sent to a model.

### Origin
- Grew out of an internal single-repository script ("foquito"). Rewritten as a generic package.

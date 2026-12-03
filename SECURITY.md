# Security policy

## Supported versions

Only the latest release receives security fixes while the project is in 0.x.

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's
[private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
on this repository ("Security" tab → "Report a vulnerability"). You will get an acknowledgement within a few days.

## What counts as a vulnerability

repolight is meant to be safe to run against a repository that contains secrets, so these are in scope:

- reading a file outside the repository, or a file that matches the secret patterns, through any endpoint;
- a way for another website or another local process to use the API (Host/Origin checks, DNS rebinding);
- an API key reaching the browser, a log line, an error message or the repository;
- script injection through repository content rendered in the page (Markdown, file names, tours).

## Design notes

See "Security model" in the [README](README.md). The checks live in `src/repolight/safety.py` and
`src/repolight/server.py` and are covered by `tests/test_safety.py` and `tests/test_server.py`.

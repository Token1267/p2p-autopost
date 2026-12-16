# Contributing to p2p-autopost

Thank you for your interest in contributing! We welcome bug fixes, documentation improvements, tests, and clean feature additions.

## Development Setup

1. Fork the repository and clone your fork locally.
2. Create a virtual environment with Python 3.10+:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` for local testing (never commit `.env` or any credentials).

## Code Guidelines

- Keep all secrets, tokens, session strings, and personal chat/channel IDs strictly in environment variables via `config.py`.
- Add type annotations and concise English docstrings for all new modules, classes, and functions.
- Use `logging` rather than bare `print()` statements.
- Add or update unit tests in `tests/` for any behavioral changes.

## Verification Before Opening a PR

Run compilation and unit tests locally before submitting:

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

## Pull Request Process

1. Create a focused feature or fix branch from `main`.
2. Ensure CI checks pass without warnings or skipped tests.
3. Open a pull request describing the motivation, changes, and verification steps.

## Security Issues

Do not open public issues for exposed credentials or security vulnerabilities. Rotate affected tokens immediately and contact the maintainer privately.

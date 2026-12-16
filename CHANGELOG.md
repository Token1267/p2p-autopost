# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-16

### Added
- Centralized typed environment configuration and logging setup in `config.py`.
- Annotated `.env.example` template covering Telegram Bot API, Gemini AI, scheduling, and optional Telethon syndication settings.
- Comprehensive `.gitignore` excluding `.env`, `*.session`, virtual environments, and Python cache files.
- English Google-style docstrings, structured logging, and graceful shutdown/error handling across `app.py`, `autopost.py`, `bot.py`, and `broadcaster.py`.
- Unit test suite (`tests/test_engine.py`) covering environment parsing, validation, scheduler rollover, and post sanitization.
- GitHub Actions CI workflow (`.github/workflows/ci.yml`) for Python 3.10–3.12 syntax compilation and unit tests.
- Open-source documentation (`README.md`, `CONTRIBUTING.md`, `LICENSE`).

### Changed
- Externalized all hardcoded channel links, target chat IDs, message templates, schedules, and topics into environment variables.
- Updated default Gemini fallback models to `gemini-2.5-flash` and `gemini-2.0-flash` (configurable via `GEMINI_MODELS`).

### Security
- Removed all hardcoded target chat handles, private supergroup IDs, and promotional bot links from source code and reconstructed a clean git history.

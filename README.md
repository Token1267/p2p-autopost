# p2p-autopost

A lightweight, self-hosted AI content generation and Telegram publishing engine. It combines **Google Gemini** (`google-genai`), **Telegram Bot API** (`python-telegram-bot`), and **Telethon** (MTProto) into a unified 24/7 automation stack—or standalone CLI modules—configured entirely through environment variables.

## Architecture

```mermaid
flowchart LR
    ENV[".env / Environment Variables"] --> CFG["config.py (Typed Settings)"]
    CFG --> APP["app.py (24/7 Orchestrator)"]
    APP -->|"Scheduled Loop"| AUTO["autopost.py (Gemini AI + Bot API)"]
    APP -->|"Background Thread"| BC["broadcaster.py (Telethon MTProto)"]
    APP -->|"Main Polling Loop"| BOT["bot.py (python-telegram-bot)"]
    AUTO -->|"Generates Copy"| GEMINI["Google Gemini API"]
    AUTO -->|"sendMessage"| CH["Target Telegram Channel"]
    BOT -->|"/start + CTA Button"| USERS["Telegram Users"]
    BC -->|"Opt-in Syndication"| GROUPS["Configured Chats & Forum Topics"]
```

### Core Components

- **`config.py`** — Loads `.env`, validates numeric/schedule bounds, and exposes a frozen `Settings` dataclass.
- **`app.py`** — Unified entrypoint that runs the scheduled publisher thread, optional Telethon syndication thread, and Telegram bot polling loop in one process.
- **`autopost.py`** — Generates plain-text educational/analytical posts via Google Gemini with automatic fallback across configured models on transient `503 UNAVAILABLE` responses, validates headline length, and publishes to a Telegram channel via Bot API.
- **`bot.py`** — Funnel bot built on `python-telegram-bot` serving customizable HTML `/start` copy and an inline CTA button.
- **`broadcaster.py`** — Opt-in Telethon MTProto worker for syndicating configured message templates across target chats and forum topics with randomized delays and built-in `SlowModeWaitError`, `FloodWaitError`, and `PeerFloodError` handling.

> **Note:** The Bot API layer (`bot.py`) uses [`python-telegram-bot`](https://python-telegram-bot.org/) alongside [`Telethon`](https://docs.telethon.dev/) for MTProto and [`google-genai`](https://googleapis.github.io/python-genai/) for AI content generation.

## Quick Start

### 1. Clone and install dependencies

Requires **Python 3.10+**.

```bash
git clone https://github.com/Token1267/p2p-autopost.git
cd p2p-autopost
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and set at minimum `TG_BOT_TOKEN`, `TG_CHANNEL`, `REF_LINK`, and `GEMINI_API_KEY`.

### 3. Run

Start the full 24/7 engine (bot + scheduler + optional syndication worker):

```bash
python app.py
```

Or run individual modules standalone:

```bash
# Generate and publish a single post immediately
python autopost.py

# Run only the /start funnel bot
python bot.py

# Run only the Telethon syndication worker (requires TG_API_ID, TG_API_HASH, TG_STRING_SESSION)
python broadcaster.py
```

## Environment Variables

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `TG_BOT_TOKEN` | Yes | — | Telegram bot token from `@BotFather`. |
| `TG_CHANNEL` | For `autopost.py` | — | Target channel username (`@channel`) or numeric ID (`-100...`). |
| `REF_LINK` | For `bot.py` / `app.py` | — | URL opened by the `/start` inline CTA button. |
| `GEMINI_API_KEY` | For `autopost.py` | — | Google Gemini API key from Google AI Studio. |
| `GEMINI_MODELS` | No | `gemini-2.5-flash,gemini-2.0-flash` | Comma-separated fallback model IDs tried in order on `503`. |
| `POST_TOPICS` | No | Built-in defaults | Pipe- (`\|`), comma-separated, or JSON list of content topics. |
| `POST_LANGUAGE` | No | `English` | Language requested in the AI prompt. |
| `BOT_FOOTER` | No | `""` (disabled) | Optional footer appended to each published post. |
| `POST_TITLE_MAX_LEN` | No | `130` | Max character length allowed for the first sentence (hook). |
| `POST_MIN_CHARS` | No | `800` | Target minimum post character length in the prompt. |
| `POST_MAX_CHARS` | No | `1200` | Target maximum post character length in the prompt. |
| `POST_SCHEDULE_TIMES` | No | `10:00,19:00` | Comma-separated 24h `HH:MM` slots for `app.py`. |
| `TIMEZONE` | No | `UTC` | IANA timezone name (e.g., `UTC`, `Europe/Moscow`). |
| `BOT_START_TEXT` | No | Built-in HTML copy | Custom HTML `/start` message (`\n` supported). |
| `BOT_BUTTON_TEXT` | No | `Open Channel ->` | Label for the inline CTA button. |
| `TG_API_ID` | For `broadcaster.py` | `0` | Telegram API ID from `my.telegram.org`. |
| `TG_API_HASH` | For `broadcaster.py` | `""` | Telegram API Hash from `my.telegram.org`. |
| `TG_STRING_SESSION` | For `broadcaster.py` | `""` | Telethon `StringSession` string (leave empty to disable). |
| `BROADCASTER_TARGETS` | For `broadcaster.py` | `""` | JSON array `[["@chat", null], [-100123, 42]]` or CSV `@chat,-100123:42`. |
| `BROADCASTER_MESSAGES` | For `broadcaster.py` | `""` | Templates separated by `\|\|` or JSON array of strings. |
| `BROADCASTER_MIN_DELAY` | No | `90` | Minimum delay in seconds between messages. |
| `BROADCASTER_MAX_DELAY` | No | `180` | Maximum delay in seconds between messages. |
| `BROADCASTER_ROUND_COOLDOWN` | No | `7200` | Pause in seconds after finishing a full target cycle. |
| `LOG_LEVEL` | No | `INFO` | Python logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |

## Running Tests

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

## Project Structure

```text
p2p-autopost/
├── .github/workflows/ci.yml  # Syntax & unit test CI pipeline
├── tests/test_engine.py      # Unit tests for config, scheduler, and sanitization
├── app.py                    # Unified 24/7 process orchestrator
├── autopost.py               # Gemini AI generator & Bot API publisher
├── bot.py                    # Telegram /start funnel bot
├── broadcaster.py            # Opt-in Telethon MTProto syndication worker
├── config.py                 # Environment configuration & logging setup
├── .env.example              # Annotated environment template
├── .gitignore                # Excludes .env, *.session, caches, and venvs
├── CHANGELOG.md              # Release history
├── CONTRIBUTING.md           # Contribution guidelines
├── LICENSE                   # MIT License
└── requirements.txt          # Python dependencies
```

## Security & Responsible Use

- Never commit `.env` files, API keys, bot tokens, or Telethon `*.session` / `TG_STRING_SESSION` strings.
- Only configure `BROADCASTER_TARGETS` with communities where automated posting is explicitly permitted, and respect Telegram platform rate limits and terms of service.

## License

Released under the [MIT License](LICENSE).

"""Centralized configuration and environment parsing for p2p-autopost."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from datetime import time as dt_time
from typing import Optional, Union

from dotenv import load_dotenv

load_dotenv()

ChatTarget = tuple[Union[str, int], Optional[int]]

DEFAULT_GEMINI_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash")
DEFAULT_SCHEDULE_TIMES = (dt_time(hour=10, minute=0), dt_time(hour=19, minute=0))
DEFAULT_TOPICS = (
    "end-to-end mechanics of P2P arbitrage from buy order to settlement",
    "exchange and payment-rail fees and how they impact net deal margin",
    "calculating net spread including hidden fees and conversion losses",
    "common operational mistakes beginners make in P2P trading",
    "payment method safety, counterparty verification, and compliance hygiene",
    "how AI screeners and multi-exchange monitoring automate USDT spread tracking",
)
DEFAULT_BOT_START_TEXT = (
    "<b>Structured market notes without the noise</b>\n\n"
    "<blockquote>Clear deal math, transparent fee breakdowns, and risk awareness.</blockquote>\n\n"
    "<i>Inside the channel, we cover execution workflows, hidden fee structures, "
    "time allocation, and payment compliance rules.</i>"
)
DEFAULT_BOT_BUTTON_TEXT = "Open Channel ->"

_PLACEHOLDER_PREFIXES = ("your_", "СЮДА_")


def setup_logging(level_name: Optional[str] = None) -> None:
    """Configure root logging once with a clean, timestamped format."""
    raw_level = (level_name or os.getenv("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, raw_level, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def is_configured(value: Optional[str]) -> bool:
    """Return True if an environment value is non-empty and not a template placeholder."""
    if not value:
        return False
    stripped = value.strip()
    if not stripped:
        return False
    return not any(stripped.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def _parse_int(name: str, default: int, minimum: int = 0) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        parsed = int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}.") from exc
    if parsed < minimum:
        raise ValueError(f"Environment variable {name} must be >= {minimum}, got {parsed}.")
    return parsed


def _parse_csv(raw: str, default: tuple[str, ...]) -> tuple[str, ...]:
    items = [item.strip() for item in raw.split(",") if item.strip()]
    return tuple(items) if items else default


def _parse_topics(raw: str) -> tuple[str, ...]:
    stripped = raw.strip()
    if not stripped:
        return DEFAULT_TOPICS
    if stripped.startswith("["):
        data = json.loads(stripped)
        if not isinstance(data, list):
            raise ValueError("POST_TOPICS JSON must be a list of strings.")
        topics = tuple(str(item).strip() for item in data if str(item).strip())
        return topics or DEFAULT_TOPICS
    separator = "|" if "|" in stripped else ","
    topics = tuple(item.strip() for item in stripped.split(separator) if item.strip())
    return topics or DEFAULT_TOPICS


def _parse_schedule_times(raw: str) -> tuple[dt_time, ...]:
    stripped = raw.strip()
    if not stripped:
        return DEFAULT_SCHEDULE_TIMES
    parsed: list[dt_time] = []
    for token in stripped.split(","):
        token = token.strip()
        if not token:
            continue
        parts = token.split(":")
        if len(parts) != 2:
            raise ValueError(f"Invalid schedule time {token!r}; expected HH:MM.")
        hour, minute = int(parts[0]), int(parts[1])
        parsed.append(dt_time(hour=hour, minute=minute))
    return tuple(parsed) if parsed else DEFAULT_SCHEDULE_TIMES


def _coerce_chat_identifier(raw_chat: Union[str, int]) -> Union[str, int]:
    if isinstance(raw_chat, int):
        return raw_chat
    text = str(raw_chat).strip()
    if text.lstrip("-").isdigit():
        return int(text)
    return text


def _parse_targets(raw: str) -> tuple[ChatTarget, ...]:
    stripped = raw.strip()
    if not stripped:
        return ()
    if stripped.startswith("["):
        data = json.loads(stripped)
        if not isinstance(data, list):
            raise ValueError("BROADCASTER_TARGETS JSON must be a list.")
        targets: list[ChatTarget] = []
        for entry in data:
            if isinstance(entry, (list, tuple)) and len(entry) == 2:
                chat_raw, topic_raw = entry
                topic_id = int(topic_raw) if topic_raw is not None else None
                targets.append((_coerce_chat_identifier(chat_raw), topic_id))
            else:
                targets.append((_coerce_chat_identifier(entry), None))
        return tuple(targets)

    targets = []
    for token in stripped.split(","):
        item = token.strip()
        if not item:
            continue
        if ":" in item:
            chat_part, topic_part = item.rsplit(":", 1)
            if topic_part.strip().isdigit():
                targets.append((_coerce_chat_identifier(chat_part), int(topic_part.strip())))
                continue
        targets.append((_coerce_chat_identifier(item), None))
    return tuple(targets)


def _parse_messages(raw: str) -> tuple[str, ...]:
    stripped = raw.strip()
    if not stripped:
        return ()
    if stripped.startswith("["):
        data = json.loads(stripped)
        if not isinstance(data, list):
            raise ValueError("BROADCASTER_MESSAGES JSON must be a list of strings.")
        return tuple(str(item).strip() for item in data if str(item).strip())
    return tuple(item.strip() for item in stripped.split("||") if item.strip())


@dataclass(frozen=True)
class Settings:
    """Typed runtime configuration loaded from environment variables."""

    tg_bot_token: str
    tg_channel: str
    ref_link: str
    bot_start_text: str
    bot_button_text: str
    gemini_api_key: str
    gemini_models: tuple[str, ...]
    post_topics: tuple[str, ...]
    post_language: str
    bot_footer: str
    post_title_max_len: int
    post_min_chars: int
    post_max_chars: int
    schedule_times: tuple[dt_time, ...]
    timezone_name: str
    tg_api_id: int
    tg_api_hash: str
    tg_string_session: str
    broadcaster_targets: tuple[ChatTarget, ...]
    broadcaster_messages: tuple[str, ...]
    broadcaster_min_delay: int
    broadcaster_max_delay: int
    broadcaster_round_cooldown: int


def load_settings() -> Settings:
    """Load and validate application settings from environment variables."""
    min_delay = _parse_int("BROADCASTER_MIN_DELAY", 90, minimum=1)
    max_delay = _parse_int("BROADCASTER_MAX_DELAY", 180, minimum=1)
    if min_delay > max_delay:
        raise ValueError(
            f"BROADCASTER_MIN_DELAY ({min_delay}) cannot exceed BROADCASTER_MAX_DELAY ({max_delay})."
        )

    min_chars = _parse_int("POST_MIN_CHARS", 800, minimum=100)
    max_chars = _parse_int("POST_MAX_CHARS", 1200, minimum=100)
    if min_chars > max_chars:
        raise ValueError(f"POST_MIN_CHARS ({min_chars}) cannot exceed POST_MAX_CHARS ({max_chars}).")

    start_text = os.getenv("BOT_START_TEXT", "").strip().replace("\\n", "\n") or DEFAULT_BOT_START_TEXT

    return Settings(
        tg_bot_token=os.getenv("TG_BOT_TOKEN", "").strip(),
        tg_channel=os.getenv("TG_CHANNEL", "").strip(),
        ref_link=os.getenv("REF_LINK", "").strip(),
        bot_start_text=start_text,
        bot_button_text=os.getenv("BOT_BUTTON_TEXT", "").strip() or DEFAULT_BOT_BUTTON_TEXT,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_models=_parse_csv(os.getenv("GEMINI_MODELS", ""), DEFAULT_GEMINI_MODELS),
        post_topics=_parse_topics(os.getenv("POST_TOPICS", "")),
        post_language=os.getenv("POST_LANGUAGE", "English").strip() or "English",
        bot_footer=os.getenv("BOT_FOOTER", "").strip(),
        post_title_max_len=_parse_int("POST_TITLE_MAX_LEN", 130, minimum=20),
        post_min_chars=min_chars,
        post_max_chars=max_chars,
        schedule_times=_parse_schedule_times(os.getenv("POST_SCHEDULE_TIMES", "")),
        timezone_name=os.getenv("TIMEZONE", "UTC").strip() or "UTC",
        tg_api_id=_parse_int("TG_API_ID", 0, minimum=0),
        tg_api_hash=os.getenv("TG_API_HASH", "").strip(),
        tg_string_session=os.getenv("TG_STRING_SESSION", "").strip(),
        broadcaster_targets=_parse_targets(os.getenv("BROADCASTER_TARGETS", "")),
        broadcaster_messages=_parse_messages(os.getenv("BROADCASTER_MESSAGES", "")),
        broadcaster_min_delay=min_delay,
        broadcaster_max_delay=max_delay,
        broadcaster_round_cooldown=_parse_int("BROADCASTER_ROUND_COOLDOWN", 7200, minimum=1),
    )

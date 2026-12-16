"""AI-powered content generator and Telegram channel publisher using Google Gemini."""

from __future__ import annotations

import logging
import random
import re
import time

import requests
from google import genai

from config import Settings, is_configured, load_settings, setup_logging

logger = logging.getLogger(__name__)


def _first_sentence(text: str) -> str:
    """Extract the first sentence or line from generated post content."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip(), maxsplit=1)
    return parts[0].strip() if parts else ""


def _is_transient_unavailable(error: Exception) -> bool:
    """Return True if the upstream model error looks like a transient 503 outage."""
    message = str(error)
    return "503" in message or "UNAVAILABLE" in message.upper()


def _build_prompt(topic: str, settings: Settings) -> str:
    """Build a structured generation prompt from runtime settings."""
    return (
        f"Write an original educational post in {settings.post_language} on the topic: {topic}.\n\n"
        "Requirements:\n"
        "- Plain text only without Markdown formatting: do not use *, _, or # characters, "
        "and do not create Markdown headings or bullet syntax.\n"
        f"- Keep the first sentence strictly under {settings.post_title_max_len} characters; "
        "it serves as the headline/hook, so make it clear, calm, and direct.\n"
        "- Avoid guaranteed-return promises, clickbait, or hype.\n"
        "- Maintain a practical, analytical tone covering concrete operational details.\n"
        "- Do not append any call-to-action footer or channel links; the publisher adds them automatically.\n"
        f"- Target length: approximately {settings.post_min_chars}-{settings.post_max_chars} characters."
    )


def _sanitize_post(raw_text: str, settings: Settings) -> str | None:
    """Normalize plain-text output, validate hook length, and append optional footer."""
    cleaned = raw_text.strip()
    if settings.bot_footer:
        cleaned = cleaned.replace(settings.bot_footer, "").strip()

    cleaned = cleaned.replace("*", "").replace("_", "").replace("#", "").strip()
    if not cleaned:
        logger.warning("Model returned empty content after sanitization.")
        return None

    headline = _first_sentence(cleaned)
    if len(headline) > settings.post_title_max_len:
        logger.warning(
            "First sentence exceeds %d chars (%d chars); skipping publish.",
            settings.post_title_max_len,
            len(headline),
        )
        return None

    if settings.bot_footer:
        sanitized_footer = settings.bot_footer.replace("*", "").replace("_", "").replace("#", "").strip()
        if sanitized_footer:
            cleaned = cleaned.replace(sanitized_footer, "").rstrip()
        return f"{cleaned}\n\n{settings.bot_footer}"
    return cleaned


def generate_post(settings: Settings | None = None) -> str | None:
    """Generate an educational post via Gemini with model fallback on transient 503 errors."""
    cfg = settings or load_settings()
    if not is_configured(cfg.gemini_api_key):
        logger.error("GEMINI_API_KEY is missing or still set to a placeholder in .env.")
        return None

    topic = random.choice(cfg.post_topics)
    prompt = _build_prompt(topic, cfg)
    client = genai.Client(api_key=cfg.gemini_api_key)

    generated_text = ""
    for index, model in enumerate(cfg.gemini_models):
        try:
            response = client.models.generate_content(model=model, contents=prompt)
        except Exception as exc:
            if _is_transient_unavailable(exc) and index < len(cfg.gemini_models) - 1:
                logger.warning("Model %s returned 503 UNAVAILABLE; retrying fallback in 3s.", model)
                time.sleep(3)
                continue
            logger.error("Gemini generation failed on model %s: %s", model, exc)
            return None

        generated_text = (getattr(response, "text", None) or "").strip()
        if generated_text:
            break

    if not generated_text:
        logger.error("All configured Gemini models returned empty responses.")
        return None

    return _sanitize_post(generated_text, cfg)


def send_post(text: str, settings: Settings | None = None) -> bool:
    """Publish a plain-text post to the configured Telegram channel via Bot API."""
    cfg = settings or load_settings()
    if not is_configured(cfg.tg_bot_token):
        logger.error("TG_BOT_TOKEN is missing or still set to a placeholder in .env.")
        return False
    if not is_configured(cfg.tg_channel):
        logger.error("TG_CHANNEL is missing or still set to a placeholder in .env.")
        return False

    url = f"https://api.telegram.org/bot{cfg.tg_bot_token}/sendMessage"
    payload = {"chat_id": cfg.tg_channel, "text": text}

    response: requests.Response | None = None
    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        logger.error("Network or HTTP error while sending post: %s", exc)
        return False
    except ValueError:
        status = response.status_code if response is not None else "unknown"
        body = response.text if response is not None else ""
        logger.error("Telegram returned non-JSON response (HTTP %s): %s", status, body)
        return False

    if data.get("ok"):
        logger.info("Post successfully published to %s.", cfg.tg_channel)
        return True

    logger.error("Telegram API rejected post: %s", data.get("description", "Unknown error"))
    return False


def run_once(settings: Settings | None = None) -> bool:
    """Execute one generation-and-publish cycle and return True if published."""
    cfg = settings or load_settings()
    post = generate_post(cfg)
    if not post:
        return False
    return send_post(post, cfg)


if __name__ == "__main__":
    setup_logging()
    raise SystemExit(0 if run_once() else 1)

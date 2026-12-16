"""Telegram funnel bot built with python-telegram-bot."""

from __future__ import annotations

import logging
from functools import partial

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, ContextTypes

from config import Settings, is_configured, load_settings, setup_logging

logger = logging.getLogger(__name__)


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    *,
    settings: Settings,
) -> None:
    """Handle the /start command by replying with HTML copy and an inline CTA button."""
    if not update.message:
        return

    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton(text=settings.bot_button_text, url=settings.ref_link)]]
    )
    await update.message.reply_text(
        settings.bot_start_text,
        parse_mode="HTML",
        reply_markup=keyboard,
    )


def build_application(settings: Settings | None = None) -> Application:
    """Build and configure the python-telegram-bot Application instance."""
    cfg = settings or load_settings()
    application = Application.builder().token(cfg.tg_bot_token).build()
    application.add_handler(CommandHandler("start", partial(start, settings=cfg)))
    return application


def main() -> int:
    """Run the Telegram bot standalone in polling mode."""
    setup_logging()
    try:
        settings = load_settings()
    except ValueError as exc:
        logger.error("Invalid configuration: %s", exc)
        return 1

    if not is_configured(settings.tg_bot_token):
        logger.error("TG_BOT_TOKEN is missing or still set to a placeholder in .env.")
        return 1
    if not is_configured(settings.ref_link):
        logger.error("REF_LINK is missing or still set to a placeholder in .env.")
        return 1

    logger.info("Starting Telegram bot polling...")
    build_application(settings).run_polling()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

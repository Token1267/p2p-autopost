"""Unified 24/7 entrypoint orchestrating bot, scheduler, and syndication worker."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, time as dt_time, timedelta, timezone, tzinfo

import autopost
import bot as bot_module
import broadcaster as broadcaster_module
from config import Settings, is_configured, load_settings, setup_logging

logger = logging.getLogger(__name__)


def resolve_timezone(timezone_name: str) -> tzinfo:
    """Resolve an IANA timezone name with a safe UTC fallback."""
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(timezone_name)
    except Exception as exc:
        logger.warning("Falling back to UTC because timezone %r could not be loaded: %s", timezone_name, exc)
        return timezone.utc


def next_post_run(
    schedule_times: tuple[dt_time, ...],
    tz: tzinfo,
    now: datetime | None = None,
) -> datetime:
    """Return the next scheduled datetime matching one of ``schedule_times``."""
    if not schedule_times:
        raise ValueError("schedule_times cannot be empty.")

    current = now or datetime.now(tz)
    candidates = [
        datetime.combine(current.date(), post_time, tzinfo=tz)
        for post_time in schedule_times
    ]
    upcoming = [candidate for candidate in candidates if candidate > current]
    if upcoming:
        return min(upcoming)

    tomorrow = current.date() + timedelta(days=1)
    return datetime.combine(tomorrow, min(schedule_times), tzinfo=tz)


def autoposter_loop(settings: Settings, stop_event: threading.Event) -> None:
    """Run the scheduled autoposter loop until ``stop_event`` is set."""
    tz = resolve_timezone(settings.timezone_name)
    while not stop_event.is_set():
        next_run = next_post_run(settings.schedule_times, tz)
        delay = max(1.0, (next_run - datetime.now(tz)).total_seconds())
        logger.info("Next scheduled autopost at %s (%s)", next_run.strftime("%Y-%m-%d %H:%M"), settings.timezone_name)
        if stop_event.wait(timeout=delay):
            break
        try:
            autopost.run_once(settings)
        except Exception:
            logger.exception("Scheduled autopost cycle failed.")


def main() -> int:
    """Validate configuration, start background workers, and run Telegram bot polling."""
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

    stop_event = threading.Event()

    scheduler_thread = threading.Thread(
        target=autoposter_loop,
        args=(settings, stop_event),
        daemon=True,
        name="autoposter-scheduler",
    )
    scheduler_thread.start()

    broadcaster_thread = threading.Thread(
        target=broadcaster_module.start_broadcaster_in_thread,
        args=(settings, stop_event),
        daemon=True,
        name="telethon-broadcaster",
    )
    broadcaster_thread.start()

    schedule_label = ", ".join(t.strftime("%H:%M") for t in settings.schedule_times)
    logger.info("Bot, scheduler (%s %s), and syndication worker started.", schedule_label, settings.timezone_name)

    try:
        bot_module.build_application(settings).run_polling()
    except KeyboardInterrupt:
        logger.info("Shutdown requested via KeyboardInterrupt.")
    finally:
        stop_event.set()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

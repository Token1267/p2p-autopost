"""Opt-in Telethon MTProto worker for scheduled multi-chat/forum syndication."""

from __future__ import annotations

import asyncio
import logging
import random
import threading

from telethon import TelegramClient
from telethon.errors import (
    ChatWriteForbiddenError,
    FloodWaitError,
    PeerFloodError,
    SlowModeWaitError,
)
from telethon.sessions import StringSession

from config import Settings, load_settings, setup_logging

logger = logging.getLogger(__name__)

PEER_FLOOD_COOLDOWN_SECONDS = 6 * 60 * 60


async def _sleep_or_stop(seconds: float, stop_event: threading.Event | None) -> bool:
    """Sleep asynchronously in short chunks so stop_event interrupts promptly."""
    if stop_event is None:
        await asyncio.sleep(seconds)
        return False

    remaining = max(0.0, seconds)
    while remaining > 0:
        if stop_event.is_set():
            return True
        chunk = min(remaining, 1.0)
        await asyncio.sleep(chunk)
        remaining -= chunk
    return stop_event.is_set()


async def run_broadcaster(
    settings: Settings | None = None,
    stop_event: threading.Event | None = None,
) -> None:
    """Syndicate configured messages across target chats/topics with rate-limit backoff."""
    cfg = settings or load_settings()

    if not cfg.tg_api_id or not cfg.tg_api_hash or not cfg.tg_string_session:
        logger.info("Telethon credentials not set (TG_API_ID/TG_API_HASH/TG_STRING_SESSION); syndication disabled.")
        return

    if not cfg.broadcaster_targets:
        logger.info("BROADCASTER_TARGETS is empty; syndication worker stopped.")
        return

    if not cfg.broadcaster_messages:
        logger.warning("BROADCASTER_MESSAGES is empty; syndication worker stopped.")
        return

    async with TelegramClient(StringSession(cfg.tg_string_session), cfg.tg_api_id, cfg.tg_api_hash) as client:
        # Warm up entity cache so private supergroups/forums (-100...) resolve reliably.
        await client.get_dialogs()
        logger.info("Syndication worker started with %d targets.", len(cfg.broadcaster_targets))

        while stop_event is None or not stop_event.is_set():
            chats = list(cfg.broadcaster_targets)
            random.shuffle(chats)

            for chat, topic_id in chats:
                if stop_event is not None and stop_event.is_set():
                    return

                text = random.choice(cfg.broadcaster_messages)
                try:
                    await client.send_message(chat, text, reply_to=topic_id)
                    logger.info("Sent message to %s (topic=%s).", chat, topic_id)
                except SlowModeWaitError as exc:
                    logger.warning("Slow mode active in %s (wait %ss); skipping target.", chat, exc.seconds)
                except FloodWaitError as exc:
                    logger.warning("FloodWaitError encountered; sleeping %ss.", exc.seconds + 10)
                    if await _sleep_or_stop(exc.seconds + 10, stop_event):
                        return
                except PeerFloodError:
                    logger.error("PeerFloodError triggered; pausing syndication for 6 hours.")
                    if await _sleep_or_stop(PEER_FLOOD_COOLDOWN_SECONDS, stop_event):
                        return
                    break
                except ChatWriteForbiddenError:
                    logger.warning("Write permission denied in %s; skipping target.", chat)
                except Exception as exc:
                    logger.error("Failed sending to %s: %s", chat, exc)

                delay = random.randint(cfg.broadcaster_min_delay, cfg.broadcaster_max_delay)
                if await _sleep_or_stop(delay, stop_event):
                    return

            logger.info("Syndication cycle completed; cooling down for %ss.", cfg.broadcaster_round_cooldown)
            if await _sleep_or_stop(cfg.broadcaster_round_cooldown, stop_event):
                return


def start_broadcaster_in_thread(
    settings: Settings | None = None,
    stop_event: threading.Event | None = None,
) -> None:
    """Thread entrypoint used by ``app.py`` to run the Telethon event loop."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(run_broadcaster(settings=settings, stop_event=stop_event))
    except Exception:
        logger.exception("Telethon syndication worker terminated unexpectedly.")
    finally:
        loop.close()


if __name__ == "__main__":
    setup_logging()
    asyncio.run(run_broadcaster())

"""Unit tests for configuration parsing, scheduling, and post sanitization."""

from __future__ import annotations

import os
import unittest
from datetime import datetime, time as dt_time, timezone
from unittest import mock

import app as app_module
import autopost
import config


class ConfigParsingTests(unittest.TestCase):
    """Validate environment variable parsing and validation."""

    def test_is_configured_rejects_placeholders_and_empty(self) -> None:
        self.assertFalse(config.is_configured(""))
        self.assertFalse(config.is_configured("   "))
        self.assertFalse(config.is_configured("your_telegram_bot_token_here"))
        self.assertFalse(config.is_configured("СЮДА_ВСТАВИТЬ_ТОКЕН"))
        self.assertTrue(config.is_configured("123456:ABC-real-token"))

    def test_load_settings_parses_targets_json_and_shorthand(self) -> None:
        env = {
            "BROADCASTER_TARGETS": '@chat_one, -1001234567890:42, @chat_two',
            "BROADCASTER_MESSAGES": "First msg||Second msg",
            "POST_SCHEDULE_TIMES": "08:30, 20:15",
            "POST_TOPICS": "Topic A|Topic B",
            "TIMEZONE": "UTC",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            settings = config.load_settings()

        self.assertEqual(
            settings.broadcaster_targets,
            (("@chat_one", None), (-1001234567890, 42), ("@chat_two", None)),
        )
        self.assertEqual(settings.broadcaster_messages, ("First msg", "Second msg"))
        self.assertEqual(settings.schedule_times, (dt_time(8, 30), dt_time(20, 15)))
        self.assertEqual(settings.post_topics, ("Topic A", "Topic B"))

    def test_load_settings_parses_json_targets(self) -> None:
        env = {
            "BROADCASTER_TARGETS": '[["@public_group", null], [-100999888777, 15]]',
        }
        with mock.patch.dict(os.environ, env, clear=True):
            settings = config.load_settings()

        self.assertEqual(
            settings.broadcaster_targets,
            (("@public_group", None), (-100999888777, 15)),
        )

    def test_load_settings_rejects_inverted_delay_bounds(self) -> None:
        env = {
            "BROADCASTER_MIN_DELAY": "300",
            "BROADCASTER_MAX_DELAY": "100",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            with self.assertRaises(ValueError):
                config.load_settings()


class SchedulerTests(unittest.TestCase):
    """Validate next scheduled run calculation."""

    def test_next_post_run_picks_same_day_slot(self) -> None:
        now = datetime(2026, 12, 16, 9, 0, tzinfo=timezone.utc)
        nxt = app_module.next_post_run((dt_time(10, 0), dt_time(19, 0)), timezone.utc, now=now)
        self.assertEqual(nxt, datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc))

    def test_next_post_run_rolls_over_to_next_day(self) -> None:
        now = datetime(2026, 12, 16, 20, 0, tzinfo=timezone.utc)
        nxt = app_module.next_post_run((dt_time(10, 0), dt_time(19, 0)), timezone.utc, now=now)
        self.assertEqual(nxt, datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc))


class AutopostSanitizationTests(unittest.TestCase):
    """Validate post sanitization and footer behavior."""

    def test_sanitize_strips_markdown_and_appends_footer_once(self) -> None:
        env = {
            "BOT_FOOTER": "Read more at https://t.me/example_bot",
            "POST_TITLE_MAX_LEN": "130",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            settings = config.load_settings()

        raw = "# *Headline here.*\n\nBody _text_ with details.\n\nRead more at https://t.me/example_bot"
        result = autopost._sanitize_post(raw, settings)
        self.assertEqual(
            result,
            "Headline here.\n\nBody text with details.\n\nRead more at https://t.me/example_bot",
        )

    def test_sanitize_rejects_long_first_sentence(self) -> None:
        env = {"POST_TITLE_MAX_LEN": "30"}
        with mock.patch.dict(os.environ, env, clear=True):
            settings = config.load_settings()

        raw = "This opening sentence is intentionally much longer than thirty characters. Body follows."
        self.assertIsNone(autopost._sanitize_post(raw, settings))


if __name__ == "__main__":
    unittest.main()

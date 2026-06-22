"""Locale helpers for Chinese localization."""

from __future__ import annotations

import os


def get_locale() -> str:
    return os.getenv("FS_EXPLORER_LOCALE", "zh-CN").strip().lower()


def use_chinese() -> bool:
    return get_locale().startswith("zh")

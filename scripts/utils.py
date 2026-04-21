#!/usr/bin/env python3
"""Shared utilities for web-doc-crawler."""

import re
import time
import random


def normalize_text(text: str) -> str:
    """Create a clean signature for deduplication."""
    return re.sub(r'[\u200b\u200c\u200d\ufeff\x00-\x1f]', '', text).strip()


def clean_markdown(md: str) -> str:
    """Post-process markdown: remove invisible chars, normalize spacing."""
    md = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', md)
    md = re.sub(r'\n{3,}', '\n\n', md)
    return md.strip()


def rate_limit_delay(base: float = 1.5, jitter: float = 1.0):
    """Sleep for a random duration to avoid rate limiting."""
    delay = base + random.random() * jitter
    time.sleep(delay)


def is_feishu_url(url: str) -> bool:
    return "feishu.cn" in url or "larksuite.com" in url


def is_minimax_url(url: str) -> bool:
    return "minimaxi.com" in url

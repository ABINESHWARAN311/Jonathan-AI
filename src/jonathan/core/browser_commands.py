"""Deterministic routing for common natural-language browser requests."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BrowserCommand:
    action: str
    argument: str | None = None


_WAKE_PREFIX = re.compile(r"^(?:(?:hi|hey|hello)\s+)?jonathan(?:\s+awake)?[,:!\s]+", re.I)


def _normalise(text: str) -> tuple[str, str]:
    raw = text.strip()
    raw = _WAKE_PREFIX.sub("", raw).strip()
    return raw, " ".join(raw.casefold().split())


def parse_browser_command(text: str) -> BrowserCommand | None:
    raw, value = _normalise(text)
    if not value:
        return None

    # Gmail account requests take precedence over the generic Gmail opener.
    if (
        ("gmail" in value or "google account" in value)
        and any(word in value for word in ("switch", "another account", "second account", "2nd account"))
    ):
        return BrowserCommand("gmail_open_account_menu")

    if value in {"open my gmail", "open gmail", "go to gmail", "open my email", "open gmail in chrome", "open my gmail in chrome"}:
        return BrowserCommand("gmail_open")

    if value in {"open youtube", "go to youtube", "open youtube in chrome", "open youtube in browser"}:
        return BrowserCommand("youtube_open")

    if value in {"open google", "go to google", "open google in chrome"}:
        return BrowserCommand("google_open")

    # "Open <phrase> in/on YouTube" is a search request, not an app launch.
    match = re.match(r"^(?:please\s+)?(?:open|play|find|show)\s+(.+?)\s+(?:in|on)\s+youtube$", raw, re.I)
    if match:
        return BrowserCommand("youtube_search", match.group(1).strip())

    for prefix in ("search youtube for ", "search for ", "search youtube ", "search "):
        if value.startswith(prefix):
            query = raw[len(prefix):].strip()
            query = re.sub(r"\\s+(?:in|on)\\s+youtube$", "", query, flags=re.I).strip()
            if query:
                return BrowserCommand("youtube_search", query)
            return None

    if value in {
        "play the first video", "play first video", "click the first video",
        "open the first video", "play it", "play the video",
    }:
        return BrowserCommand("youtube_play_first")

    return None

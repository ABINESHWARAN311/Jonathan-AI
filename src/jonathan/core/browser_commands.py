"""Small deterministic parser for browser commands before invoking the local LLM."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BrowserCommand:
    action: str
    argument: str | None = None


def parse_browser_command(text: str) -> BrowserCommand | None:
    raw = text.strip()
    value = " ".join(raw.casefold().split())

    # Accept natural variants without sending filler words into the search query.
    for prefix in ("search for ", "search youtube for ", "search youtube ", "search "):
        if value.startswith(prefix):
            query = raw[len(prefix):].strip()
            if query:
                return BrowserCommand("youtube_search", query)
            return None

    if value in {
        "play the first video",
        "play first video",
        "click the first video",
        "open the first video",
    }:
        return BrowserCommand("youtube_play_first")

    if value in {
        "open my gmail",
        "open gmail",
        "go to gmail",
        "open my email",
    }:
        return BrowserCommand("gmail_open")

    if value in {
        "open my gmail and switch to my 2nd account",
        "open gmail and switch to my 2nd account",
        "switch to my 2nd gmail account",
        "switch to my second gmail account",
    }:
        return BrowserCommand("gmail_open_account_menu")

    return None

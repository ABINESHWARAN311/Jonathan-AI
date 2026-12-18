"""Small deterministic parser for browser commands before invoking the local LLM."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BrowserCommand:
    action: str
    argument: str | None = None


def parse_browser_command(text: str) -> BrowserCommand | None:
    value = " ".join(text.strip().casefold().split())
    if value.startswith("search ") and ("youtube" in value[:24] or "youtube" not in value):
        query = text.strip()[len("search "):].strip()
        if query.casefold().startswith("youtube for "):
            query = query[len("youtube for "):].strip()
        if query:
            return BrowserCommand("youtube_search", query)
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

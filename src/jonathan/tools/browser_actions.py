"""Persistent, user-visible Chrome automation using a dedicated NOVA profile.

The dedicated profile avoids locking or reading the user's everyday Chrome profile.
Sign in to Google once in the NOVA-controlled Chrome window; that session is retained
between Jonathan runs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus
from typing import Any


@dataclass(frozen=True, slots=True)
class BrowserResult:
    message: str
    url: str | None = None


class BrowserActionError(RuntimeError):
    """Raised when a browser task cannot safely be completed."""


class BrowserController:
    """Own one persistent NOVA Chrome profile and reuse its active page."""

    def __init__(self, profile_dir: Path | None = None) -> None:
        default_profile = Path(os.environ.get("JONATHAN_DATA_DIR", "D:/Jonathan")) / "browser-profile"
        self.profile_dir = profile_dir or Path(
            os.environ.get("JONATHAN_BROWSER_PROFILE", str(default_profile))
        )
        self._playwright = None
        self._context: Any | None = None
        self._page: Any | None = None

    def _ensure_page(self) -> Any:
        if self._page is not None and not self._page.is_closed():
            return self._page

        if self._context is None:
            try:
                from playwright.sync_api import sync_playwright
            except ImportError as exc:
                raise BrowserActionError(
                    "Browser automation is not installed. Run: python -m pip install -e '.[browser]'"
                ) from exc

            self.profile_dir.mkdir(parents=True, exist_ok=True)
            self._playwright = sync_playwright().start()
            try:
                self._context = self._playwright.chromium.launch_persistent_context(
                    user_data_dir=str(self.profile_dir),
                    channel="chrome",
                    headless=False,
                    no_viewport=True,
                    args=["--start-maximized"],
                )
            except Exception as exc:
                self._playwright.stop()
                self._playwright = None
                raise BrowserActionError(
                    "I couldn't start the NOVA browser profile. Close any other Jonathan "
                    "browser window and retry. This is a separate profile from your everyday "
                    "Chrome profile; sign in to Google once here to keep that session for next time. "
                    f"Details: {exc}"
                ) from exc

        pages = self._context.pages
        self._page = pages[0] if pages else self._context.new_page()
        return self._page

    def navigate(self, url: str) -> BrowserResult:
        page = self._ensure_page()
        page.goto(url, wait_until="domcontentloaded")
        return BrowserResult(f"Navigated the NOVA Chrome tab to {url}.", page.url)

    def search_youtube(self, query: str) -> BrowserResult:
        query = query.strip()
        if not query:
            raise BrowserActionError("Tell me what to search for.")
        url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
        page = self._ensure_page()
        page.goto(url, wait_until="domcontentloaded")
        return BrowserResult(f"Searched YouTube for {query}.", page.url)

    def play_first_youtube_result(self) -> BrowserResult:
        page = self._ensure_page()
        if "youtube.com/results" not in page.url:
            raise BrowserActionError("Search YouTube first, then ask me to play the first video.")
        try:
            first = page.locator("ytd-video-renderer a#thumbnail").first
            first.wait_for(state="visible", timeout=12_000)
            first.click()
            page.wait_for_load_state("domcontentloaded", timeout=12_000)
        except Exception as exc:
            raise BrowserActionError("I couldn't find a playable first video in the current results.") from exc
        return BrowserResult("Opened the first YouTube search result.", page.url)

    def open_gmail(self) -> BrowserResult:
        return self.navigate("https://mail.google.com/")

    def open_google_account_menu(self) -> BrowserResult:
        page = self._ensure_page()
        if "mail.google.com" not in page.url and "google.com" not in page.url:
            page.goto("https://mail.google.com/", wait_until="domcontentloaded")
        selectors = [
            'a[aria-label*="Google Account"]',
            'button[aria-label*="Google Account"]',
            'img[alt*="Google Account"]',
        ]
        for selector in selectors:
            locator = page.locator(selector).first
            try:
                locator.wait_for(state="visible", timeout=2_000)
                locator.click()
                return BrowserResult(
                    "Opened the Google account menu. Choose the account you want; "
                    "automatic account selection is not enabled yet.",
                    page.url,
                )
            except Exception:
                continue
        raise BrowserActionError(
            "I opened Gmail, but couldn't identify the Google account menu. "
            "Please open the account menu manually."
        )

    def close(self) -> None:
        if self._context is not None:
            self._context.close()
        self._context = None
        self._page = None
        if self._playwright is not None:
            self._playwright.stop()
        self._playwright = None

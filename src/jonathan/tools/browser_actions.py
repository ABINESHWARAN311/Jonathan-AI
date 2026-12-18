"""User-visible browser automation through an explicitly enabled Chrome CDP session.

Jonathan never attempts to open the user's live Chrome profile as a second
persistent browser. The user starts Chrome with remote debugging enabled;
Jonathan then attaches to that already-running session.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import quote_plus
from typing import Any


@dataclass(frozen=True, slots=True)
class BrowserResult:
    message: str
    url: str | None = None


class BrowserActionError(RuntimeError):
    """Raised when a browser task cannot safely be completed."""


class BrowserController:
    """Attach to one user-started Chrome session and reuse its active page."""

    def __init__(self, cdp_url: str | None = None) -> None:
        self.cdp_url = cdp_url or os.environ.get("JONATHAN_CDP_URL", "http://127.0.0.1:9222")
        self._playwright = None
        self._browser: Any | None = None
        self._context: Any | None = None
        self._page: Any | None = None

    def _ensure_page(self) -> Any:
        if self._page is not None and not self._page.is_closed():
            return self._page

        if self._browser is None:
            try:
                from playwright.sync_api import sync_playwright
            except ImportError as exc:
                raise BrowserActionError(
                    "Browser automation is not installed. Run: python -m pip install -e '.[browser]'"
                ) from exc

            self._playwright = sync_playwright().start()
            try:
                self._browser = self._playwright.chromium.connect_over_cdp(self.cdp_url)
            except Exception as exc:
                self._playwright.stop()
                self._playwright = None
                raise BrowserActionError(
                    "I couldn't connect to your existing Chrome session. Start Chrome with "
                    "remote debugging enabled on port 9222, then retry. "
                    "I won't launch a second copy of your personal profile. "
                    f"Connection detail: {exc}"
                ) from exc

        contexts = self._browser.contexts
        if not contexts:
            raise BrowserActionError("Chrome is connected, but it has no available browser context.")
        self._context = contexts[0]
        pages = self._context.pages
        self._page = pages[-1] if pages else self._context.new_page()
        return self._page

    def navigate(self, url: str) -> BrowserResult:
        page = self._ensure_page()
        page.goto(url, wait_until="domcontentloaded")
        return BrowserResult(f"Navigated your connected Chrome tab to {url}.", page.url)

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
        # CDP connection is owned by the user. Disconnect without closing Chrome.
        if self._playwright is not None:
            self._playwright.stop()
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

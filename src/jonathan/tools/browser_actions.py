"""Persistent, user-visible Chrome automation for supported browser tasks.

NOVA uses a dedicated Chrome profile so it never reads or exports the user's
existing Chrome cookies or passwords. The same page is reused between commands.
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
    """Own one persistent Chrome session and reuse its active page."""

    def __init__(self, profile_dir: Path | None = None) -> None:
        default_chrome_data = Path(
            os.environ.get(
                "LOCALAPPDATA",
                str(Path.home() / "AppData" / "Local"),
            )
        ) / "Google" / "Chrome" / "User Data"
        self.profile_dir = profile_dir or Path(
            os.environ.get("JONATHAN_BROWSER_PROFILE", str(default_chrome_data))
        )
        self.chrome_profile = os.environ.get("JONATHAN_CHROME_PROFILE", "Default")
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
                    args=["--start-maximized", f"--profile-directory={self.chrome_profile}"],
                )
            except Exception:
                self._playwright.stop()
                self._playwright = None
                raise

        pages = self._context.pages
        self._page = pages[0] if pages else self._context.new_page()
        return self._page

    def navigate(self, url: str) -> BrowserResult:
        page = self._ensure_page()
        page.goto(url, wait_until="domcontentloaded")
        return BrowserResult(f"Navigated the current Jonathan browser tab to {url}.", page.url)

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
                    "Opened the Google account menu. I need to verify the available account choices before switching.",
                    page.url,
                )
            except Exception:
                continue
        raise BrowserActionError(
            "I opened Gmail, but couldn't identify the Google account menu. "
            "Please open the account menu manually and tell me when it's visible."
        )

    def close(self) -> None:
        if self._context is not None:
            self._context.close()
            self._context = None
            self._page = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None

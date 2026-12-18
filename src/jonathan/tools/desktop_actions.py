"""Small, allowlisted Windows desktop actions.

Only approved applications and validated web URLs can be opened. No shell commands
or model-generated code are executed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse


@dataclass(frozen=True, slots=True)
class ActionResult:
    success: bool
    message: str
    target: str | None = None


class DesktopActionError(ValueError):
    """Raised when a requested desktop action is not permitted or understood."""


URL_SHORTCUTS = {
    "youtube": "https://www.youtube.com/",
    "google": "https://www.google.com/",
    "gmail": "https://mail.google.com/",
}

APP_ALIASES = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
}


def _candidate_paths(name: str) -> tuple[Path, ...]:
    program_files = Path(os.environ.get("PROGRAMFILES", "C:/Program Files"))
    program_files_x86 = Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)"))
    local_app_data = Path(os.environ.get("LOCALAPPDATA", "C:/Users/Default/AppData/Local"))
    if name == "chrome.exe":
        return (
            program_files / "Google/Chrome/Application/chrome.exe",
            program_files_x86 / "Google/Chrome/Application/chrome.exe",
            local_app_data / "Google/Chrome/Application/chrome.exe",
        )
    if name == "msedge.exe":
        return (
            program_files / "Microsoft/Edge/Application/msedge.exe",
            program_files_x86 / "Microsoft/Edge/Application/msedge.exe",
        )
    return ()


class DesktopActions:
    """Execute a narrow set of validated open operations."""

    def __init__(
        self,
        url_opener: Callable[[str], object] | None = None,
        app_launcher: Callable[[str], object] | None = None,
    ) -> None:
        self._url_opener = url_opener or self._open_url
        self._app_launcher = app_launcher or self._launch_app

    async def execute(self, instruction: str) -> ActionResult:
        cleaned = instruction.strip()
        if not cleaned:
            raise DesktopActionError("Tell me what you want to open.")

        target = cleaned[5:].strip() if cleaned.casefold().startswith("open ") else cleaned
        if not target:
            raise DesktopActionError("Tell me what you want to open.")

        shortcut = URL_SHORTCUTS.get(target.casefold())
        if shortcut:
            self._url_opener(shortcut)
            return ActionResult(True, f"Opening {target} in your default browser.", shortcut)

        if self._looks_like_url(target):
            url = self._normalize_url(target)
            self._url_opener(url)
            return ActionResult(True, f"Sent {url} to your default browser.", url)

        executable_name = APP_ALIASES.get(target.casefold())
        if executable_name is None:
            raise DesktopActionError(
                f"I don't have permission to open '{target}'. Supported apps: "
                "Notepad, Calculator, Chrome, Edge; or a valid http/https URL."
            )

        executable = shutil.which(executable_name)
        if executable is None:
            executable = next(
                (str(path) for path in _candidate_paths(executable_name) if path.is_file()),
                None,
            )
        if executable is None:
            raise DesktopActionError(
                f"I couldn't find {target} on this PC. Check that it is installed."
            )
        self._app_launcher(executable)
        return ActionResult(True, f"Launch request sent for {target}.", executable)

    @staticmethod
    def _looks_like_url(value: str) -> bool:
        return "://" in value or value.casefold().startswith(("https://", "http://", "www.")) or "." in value

    @staticmethod
    def _normalize_url(value: str) -> str:
        url = value if "://" in value else f"https://{value}"
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise DesktopActionError("Only valid http and https web addresses can be opened.")
        if parsed.username or parsed.password:
            raise DesktopActionError("URLs containing embedded credentials are not allowed.")
        return url

    @staticmethod
    def _open_url(url: str) -> None:
        if os.name != "nt":
            raise DesktopActionError("Opening desktop URLs is currently supported on Windows only.")
        os.startfile(url)  # type: ignore[attr-defined]

    @staticmethod
    def _launch_app(executable: str) -> None:
        if os.name != "nt":
            raise DesktopActionError("Launching desktop applications is currently supported on Windows only.")
        subprocess.Popen([executable], close_fds=True)

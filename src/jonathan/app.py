"""Command-line bootstrap used until the Windows HUD is introduced."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
from datetime import datetime
from logging.handlers import RotatingFileHandler
from uuid import UUID

from jonathan import __version__
from jonathan.config import Settings
from jonathan.core.orchestrator import Orchestrator
from jonathan.core.intent_router import IntentParseError, IntentRouter
from jonathan.core.browser_commands import parse_browser_command
from jonathan.models.llm_runtime import LocalLLM, ModelUnavailableError, default_model_path
from jonathan.tools.desktop_actions import DesktopActionError, DesktopActions
from jonathan.tools.browser_actions import BrowserActionError, BrowserController
from jonathan.tools.email_drafts import draft_sick_leave


HELP_TEXT = """Commands:
  help              Show this help
  status            Show Jonathan runtime status
  tasks             List saved tasks
  show <task-id>    Show task checkpoint and history
  open <target>     Open YouTube, Google, Gmail, an allowed app, or a URL
  task <description> Create and start a local task
  pause <task-id>   Pause a running task
  resume <task-id>  Resume a paused task
  complete <task-id> Complete a running task
  quit              Exit Jonathan
"""


def configure_logging(log_dir) -> None:
    """Write bounded, rotating diagnostic logs to the local data directory."""
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        log_dir / "jonathan.log",
        maxBytes=2_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    if not any(
        isinstance(existing, RotatingFileHandler)
        and getattr(existing, "baseFilename", None) == str((log_dir / "jonathan.log").resolve())
        for existing in root.handlers
    ):
        root.addHandler(handler)
    root.setLevel(logging.INFO)


def _sick_leave_days(command: str) -> int | None:
    text = command.casefold()
    if "sick" not in text or "leave" not in text:
        return None
    match = re.search(r"(?:next\s+)?(\d{1,2})\s+days?", text)
    return int(match.group(1)) if match else 2


def _print_sick_leave_draft(days: int, data_dir) -> None:
    draft = draft_sick_leave(days)
    print("Jonathan > Here's a sick-leave email draft you can edit before sending:")
    print(f"Subject: {draft.subject}\\n")
    print(draft.body)

    # Save a uniquely named local text draft and open it in Notepad on Windows.
    drafts_dir = data_dir / "drafts"
    drafts_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    draft_path = drafts_dir / f"sick_leave_{stamp}.txt"
    draft_path.write_text(
        f"Subject: {draft.subject}\\n\\n{draft.body}\\n",
        encoding="utf-8",
    )
    print(f"Jonathan > Saved your draft locally: {draft_path}")
    try:
        subprocess.Popen(["notepad.exe", str(draft_path)], close_fds=True)
    except OSError:
        print("Jonathan > I couldn't launch Notepad automatically, but the draft file is saved.")

async def run_shell() -> None:
    settings = Settings.load()
    settings.ensure_directories()
    configure_logging(settings.log_dir)
    logging.getLogger(__name__).info("Jonathan starting; database=%s", settings.database_path)
    orchestrator = Orchestrator(database_path=settings.database_path)
    intent_router = IntentRouter(LocalLLM(default_model_path()))
    browser = BrowserController()

    print(f"Jonathan v{__version__} — NOVA foundation")
    print("Local mode. Tasks and checkpoints are saved on this device.")
    print("Local AI only. Microphone and screen capture are inactive; browser actions may use the internet.")
    print("Browser control uses a separate persistent NOVA Chrome profile; sign in once there to retain your session.")
    print("Type 'help' to see available commands.\n")

    while True:
        try:
            command = await asyncio.to_thread(input, "You > ")
        except (EOFError, KeyboardInterrupt):
            browser.close()
            print("\nJonathan > Shutting down. Your task state is saved.")
            return

        command = command.strip()
        if not command:
            continue

        if command.lower() in {"quit", "exit"}:
            browser.close()
            print("Jonathan > See you soon. Your task state is saved.")
            return
        if command.lower() == "help":
            print(HELP_TEXT)
            continue

        # Writing tasks are local capabilities; they do not require an HR integration.
        leave_days = _sick_leave_days(command)
        if leave_days is not None:
            try:
                _print_sick_leave_draft(leave_days, settings.data_dir)
            except ValueError as exc:
                print(f"Jonathan > {exc}")
            continue

        browser_command = parse_browser_command(command)
        if browser_command is not None:
            try:
                if browser_command.action == "youtube_search":
                    result = await asyncio.to_thread(browser.search_youtube, browser_command.argument or "")
                elif browser_command.action == "youtube_play_first":
                    result = await asyncio.to_thread(browser.play_first_youtube_result)
                elif browser_command.action == "gmail_open":
                    result = await asyncio.to_thread(browser.open_gmail)
                elif browser_command.action == "gmail_open_account_menu":
                    result = await asyncio.to_thread(browser.open_google_account_menu)
                else:
                    urls = {
                        "youtube_open": "https://www.youtube.com/",
                        "google_open": "https://www.google.com/",
                    }
                    result = await asyncio.to_thread(browser.navigate, urls[browser_command.action])
            except (BrowserActionError, Exception) as exc:
                print(f"Jonathan > Browser action failed: {exc}")
            else:
                print(f"Jonathan > {result.message}")
            continue

        if command.lower().startswith("open "):
            target = command[5:].strip().casefold()
            if target in {"youtube", "gmail", "google"}:
                urls = {
                    "youtube": "https://www.youtube.com/",
                    "gmail": "https://mail.google.com/",
                    "google": "https://www.google.com/",
                }
                try:
                    result = await asyncio.to_thread(browser.navigate, urls[target])
                except Exception as exc:
                    print(f"Jonathan > Could not open {target}: {exc}")
                else:
                    print(f"Jonathan > {result.message}")
                continue
            try:
                result = await DesktopActions().execute(command)
            except (DesktopActionError, OSError, FileNotFoundError) as exc:
                print(f"Jonathan > Could not open target: {exc}")
            else:
                print(f"Jonathan > {result.message}")
            continue
        if command.lower() == "status":
            print(f"Jonathan > {orchestrator.describe_status()}")
            continue
        if command.lower() == "tasks":
            if not orchestrator.tasks.tasks:
                print("Jonathan > No saved tasks yet.")
            for task in orchestrator.tasks.tasks:
                print(f"{task.task_id} | {task.status.value:<10} | {task.title}")
            continue

        parts = command.split(maxsplit=1)
        if len(parts) == 2 and parts[0].lower() == "show":
            try:
                task = orchestrator.tasks.get(UUID(parts[1]))
                print(f"Jonathan > {task.title} [{task.status.value}]")
                print(f"Current step: {task.current_step or 'Not set'}")
                print("Checkpoint:")
                print(json.dumps(task.checkpoint, indent=2, ensure_ascii=False))
                print("History:")
                for entry in task.history:
                    print(f"  - {entry}")
            except (ValueError, KeyError) as exc:
                print(f"Jonathan > Could not find task: {exc}")
            continue

        if command.lower().startswith("task "):
            title = command[5:].strip()
            try:
                task = await orchestrator.submit_task(title)
            except ValueError as exc:
                print(f"Jonathan > {exc}")
            else:
                print(f"Jonathan > Started and saved: {task.title}")
                print(f"Task ID: {task.task_id}")
            continue

        if len(parts) == 2 and parts[0].lower() in {"pause", "resume", "complete"}:
            action, raw_id = parts
            try:
                task_id = UUID(raw_id)
                manager = orchestrator.tasks
                if action.lower() == "pause":
                    task = await manager.pause(task_id)
                elif action.lower() == "resume":
                    task = await manager.start(task_id)
                else:
                    task = await manager.complete(task_id)
                print(f"Jonathan > {task.title}: {task.status.value}")
            except (ValueError, KeyError, RuntimeError) as exc:
                print(f"Jonathan > Could not {action.lower()} task: {exc}")
            continue

        try:
            intent = await asyncio.to_thread(intent_router.parse, command)
        except ModelUnavailableError as exc:
            print(f"Jonathan > Local language model unavailable: {exc}")
            continue
        except IntentParseError as exc:
            print(f"Jonathan > I could not safely interpret that request: {exc}")
            continue

        if intent.name == "open" and intent.target:
            target = intent.target.casefold()
            if target in {"youtube", "gmail", "google"}:
                urls = {
                    "youtube": "https://www.youtube.com/",
                    "gmail": "https://mail.google.com/",
                    "google": "https://www.google.com/",
                }
                try:
                    result = await asyncio.to_thread(browser.navigate, urls[target])
                except Exception as exc:
                    print(f"Jonathan > Could not open target: {exc}")
                else:
                    print(f"Jonathan > {result.message}")
                continue
            try:
                result = await DesktopActions().execute(f"open {intent.target}")
            except (DesktopActionError, OSError) as exc:
                print(f"Jonathan > I understood the request, but could not perform it: {exc}")
            else:
                print(f"Jonathan > {result.message}")
        elif intent.name == "switch_account":
            print("Jonathan > I understand you want to switch accounts. The account menu can be opened, but automatic account selection is not enabled yet.")
        elif intent.name == "clarify":
            print(f"Jonathan > {intent.question or 'Could you clarify what you want me to do?'}")
        else:
            print(f"Jonathan > I understood the request, but that capability is not available yet. {intent.explanation or ''}".rstrip())


def main() -> None:
    try:
        asyncio.run(run_shell())
    except KeyboardInterrupt:
        print("\nJonathan > Shutting down.")


if __name__ == "__main__":
    main()

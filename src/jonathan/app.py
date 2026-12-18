"""Command-line bootstrap used until the Windows HUD is introduced."""

from __future__ import annotations

import asyncio
import json
import logging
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


HELP_TEXT = """Commands:
  help              Show this help
  status            Show Jonathan runtime status
  tasks             List saved tasks
  show <task-id>    Show task checkpoint and history
  open <target>     Open YouTube, Google, Gmail, an allowed app, or a URL\n  task <description> Create and start a local task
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
    print("Type 'help' to see available commands.\n")

    while True:
        try:
            command = await asyncio.to_thread(input, "You > ")
        except (EOFError, KeyboardInterrupt):
            print("\nJonathan > Shutting down. Your task state is saved.")
            return

        command = command.strip()
        if not command:
            continue

        if command.lower() in {"quit", "exit"}:
            print("Jonathan > See you soon. Your task state is saved.")
            return
        if command.lower() == "help":
            print(HELP_TEXT)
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
                else:
                    result = await asyncio.to_thread(browser.open_google_account_menu)
            except (BrowserActionError, OSError, Exception) as exc:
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

        # Free-form language is interpreted locally. Model output is a typed intent,
        # never executable code; the deterministic tool layer validates actions.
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
            print("Jonathan > I understand you want to switch accounts. Browser account switching is not connected yet; I will not change anything.")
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

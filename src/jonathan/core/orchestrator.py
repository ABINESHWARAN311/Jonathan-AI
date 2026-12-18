"""Top-level coordination layer for Jonathan."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from jonathan.core.events import Event, EventBus, EventType
from jonathan.core.task_manager import Task, TaskManager
from jonathan.core.task_store import SQLiteTaskStore


@dataclass(slots=True)
class RuntimeStatus:
    name: str = "Jonathan"
    version: str = "0.1.0"
    mode: str = "foundation"
    local_only: bool = True


class Orchestrator:
    """Coordinates commands and restores persisted task state."""

    def __init__(self, database_path: Path | None = None) -> None:
        self.events = EventBus()
        store = SQLiteTaskStore(database_path) if database_path is not None else None
        self.tasks = TaskManager(self.events, store=store)
        self.status = RuntimeStatus()

    async def submit_task(self, title: str) -> Task:
        await self.events.publish(
            Event(type=EventType.USER_COMMAND_RECEIVED, payload={"text": title})
        )
        task = await self.tasks.create(title)
        await self.tasks.start(task.task_id)
        return task

    def describe_status(self) -> str:
        active = sum(task.status.value == "running" for task in self.tasks.tasks)
        paused = sum(task.status.value == "paused" for task in self.tasks.tasks)
        total = len(self.tasks.tasks)
        return (
            f"{self.status.name} v{self.status.version} | mode={self.status.mode} | "
            f"local_only={self.status.local_only} | saved_tasks={total} | "
            f"active_tasks={active} | paused_tasks={paused}"
        )

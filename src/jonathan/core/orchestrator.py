"""Top-level coordination layer for Jonathan."""

from __future__ import annotations

from dataclasses import dataclass

from jonathan.core.events import Event, EventBus, EventType
from jonathan.core.task_manager import Task, TaskManager


@dataclass(slots=True)
class RuntimeStatus:
    name: str = "Jonathan"
    version: str = "0.1.0"
    mode: str = "foundation"
    local_only: bool = True


class Orchestrator:
    """Coordinates incoming user commands and task state."""

    def __init__(self) -> None:
        self.events = EventBus()
        self.tasks = TaskManager(self.events)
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
        return (
            f"{self.status.name} v{self.status.version} | mode={self.status.mode} | "
            f"local_only={self.status.local_only} | active_tasks={active} | "
            f"paused_tasks={paused}"
        )

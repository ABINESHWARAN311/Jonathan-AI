"""Persistent task lifecycle with pause, resume, and checkpoint support."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from jonathan.core.events import Event, EventBus, EventType

if TYPE_CHECKING:
    from jonathan.core.task_store import SQLiteTaskStore


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TaskStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(slots=True)
class Task:
    title: str
    task_id: UUID = field(default_factory=uuid4)
    status: TaskStatus = TaskStatus.PENDING
    current_step: str | None = None
    checkpoint: dict[str, Any] = field(default_factory=dict)
    history: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)


class TaskStateError(RuntimeError):
    """Raised when an invalid task state transition is requested."""


class TaskManager:
    def __init__(
        self, event_bus: EventBus, store: SQLiteTaskStore | None = None
    ) -> None:
        self._event_bus = event_bus
        self._store = store
        self._tasks: dict[UUID, Task] = {}
        if self._store is not None:
            for task in self._store.load_all():
                if task.status == TaskStatus.RUNNING:
                    task.status = TaskStatus.PAUSED
                    task.updated_at = utc_now()
                    task.history.append(
                        "Recovered after application restart; paused safely. "
                        "Review the checkpoint before resuming."
                    )
                    self._store.save(task)
                self._tasks[task.task_id] = task

    @property
    def tasks(self) -> tuple[Task, ...]:
        return tuple(self._tasks.values())

    def get(self, task_id: UUID) -> Task:
        try:
            return self._tasks[task_id]
        except KeyError as exc:
            raise KeyError(f"Unknown task: {task_id}") from exc

    async def create(self, title: str) -> Task:
        cleaned = title.strip()
        if not cleaned:
            raise ValueError("Task title cannot be empty.")
        task = Task(title=cleaned)
        self._tasks[task.task_id] = task
        self._persist(task)
        await self._emit(EventType.TASK_CREATED, task)
        return task

    async def start(self, task_id: UUID) -> Task:
        task = self.get(task_id)
        previous_status = task.status
        if previous_status not in (TaskStatus.PENDING, TaskStatus.PAUSED):
            raise TaskStateError(f"Cannot start a task in state '{previous_status}'.")
        task.status = TaskStatus.RUNNING
        task.updated_at = utc_now()
        task.history.append(
            "Task resumed." if previous_status == TaskStatus.PAUSED else "Task started."
        )
        self._persist(task)
        event_type = (
            EventType.TASK_RESUMED
            if previous_status == TaskStatus.PAUSED
            else EventType.TASK_STARTED
        )
        await self._emit(event_type, task)
        return task

    async def pause(self, task_id: UUID, reason: str = "Paused by user.") -> Task:
        task = self.get(task_id)
        if task.status != TaskStatus.RUNNING:
            raise TaskStateError("Only a running task can be paused.")
        task.status = TaskStatus.PAUSED
        task.updated_at = utc_now()
        task.history.append(reason)
        self._persist(task)
        await self._emit(EventType.TASK_PAUSED, task, {"reason": reason})
        return task

    async def checkpoint(self, task_id: UUID, data: dict[str, Any]) -> Task:
        task = self.get(task_id)
        if task.status not in (TaskStatus.RUNNING, TaskStatus.PAUSED):
            raise TaskStateError("Checkpoints require a running or paused task.")
        task.checkpoint = dict(data)
        task.updated_at = utc_now()
        task.history.append("Checkpoint saved.")
        self._persist(task)
        await self._emit(EventType.TASK_CHECKPOINTED, task)
        return task

    async def complete(self, task_id: UUID) -> Task:
        task = self.get(task_id)
        if task.status != TaskStatus.RUNNING:
            raise TaskStateError("Only a running task can be completed.")
        task.status = TaskStatus.COMPLETED
        task.updated_at = utc_now()
        task.history.append("Task completed.")
        self._persist(task)
        await self._emit(EventType.TASK_COMPLETED, task)
        return task

    async def cancel(self, task_id: UUID, reason: str = "Cancelled by user.") -> Task:
        if not reason.strip():
            raise ValueError("Cancellation reason cannot be empty.")
        task = self.get(task_id)
        if task.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED, TaskStatus.FAILED):
            raise TaskStateError(f"Cannot cancel a task in state '{task.status}'.")
        task.status = TaskStatus.CANCELLED
        task.updated_at = utc_now()
        task.history.append(reason)
        self._persist(task)
        await self._emit(EventType.TASK_CANCELLED, task, {"reason": reason})
        return task

    def _persist(self, task: Task) -> None:
        if self._store is not None:
            self._store.save(task)

    async def _emit(
        self, event_type: EventType, task: Task, extra: dict[str, Any] | None = None
    ) -> None:
        payload: dict[str, Any] = {
            "task_id": str(task.task_id),
            "title": task.title,
            "status": task.status.value,
            "current_step": task.current_step,
        }
        if extra:
            payload.update(extra)
        await self._event_bus.publish(Event(type=event_type, payload=payload))

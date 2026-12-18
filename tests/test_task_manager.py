from uuid import UUID

import pytest

from jonathan.core.events import EventBus, EventType
from jonathan.core.task_manager import TaskManager, TaskStateError, TaskStatus
from jonathan.core.task_store import SQLiteTaskStore


@pytest.mark.asyncio
async def test_task_can_pause_checkpoint_and_resume():
    manager = TaskManager(EventBus())
    task = await manager.create("Research local model runtimes")
    await manager.start(task.task_id)
    await manager.checkpoint(task.task_id, {"completed": ["inventory"], "next": "benchmark"})
    await manager.pause(task.task_id, "User interruption")
    assert task.status == TaskStatus.PAUSED
    assert task.checkpoint["next"] == "benchmark"

    await manager.start(task.task_id)
    assert task.status == TaskStatus.RUNNING
    assert task.checkpoint["completed"] == ["inventory"]


@pytest.mark.asyncio
async def test_task_rejects_invalid_transition():
    manager = TaskManager(EventBus())
    task = await manager.create("Test state validation")
    with pytest.raises(TaskStateError):
        await manager.complete(task.task_id)


@pytest.mark.asyncio
async def test_event_bus_delivers_events():
    bus = EventBus()
    received = []

    async def handler(event):
        received.append(event.type)

    bus.subscribe(EventType.TASK_CREATED, handler)
    manager = TaskManager(bus)
    await manager.create("Event test")
    assert received == [EventType.TASK_CREATED]


@pytest.mark.asyncio
async def test_task_and_checkpoint_survive_restart(tmp_path):
    database = tmp_path / "jonathan.sqlite3"
    first_manager = TaskManager(EventBus(), SQLiteTaskStore(database))
    task = await first_manager.create("Prepare a research report")
    await first_manager.start(task.task_id)
    await first_manager.checkpoint(
        task.task_id,
        {"completed_steps": ["collect_sources"], "next_step": "compare_findings"},
    )

    restarted_manager = TaskManager(EventBus(), SQLiteTaskStore(database))
    restored = restarted_manager.get(task.task_id)

    assert restored.title == "Prepare a research report"
    assert restored.status == TaskStatus.PAUSED
    assert restored.checkpoint["next_step"] == "compare_findings"
    assert restored.history[-1].startswith("Recovered after application restart")


@pytest.mark.asyncio
async def test_restart_does_not_reopen_completed_tasks(tmp_path):
    database = tmp_path / "jonathan.sqlite3"
    manager = TaskManager(EventBus(), SQLiteTaskStore(database))
    task = await manager.create("Completed work")
    await manager.start(task.task_id)
    await manager.complete(task.task_id)

    restarted = TaskManager(EventBus(), SQLiteTaskStore(database))
    restored = restarted.get(task.task_id)

    assert restored.status == TaskStatus.COMPLETED
    assert restored.history[-1] == "Task completed."


@pytest.mark.asyncio
async def test_start_and_resume_emit_distinct_events():
    bus = EventBus()
    received = []

    async def handler(event):
        received.append(event.type)

    bus.subscribe(EventType.TASK_STARTED, handler)
    bus.subscribe(EventType.TASK_RESUMED, handler)
    manager = TaskManager(bus)
    task = await manager.create("Check event semantics")
    await manager.start(task.task_id)
    await manager.pause(task.task_id)
    await manager.start(task.task_id)

    assert received == [EventType.TASK_STARTED, EventType.TASK_RESUMED]


def test_task_store_rejects_non_json_checkpoint(tmp_path):
    store = SQLiteTaskStore(tmp_path / "jonathan.sqlite3")
    manager = TaskManager(EventBus(), store)
    task = Task(title="Invalid checkpoint")
    task.checkpoint = {"not_serializable": object()}

    with pytest.raises(ValueError, match="JSON-compatible"):
        store.save(task)

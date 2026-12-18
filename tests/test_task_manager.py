from uuid import UUID

import pytest

from jonathan.core.events import EventBus, EventType
from jonathan.core.task_manager import TaskManager, TaskStateError, TaskStatus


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

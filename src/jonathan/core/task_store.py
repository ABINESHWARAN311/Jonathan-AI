"""SQLite persistence for Jonathan's task state.

The store is deliberately synchronous: task records are tiny and local, and each
operation is a short transaction. No background service or network is involved.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from jonathan.core.task_manager import Task, TaskStatus


class SQLiteTaskStore:
    """Versioned SQLite-backed task repository."""

    SCHEMA_VERSION = 1

    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > self.SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema {version} is newer than this Jonathan build "
                    f"(supports {self.SCHEMA_VERSION}). Update Jonathan before using this data."
                )
            if version == 0:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS tasks (
                        task_id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        status TEXT NOT NULL,
                        current_step TEXT,
                        checkpoint_json TEXT NOT NULL,
                        history_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_tasks_updated_at ON tasks(updated_at)"
                )
                connection.execute(f"PRAGMA user_version = {self.SCHEMA_VERSION}")

    def save(self, task: Task) -> None:
        try:
            checkpoint_json = json.dumps(task.checkpoint, ensure_ascii=False)
            history_json = json.dumps(task.history, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("Task checkpoint and history must contain JSON-compatible data.") from exc

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO tasks (
                    task_id, title, status, current_step, checkpoint_json,
                    history_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    title=excluded.title,
                    status=excluded.status,
                    current_step=excluded.current_step,
                    checkpoint_json=excluded.checkpoint_json,
                    history_json=excluded.history_json,
                    updated_at=excluded.updated_at
                """,
                (
                    str(task.task_id),
                    task.title,
                    task.status.value,
                    task.current_step,
                    checkpoint_json,
                    history_json,
                    task.created_at.isoformat(),
                    task.updated_at.isoformat(),
                ),
            )

    def load_all(self) -> list[Task]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM tasks ORDER BY created_at, task_id"
            ).fetchall()

        tasks: list[Task] = []
        for row in rows:
            try:
                task = Task(
                    task_id=UUID(row["task_id"]),
                    title=row["title"],
                    status=TaskStatus(row["status"]),
                    current_step=row["current_step"],
                    checkpoint=json.loads(row["checkpoint_json"]),
                    history=json.loads(row["history_json"]),
                    created_at=datetime.fromisoformat(row["created_at"]),
                    updated_at=datetime.fromisoformat(row["updated_at"]),
                )
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                raise RuntimeError(
                    f"Could not restore task record {row['task_id']}: {exc}"
                ) from exc
            tasks.append(task)
        return tasks

    def delete(self, task_id: UUID) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM tasks WHERE task_id = ?", (str(task_id),))

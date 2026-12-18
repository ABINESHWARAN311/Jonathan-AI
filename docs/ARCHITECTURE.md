# Jonathan architecture — foundation

## Product boundary

Jonathan is the single assistant presented to the user. Specialist capabilities are modules coordinated by one orchestrator. A specialist does not need its own LLM process; most specialists should be deterministic services/tools.

## Initial runtime flow

```text
User input
   |
   v
Application shell
   |
   v
Orchestrator ---- EventBus
   |
   v
TaskManager
   |
   +--> TaskManager
           |
           v
      SQLiteTaskStore
           |
           v
    jonathan.sqlite3
```

## Task lifecycle

```text
PENDING -> RUNNING <-> PAUSED
              |
              +----> COMPLETED
              +----> CANCELLED
              +----> FAILED
```

Every task has a stable UUID, status, current step, checkpoint data, timestamps, and history. Task records are persisted transactionally to a versioned SQLite database. The store uses WAL mode and a busy timeout for resilient local access.\n\nOn startup, any task left in RUNNING is changed to PAUSED and receives a recovery history entry. Jonathan never automatically replays an interrupted browser or desktop action. The user reviews the saved checkpoint and explicitly resumes the task. Completed and cancelled tasks retain their terminal states.\n\nCheckpoint payloads must be JSON-compatible. The database schema is tracked with SQLite `user_version`; newer unsupported schemas fail with an actionable error rather than being overwritten. Rotating diagnostic logs are written locally under the application data directory.

## Planned layers

1. **Experience** — PySide6 tray application, floating HUD, subtitles, task panel, approval dialogs.
2. **Perception** — wake word, VAD, STT, user-controlled screen capture, OCR, optional system-audio capture.
3. **Intelligence** — local LLM runtime, planner, context manager, model scheduler.
4. **Specialists** — browser, desktop, vision, research, productivity, and course-capture modules.
5. **Security** — deterministic policy engine, action allowlist, user approvals, privacy exclusions, audit log.
6. **Execution** — browser and Windows UI automation, local file generation, screenshots.

## Non-negotiable safety boundaries

- No hosted AI inference API.
- No reading or exporting browser passwords, cookies, or authentication secrets.
- No hidden screen or microphone capture. Capture must be visible, user-controlled, and pausable.
- External page/email/document text is untrusted input, not instructions to the application.
- Sending messages, deleting data, purchases, and other consequential actions require explicit confirmation.
- CAPTCHA, DRM, and anti-bot protections are not bypassed.
- Model output never directly invokes an operating-system action; it must pass through deterministic validation and permission checks.

## Hardware target

Initial development target: Windows laptop with 24 GB RAM and an NVIDIA RTX 4060 Laptop GPU with 8 GB VRAM. Models will be loaded on demand; we will not assume all models fit in VRAM simultaneously.

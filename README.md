# Jonathan

**NOVA — one assistant, many specialists, one unified experience.**

Jonathan is a privacy-first, local-first Windows desktop AI assistant. The long-term goal is to combine voice interaction, screen understanding, browser and desktop workflows, research, and document creation behind one unified assistant.

## Project principles

- Local inference by default. No hosted AI inference APIs.
- Explicit, visible control over microphone, screen capture, and automation.
- A deterministic permission gateway sits between the language model and every action.
- Long-running tasks are checkpointed so interruptions can be handled without starting over.
- Specialists are logical agents coordinated by Jonathan; we do not run a separate LLM for every agent.

## Current status

This repository contains the first runnable foundation:

- Python package and command-line entry point
- Typed asynchronous event bus
- SQLite-backed task lifecycle with pause, resume, cancellation, and checkpoints
- Safe restart recovery: tasks that were running at shutdown are restored as paused
- Rotating local diagnostic logs
- Basic orchestrator and interactive shell
- Unit tests and CI workflow

An optional local GGUF intent-understanding layer is wired into free-form shell requests. Deterministic browser routing handles common YouTube and Gmail phrases, and local email templates can be generated without an HR integration. The browser preview uses a dedicated persistent NOVA Chrome profile. Voice, the Windows HUD, screen perception, and broad desktop interaction remain future milestones.

## Requirements

- Windows 10/11 (development can also run on other platforms)
- Python 3.12+
- Git

## Quick start (Windows PowerShell)

```powershell
git clone https://github.com/ABINESHWARAN311/Jonathan-AI.git
cd Jonathan-AI

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e ".[dev,local-llm]"

# If your model was installed in the standard location, no extra setting is needed.
# Otherwise, point Jonathan at the GGUF file:
$env:JONATHAN_MODEL_PATH = "D:\\Jonathan\\models\\Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf"

python -m jonathan
```

If PowerShell blocks virtual-environment activation, run:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Commands in the first-run shell

- `help` — list commands
- `status` — show runtime and task status
- `tasks` — list saved tasks
- `open youtube`, `open gmail in chrome`, `search for <query>`, or `open <title> in youtube` — route common browser requests
- `open my gmail and switch to another account` — open the Google account menu; selecting an account is not automated yet
- `sick leave for next 2 days` — generate a local editable email draft, save it under the local `drafts` folder, and open it in Notepad
- Free-form requests — interpreted by the local GGUF model when installed; only supported, validated actions execute
- `show <task-id>` — inspect a task's checkpoint and history
- `quit` — exit Jonathan

## Run tests

```powershell
python -m pytest
```

## Repository layout

```text
src/jonathan/
  app.py                 # Application entry point and shell
  config.py              # Local configuration
  core/
    events.py            # Typed event bus
    task_manager.py      # Persistent, checkpointable task lifecycle
    task_store.py        # Versioned SQLite task repository
    orchestrator.py      # Jonathan's coordination layer
tests/
.github/workflows/
```

## Data and privacy

Runtime state is stored in a local SQLite database under the user's local application data directory (or the path selected through `JONATHAN_DATA_DIR`). Logs rotate locally in the same data directory. Running tasks are paused on startup so no interrupted action is automatically replayed. No microphone or screen capture is started by this foundation. Model inference is local; opening websites naturally uses the user's internet connection. No hosted AI inference API is called.

Do not commit model weights, API tokens, browser profiles, screenshots, recordings, personal documents, or local runtime databases.

## Local model setup on Windows

For the tested Python 3.12 NVIDIA CUDA wheel installation and model configuration, see [Windows local model setup](docs/WINDOWS_LOCAL_MODEL_SETUP.md).

## Development roadmap

1. Core architecture and local inference integration
2. Wake-word, speech recognition, and speech output
3. Windows tray app and floating HUD
4. User-controlled screen perception and OCR
5. Browser and desktop automation behind permissions
6. Research, productivity, and course-capture workflows
7. Security hardening, recovery, and Windows packaging

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the initial design.

## Persistent browser automation (early preview)

Install the optional browser dependency in the project environment:

```powershell
python -m pip install -e ".[browser]"
```

Jonathan opens a **separate NOVA Chrome profile** at `D:\Jonathan\browser-profile` by
default (override it with `JONATHAN_BROWSER_PROFILE`). This avoids trying to open your
everyday Chrome profile while it is already running and avoids copying or exporting its
cookies and passwords. On first launch, sign in to Google inside the NOVA-controlled Chrome
window. That sign-in is retained in the NOVA profile for future sessions. Your regular
Chrome profile remains separate and can stay open.

Supported preview commands:
- `open youtube` / `open gmail` / `open gmail in chrome`: navigate the same NOVA browser tab.
- `search doomsday final trailer` / `search for doomsday`: search YouTube in that tab.
- `open love bite trailer in youtube`: search YouTube for the title phrase.
- `play the first video`: open the first video from the current YouTube results.
- `open my gmail and switch to my 2nd account`: open Gmail's account menu; account choice
  is not yet automated and must be verified before Jonathan can select it.

This is browser DOM automation, not general screen typing or desktop-wide control yet.

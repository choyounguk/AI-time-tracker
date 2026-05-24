# AI Time Tracker — Desktop

Windows-only Python desktop app that tracks how long the user spends in registered applications. Phase 1a is the headless tracker (no GUI yet).

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12.

```powershell
cd desktop
uv sync
```

## Usage

```powershell
# Register apps to track (interactive picker)
uv run python -m desktop.cli register

# Start the tracker (Ctrl+C to stop)
uv run python -m desktop.cli run

# List registered apps
uv run python -m desktop.cli list-apps

# Print today's totals
uv run python -m desktop.cli today
```

## Tests

```powershell
uv run pytest
```

DB-layer tests pass on any OS. Tracker/CLI require Windows.

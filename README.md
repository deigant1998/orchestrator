# Orchestrator (`orc`)

A CLI tool that manages multiple [Claude Code](https://claude.ai/code) agents running in parallel on git worktrees, with a tmux-based dashboard, session management, and an automatic learning extraction pipeline that accumulates coding preferences across sessions.

---

## How it works

Each session gets its own **git worktree** on a dedicated branch, a **tmux window** split into a Claude pane and a terminal pane, and a `CLAUDE.md` pre-loaded with your accumulated coding preferences. When a session ends, `orc` extracts learnings via `claude -p` and appends them to a global `~/.orchestrator/learnings.md` — so every future session inherits everything Claude has learned about how you like to work.

```
┌─────────────────────────────────┐
│  claude (top 70%)               │  ← Claude Code runs here
├─────────────────────────────────┤
│  terminal / worktree (30%)      │  ← shell cd'd to the worktree
└─────────────────────────────────┘
```

---

## Stack

| Layer | Tool |
|---|---|
| Language | Python 3.13+ |
| TUI | [Textual](https://github.com/Textualize/textual) |
| tmux control | [libtmux](https://github.com/tmux-python/libtmux) |
| CLI | [Typer](https://typer.tiangolo.com) |
| Storage | JSON files (no database) |
| Learning extraction | `claude -p` |

---

## Installation

**Prerequisites**: Python 3.13+, tmux, Claude Code (`claude` on PATH), git.

```bash
git clone https://github.com/deigant1998/orchestrator
cd orchestrator

python3.13 -m venv .venv
source .venv/bin/activate
pip install -e .
```

---

## Quick start

```bash
# 1. Register a repo
orc repo add ~/projects/myapp --name myapp

# 2. Start the dashboard (run this inside a tmux session)
orc

# 3. Or create a session directly from the CLI
orc new myapp feat-auth --prompt "Implement JWT authentication for the /login endpoint"
```

The dashboard should be run from **inside the `orc` tmux session** so that the focus shortcut (`Enter`) can switch between windows.

```bash
# One-time tmux setup
tmux new-session -s orc
orc   # launch dashboard in window 0
```

---

## CLI reference

```
orc                                 Launch the dashboard TUI
orc new <repo> <task>               Create a session
  --prompt / -p "..."               Initial prompt sent to Claude on startup
orc focus <session-id>              Switch tmux to that session's window
orc list                            Print all sessions to stdout
orc extract <session-id>            Manually trigger learning extraction
orc clean <session-id>              Remove worktree + branch for a session
orc clean --all                     Clean all ended/extracted sessions
orc learnings                       Print accumulated learnings
orc learnings --reset               Clear all learnings
orc repo add <path> [--name <name>] Register a git repo
orc repo list                       List registered repos
orc repo remove <name>              Unregister a repo
```

---

## Dashboard shortcuts

| Key | Action |
|---|---|
| `n` | New session (opens modal) |
| `Enter` / `f` | Focus selected session in tmux |
| `e` | Extract learnings for selected session |
| `d` | Clean worktree + branch |
| `j` / `k` | Move selection (vim-style) |
| `?` | Help overlay |
| `q` | Quit |

---

## Data layout

Everything lives under `~/.orchestrator/`:

```
~/.orchestrator/
    repos.json          registered repos
    sessions.json       all sessions (active / ended / extracted)
    learnings.md        accumulated coding preferences
    worktrees/<id>/     git worktree per session (auto-deleted on clean)
    logs/               per-session extraction logs + orc.log
```

---

## Learning extraction

When a session ends (detected by tmux pane liveness poll or manually via `orc extract`):

1. `git log -n 50` + `git diff --stat` collected from the worktree
2. Passed to `claude -p` with a structured extraction prompt
3. Response appended as a block to `~/.orchestrator/learnings.md`
4. Session status updated to `extracted`; worktree + branch deleted

The next `orc new` injects the full `learnings.md` into the new session's `CLAUDE.md`, so Claude starts every session already aware of your preferences.

---

## Project structure

```
src/orchestrator/
    cli.py                  all CLI commands (Typer)
    config.py               path constants, logging setup
    models.py               Repo + Session dataclasses
    store.py                JSON read/write
    worktree_manager.py     git worktree operations
    tmux_manager.py         libtmux wrapper
    session_manager.py      central orchestration
    learnings.py            extraction pipeline
    dashboard/
        app.py              Textual App, poller, keyboard routing
        session_table.py    DataTable widget
        status_bar.py       shortcuts bar
        new_session_modal.py  new session form
tests/
    test_store.py
    test_worktree_manager.py
    test_learnings.py
```

---

## Running tests

```bash
source .venv/bin/activate
pytest tests/ -v
```

## UI + Tmux based workflow

### Dashboard
<img width="360" height="225" alt="image" src="https://github.com/user-attachments/assets/250998ab-0165-4aa6-be42-e4318cb0543a" />

### Create a new session 
<img width="360" height="225" alt="image" src="https://github.com/user-attachments/assets/56ccd9a4-ea5b-4d84-84e4-bf5f266edd89" />

### Session Window
<img width="360" height="225" alt="image" src="https://github.com/user-attachments/assets/6f000c8e-d6fe-40af-bead-6e221fa8fd89" />



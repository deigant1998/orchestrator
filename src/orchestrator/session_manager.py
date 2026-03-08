"""Central integration: worktree + CLAUDE.md + tmux + store."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from pathlib import Path

from orchestrator.config import LEARNINGS_FILE, WORKTREES_DIR, ensure_home, get_logger
from orchestrator.models import Repo, Session
from orchestrator.store import add_session, get_repo, now_iso, update_session

log = get_logger("session")
from orchestrator.tmux_manager import (
    create_window,
    get_or_create_session,
    kill_window,
    send_initial_prompt,
    send_to_window,
)
from orchestrator.worktree_manager import (
    WorktreeError,
    create_worktree,
    delete_branch,
    remove_worktree,
)

CLAUDE_MD_TEMPLATE = """\
# Task Context
**Repo**: {repo_name} | **Task**: {task_name} | **Branch**: {branch_name}

---

# My Coding Preferences
{learnings_content}

---

# Orchestrator Notes
- This is a git worktree. Main repo at {repo_path}
- Do NOT commit to main/master - use branch {branch_name}
- Exit with /exit or Ctrl+D when done
"""


def _generate_id() -> str:
    return secrets.token_hex(3)  # 6-char hex


def _sanitize(name: str) -> str:
    """Replace spaces/special chars with dashes for use in names."""
    import re
    return re.sub(r"[^a-zA-Z0-9-]", "-", name).strip("-")


def create_session(repo: Repo, task_name: str, initial_prompt: str = "") -> Session:
    """
    Full session creation flow:
    1. Generate session ID
    2. Create git worktree on new branch
    3. Write CLAUDE.md to worktree
    4. Ensure tmux session exists
    5. Create tmux window and launch claude
    6. Persist session to sessions.json
    """
    ensure_home()

    session_id = _generate_id()
    safe_task = _sanitize(task_name)
    branch_name = f"orchestrator/{safe_task}/{session_id}"
    window_name = f"{repo.name}-{safe_task}"[:50]  # tmux name limit

    log.info("create_session: id=%s repo=%s task=%r branch=%s prompt=%r",
             session_id, repo.name, task_name, branch_name, initial_prompt[:80] if initial_prompt else "")

    worktree_path = WORKTREES_DIR / session_id
    log.debug("worktree_path: %s", worktree_path)

    # 1. Create git worktree
    log.info("[1/5] creating git worktree")
    create_worktree(Path(repo.path), worktree_path, branch_name)
    log.info("[1/5] worktree created at %s", worktree_path)

    # 2. Write CLAUDE.md
    log.info("[2/5] writing CLAUDE.md")
    learnings_content = (
        LEARNINGS_FILE.read_text()
        if LEARNINGS_FILE.exists()
        else "_No learnings yet._"
    )
    claude_md = CLAUDE_MD_TEMPLATE.format(
        repo_name=repo.name,
        task_name=task_name,
        branch_name=branch_name,
        learnings_content=learnings_content,
        repo_path=repo.path,
    )
    (worktree_path / "CLAUDE.md").write_text(claude_md)
    log.info("[2/5] CLAUDE.md written (%d bytes)", len(claude_md))

    # 3. Ensure tmux session + create window
    log.info("[3/5] getting/creating tmux session")
    tmux_session = get_or_create_session()
    log.info("[3/5] tmux session: %s", tmux_session)

    log.info("[4/5] creating tmux window: %r in %s", window_name, worktree_path)
    window_index, actual_window_name = create_window(
        tmux_session, window_name, str(worktree_path)
    )
    log.info("[4/5] window created: index=%d name=%r", window_index, actual_window_name)

    # 4. Launch claude in the window
    log.info("[5/5] sending 'claude' to window %d", window_index)
    send_to_window(tmux_session, window_index, "claude")
    if initial_prompt:
        log.info("[5/5] scheduling initial prompt (delay 3s)")
        send_initial_prompt(window_index, initial_prompt)
    log.info("[5/5] done")

    # 5. Build and persist session record
    session = Session(
        id=session_id,
        repo_id=repo.id,
        task_name=task_name,
        worktree_path=str(worktree_path),
        branch_name=branch_name,
        tmux_window_index=window_index,
        tmux_window_name=actual_window_name,
        status="active",
        started_at=now_iso(),
    )
    add_session(session)
    log.info("create_session complete: %s", session_id)

    return session


def end_session(session: Session) -> None:
    """Mark a session as ended (called by poller or manually)."""
    session.status = "ended"
    session.ended_at = now_iso()
    update_session(session)


def clean_session(session: Session) -> None:
    """Remove the worktree for an ended/extracted session."""
    if session.status == "active":
        raise ValueError("Cannot clean an active session")

    repo = get_repo(session.repo_id)
    worktree = Path(session.worktree_path)

    if worktree.exists() and repo:
        try:
            remove_worktree(Path(repo.path), worktree)
        except WorktreeError:
            import shutil
            shutil.rmtree(worktree, ignore_errors=True)

    if repo:
        try:
            delete_branch(Path(repo.path), session.branch_name)
        except WorktreeError as e:
            log.warning("could not delete branch %s: %s", session.branch_name, e)

    # Kill tmux window if still alive
    try:
        tmux_session = get_or_create_session()
        kill_window(tmux_session, session.tmux_window_index)
    except Exception:
        pass

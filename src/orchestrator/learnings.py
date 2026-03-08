"""Learning extraction pipeline: git activity -> claude -p -> learnings.md."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from orchestrator.config import LEARNINGS_FILE, LOGS_DIR, ensure_home
from orchestrator.models import Session
from orchestrator.store import get_repo, now_iso, update_session
from orchestrator.worktree_manager import get_git_diff_stat, get_git_log

EXTRACTION_PROMPT_TEMPLATE = """\
Analyze this completed Claude Code session and extract the user's coding preferences.

Repo: {repo_name} | Task: {task_name}

Git activity (last 50 commits):
{git_log}

Diff summary:
{git_diff_stat}

Extract preferences as markdown bullets under these categories:
1. Language & syntax preferences
2. Testing approach
3. Code organization & naming
4. Tool preferences (linters, formatters, build)
5. Communication/prompting style

Be specific. If insufficient data, say so briefly.
Output only the markdown bullet list, no preamble.
"""

LEARNINGS_BLOCK_TEMPLATE = """\
## Session: {repo_name} / {task_name} / {date}

{content}

---
"""

LEARNINGS_HEADER = """\
# Coding Preferences & Learnings

_Accumulated from {n} sessions. Last updated: {date}._

---

"""


def extract_and_append(session: Session) -> str | None:
    """
    Run extraction for a session:
    1. Collect git log + diff stat
    2. Call claude -p with extraction prompt
    3. Append block to learnings.md
    4. Update session status to 'extracted'

    Returns the extracted markdown content, or None on failure.
    """
    ensure_home()

    repo = get_repo(session.repo_id)
    if repo is None:
        return None

    worktree = Path(session.worktree_path)
    repo_name = repo.name
    task_name = session.task_name

    git_log = get_git_log(worktree)
    git_diff = get_git_diff_stat(worktree)

    prompt = EXTRACTION_PROMPT_TEMPLATE.format(
        repo_name=repo_name,
        task_name=task_name,
        git_log=git_log or "(no commits)",
        git_diff_stat=git_diff or "(no diff)",
    )

    extracted_content = _call_claude(prompt, session.id)
    if not extracted_content:
        return None

    _append_to_learnings(repo_name, task_name, extracted_content)

    session.status = "extracted"
    session.extracted_at = now_iso()
    update_session(session)

    return extracted_content


def _call_claude(prompt: str, session_id: str) -> str | None:
    """Call `claude -p` with the extraction prompt. Returns stdout or None."""
    log_file = LOGS_DIR / f"{session_id}-extraction.log"

    try:
        result = subprocess.run(
            ["claude", "-p", prompt],
            capture_output=True,
            text=True,
            timeout=120,
        )
        log_file.write_text(
            f"=== STDOUT ===\n{result.stdout}\n\n=== STDERR ===\n{result.stderr}"
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        log_file.write_text(f"Error: {e}")
        return None


def _append_to_learnings(repo_name: str, task_name: str, content: str) -> None:
    """Append a session block to learnings.md, updating header count."""
    ensure_home()

    existing = LEARNINGS_FILE.read_text() if LEARNINGS_FILE.exists() else ""

    # Count existing session blocks
    n_existing = existing.count("\n## Session: ")
    n_total = n_existing + 1

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    block = LEARNINGS_BLOCK_TEMPLATE.format(
        repo_name=repo_name,
        task_name=task_name,
        date=today,
        content=content,
    )

    # Rebuild file with updated header + existing blocks + new block
    # Strip old header (everything before first ##)
    if "## Session:" in existing:
        body_start = existing.index("## Session:")
        body = existing[body_start:]
    else:
        body = ""

    new_header = LEARNINGS_HEADER.format(n=n_total, date=today)
    LEARNINGS_FILE.write_text(new_header + body + block)


def read_learnings() -> str:
    """Return the full contents of learnings.md."""
    ensure_home()
    if LEARNINGS_FILE.exists():
        return LEARNINGS_FILE.read_text()
    return "_No learnings yet._"


def reset_learnings() -> None:
    """Clear learnings.md back to empty state."""
    ensure_home()
    LEARNINGS_FILE.write_text(
        "# Coding Preferences & Learnings\n\n_No sessions extracted yet._\n"
    )

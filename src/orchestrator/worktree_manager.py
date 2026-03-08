"""Git worktree creation and removal."""

from __future__ import annotations

import subprocess
from pathlib import Path

from orchestrator.config import get_logger

log = get_logger("worktree")


class WorktreeError(Exception):
    pass


def _run(cmd: list[str], cwd: str | Path | None = None) -> str:
    log.debug("run: %s (cwd=%s)", " ".join(cmd), cwd)
    result = subprocess.run(
        cmd, capture_output=True, text=True, cwd=cwd
    )
    log.debug("exit=%d stdout=%r stderr=%r", result.returncode, result.stdout[:200], result.stderr[:200])
    if result.returncode != 0:
        raise WorktreeError(
            f"Command {' '.join(cmd)} failed:\n{result.stderr.strip()}"
        )
    return result.stdout.strip()


def is_git_repo(path: Path) -> bool:
    log.debug("is_git_repo: %s", path)
    try:
        _run(["git", "rev-parse", "--git-dir"], cwd=path)
        log.debug("is_git_repo: yes")
        return True
    except WorktreeError:
        log.debug("is_git_repo: no")
        return False


def get_default_branch(repo_path: Path) -> str:
    """Detect default branch (main or master)."""
    log.debug("get_default_branch: %s", repo_path)
    try:
        out = _run(
            ["git", "symbolic-ref", "refs/remotes/origin/HEAD"], cwd=repo_path
        )
        branch = out.split("/")[-1]
        log.debug("default branch via symbolic-ref: %s", branch)
        return branch
    except WorktreeError:
        pass

    try:
        out = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo_path)
        log.debug("default branch via rev-parse: %s", out)
        return out
    except WorktreeError:
        log.debug("default branch fallback: main")
        return "main"


def create_worktree(
    repo_path: Path, worktree_path: Path, branch_name: str
) -> None:
    """Create a new git worktree on a new branch."""
    log.info("create_worktree: repo=%s path=%s branch=%s", repo_path, worktree_path, branch_name)
    worktree_path.parent.mkdir(parents=True, exist_ok=True)
    _run(
        ["git", "worktree", "add", str(worktree_path), "-b", branch_name],
        cwd=repo_path,
    )
    log.info("create_worktree: done")


def remove_worktree(repo_path: Path, worktree_path: Path) -> None:
    """Remove a git worktree (force)."""
    log.info("remove_worktree: repo=%s path=%s", repo_path, worktree_path)
    _run(
        ["git", "worktree", "remove", str(worktree_path), "--force"],
        cwd=repo_path,
    )
    log.info("remove_worktree: done")


def delete_branch(repo_path: Path, branch_name: str) -> None:
    """Force-delete a local branch from the main repo."""
    log.info("delete_branch: repo=%s branch=%s", repo_path, branch_name)
    _run(["git", "branch", "-D", branch_name], cwd=repo_path)
    log.info("delete_branch: done")


def get_git_log(worktree_path: Path, n: int = 50) -> str:
    """Get last n commits from a worktree."""
    log.debug("get_git_log: %s (n=%d)", worktree_path, n)
    try:
        return _run(
            ["git", "log", f"-n{n}", "--oneline", "--no-merges"],
            cwd=worktree_path,
        )
    except WorktreeError:
        return "(no commits)"


def get_git_diff_stat(worktree_path: Path) -> str:
    """Get diff stat vs HEAD."""
    log.debug("get_git_diff_stat: %s", worktree_path)
    try:
        return _run(["git", "diff", "--stat", "HEAD"], cwd=worktree_path)
    except WorktreeError:
        return "(no diff)"

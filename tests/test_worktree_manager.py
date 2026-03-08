"""Tests for worktree_manager.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from orchestrator.worktree_manager import (
    WorktreeError,
    create_worktree,
    get_default_branch,
    get_git_diff_stat,
    get_git_log,
    is_git_repo,
    remove_worktree,
)


def _run_ok(stdout=""):
    result = MagicMock()
    result.returncode = 0
    result.stdout = stdout
    result.stderr = ""
    return result


def _run_fail(stderr="error"):
    result = MagicMock()
    result.returncode = 1
    result.stdout = ""
    result.stderr = stderr
    return result


class TestIsGitRepo:
    def test_is_git_repo_true(self):
        with patch("subprocess.run", return_value=_run_ok(".git")):
            assert is_git_repo(Path("/some/repo")) is True

    def test_is_git_repo_false(self):
        with patch("subprocess.run", return_value=_run_fail()):
            assert is_git_repo(Path("/not/a/repo")) is False


class TestGetDefaultBranch:
    def test_via_symbolic_ref(self):
        with patch("subprocess.run", return_value=_run_ok("refs/remotes/origin/main")):
            branch = get_default_branch(Path("/repo"))
            assert branch == "main"

    def test_via_rev_parse_fallback(self):
        def side_effect(cmd, **kwargs):
            if "symbolic-ref" in cmd:
                return _run_fail()
            return _run_ok("master")

        with patch("subprocess.run", side_effect=side_effect):
            branch = get_default_branch(Path("/repo"))
            assert branch == "master"

    def test_fallback_to_main(self):
        with patch("subprocess.run", return_value=_run_fail()):
            branch = get_default_branch(Path("/repo"))
            assert branch == "main"


class TestCreateWorktree:
    def test_creates_worktree(self, tmp_path):
        with patch("subprocess.run", return_value=_run_ok()) as mock_run:
            create_worktree(Path("/repo"), tmp_path / "wt", "my-branch")
            mock_run.assert_called_once()
            call_args = mock_run.call_args[0][0]
            assert "worktree" in call_args
            assert "add" in call_args
            assert "my-branch" in call_args

    def test_raises_on_failure(self, tmp_path):
        with patch("subprocess.run", return_value=_run_fail("branch exists")):
            with pytest.raises(WorktreeError):
                create_worktree(Path("/repo"), tmp_path / "wt", "bad-branch")


class TestRemoveWorktree:
    def test_removes_worktree(self, tmp_path):
        with patch("subprocess.run", return_value=_run_ok()) as mock_run:
            remove_worktree(Path("/repo"), tmp_path)
            mock_run.assert_called_once()
            call_args = mock_run.call_args[0][0]
            assert "remove" in call_args
            assert "--force" in call_args

    def test_raises_on_failure(self, tmp_path):
        with patch("subprocess.run", return_value=_run_fail()):
            with pytest.raises(WorktreeError):
                remove_worktree(Path("/repo"), tmp_path)


class TestGitLog:
    def test_returns_log(self, tmp_path):
        with patch("subprocess.run", return_value=_run_ok("abc123 feat: add login\ndef456 fix: typo")):
            log = get_git_log(tmp_path)
            assert "abc123" in log

    def test_returns_placeholder_on_failure(self, tmp_path):
        with patch("subprocess.run", return_value=_run_fail()):
            log = get_git_log(tmp_path)
            assert "(no commits)" in log


class TestGitDiffStat:
    def test_returns_diff(self, tmp_path):
        with patch("subprocess.run", return_value=_run_ok(" 2 files changed, 10 insertions")):
            diff = get_git_diff_stat(tmp_path)
            assert "files changed" in diff

    def test_returns_placeholder_on_failure(self, tmp_path):
        with patch("subprocess.run", return_value=_run_fail()):
            diff = get_git_diff_stat(tmp_path)
            assert "(no diff)" in diff

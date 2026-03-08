"""Tests for learnings.py."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from orchestrator.learnings import (
    _append_to_learnings,
    extract_and_append,
    read_learnings,
    reset_learnings,
)
from orchestrator.models import Session


@pytest.fixture
def tmp_home(tmp_path):
    learnings_file = tmp_path / "learnings.md"
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()

    with (
        patch("orchestrator.learnings.LEARNINGS_FILE", learnings_file),
        patch("orchestrator.learnings.LOGS_DIR", logs_dir),
        patch("orchestrator.learnings.ensure_home"),
    ):
        yield tmp_path, learnings_file


def make_session() -> Session:
    return Session(
        id="a1b2c3",
        repo_id="abc123",
        task_name="feat-test",
        worktree_path="/tmp/wt/a1b2c3",
        branch_name="orchestrator/feat-test/a1b2c3",
        tmux_window_index=1,
        tmux_window_name="test-feat-test",
        status="ended",
        started_at="2026-03-08T10:00:00",
    )


class TestAppendToLearnings:
    def test_creates_new_file(self, tmp_home):
        _, learnings_file = tmp_home
        _append_to_learnings("myrepo", "my-task", "- prefers ruff\n- uses pytest")
        content = learnings_file.read_text()
        assert "## Session: myrepo / my-task" in content
        assert "prefers ruff" in content

    def test_increments_session_count(self, tmp_home):
        _, learnings_file = tmp_home
        _append_to_learnings("repo", "task1", "- bullet 1")
        _append_to_learnings("repo", "task2", "- bullet 2")
        content = learnings_file.read_text()
        assert "Accumulated from 2 sessions" in content
        assert "## Session: repo / task1" in content
        assert "## Session: repo / task2" in content

    def test_preserves_existing_sessions(self, tmp_home):
        _, learnings_file = tmp_home
        _append_to_learnings("repo", "first", "- first pref")
        _append_to_learnings("repo", "second", "- second pref")
        content = learnings_file.read_text()
        assert "first pref" in content
        assert "second pref" in content


class TestReadLearnings:
    def test_reads_file(self, tmp_home):
        _, learnings_file = tmp_home
        learnings_file.write_text("# My learnings\n- bullet")
        result = read_learnings()
        assert "My learnings" in result

    def test_missing_file_returns_placeholder(self, tmp_home):
        _, learnings_file = tmp_home
        # file doesn't exist
        result = read_learnings()
        assert result  # something is returned


class TestResetLearnings:
    def test_resets_content(self, tmp_home):
        _, learnings_file = tmp_home
        _append_to_learnings("repo", "task", "- some learning")
        reset_learnings()
        content = learnings_file.read_text()
        assert "## Session:" not in content
        assert "No sessions extracted yet" in content


class TestExtractAndAppend:
    def test_success_path(self, tmp_home):
        _, learnings_file = tmp_home
        session = make_session()

        mock_repo = MagicMock()
        mock_repo.name = "myrepo"
        mock_repo.path = "/tmp/repo"

        with (
            patch("orchestrator.learnings.get_repo", return_value=mock_repo),
            patch("orchestrator.learnings.get_git_log", return_value="abc fix: test"),
            patch("orchestrator.learnings.get_git_diff_stat", return_value="1 file changed"),
            patch("orchestrator.learnings._call_claude", return_value="- uses ruff\n- prefers pytest"),
            patch("orchestrator.learnings.update_session") as mock_update,
        ):
            result = extract_and_append(session)

        assert result == "- uses ruff\n- prefers pytest"
        assert mock_update.called
        assert session.status == "extracted"

    def test_missing_repo_returns_none(self, tmp_home):
        session = make_session()
        with patch("orchestrator.learnings.get_repo", return_value=None):
            result = extract_and_append(session)
        assert result is None

    def test_claude_failure_returns_none(self, tmp_home):
        session = make_session()
        mock_repo = MagicMock()
        mock_repo.name = "repo"

        with (
            patch("orchestrator.learnings.get_repo", return_value=mock_repo),
            patch("orchestrator.learnings.get_git_log", return_value=""),
            patch("orchestrator.learnings.get_git_diff_stat", return_value=""),
            patch("orchestrator.learnings._call_claude", return_value=None),
        ):
            result = extract_and_append(session)

        assert result is None

"""Tests for store.py."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from orchestrator.models import Repo, Session
from orchestrator.store import (
    add_repo,
    add_session,
    get_repo,
    get_session,
    list_repos,
    list_sessions,
    now_iso,
    remove_repo,
    remove_session,
    update_session,
)


@pytest.fixture
def tmp_home(tmp_path):
    """Redirect orchestrator home to a temp dir."""
    repos_file = tmp_path / "repos.json"
    sessions_file = tmp_path / "sessions.json"
    repos_file.write_text("[]")
    sessions_file.write_text("[]")

    with (
        patch("orchestrator.store.REPOS_FILE", repos_file),
        patch("orchestrator.store.SESSIONS_FILE", sessions_file),
        patch("orchestrator.store.ensure_home"),
    ):
        yield tmp_path


def make_repo(name="testrepo") -> Repo:
    return Repo(
        id="abc123",
        name=name,
        path="/tmp/testrepo",
        default_branch="main",
        created_at="2026-03-08T10:00:00",
    )


def make_session(repo_id="abc123") -> Session:
    return Session(
        id="a1b2c3",
        repo_id=repo_id,
        task_name="feat-test",
        worktree_path="/tmp/.orchestrator/worktrees/a1b2c3",
        branch_name="orchestrator/feat-test/a1b2c3",
        tmux_window_index=1,
        tmux_window_name="testrepo-feat-test",
        status="active",
        started_at="2026-03-08T10:05:00",
    )


class TestRepos:
    def test_add_and_list(self, tmp_home):
        repo = make_repo()
        add_repo(repo)
        repos = list_repos()
        assert len(repos) == 1
        assert repos[0].name == "testrepo"

    def test_get_by_name(self, tmp_home):
        repo = make_repo()
        add_repo(repo)
        found = get_repo("testrepo")
        assert found is not None
        assert found.id == "abc123"

    def test_get_by_id(self, tmp_home):
        repo = make_repo()
        add_repo(repo)
        found = get_repo("abc123")
        assert found is not None

    def test_get_missing(self, tmp_home):
        assert get_repo("nope") is None

    def test_remove(self, tmp_home):
        add_repo(make_repo())
        removed = remove_repo("testrepo")
        assert removed is True
        assert list_repos() == []

    def test_remove_missing(self, tmp_home):
        assert remove_repo("ghost") is False

    def test_multiple_repos(self, tmp_home):
        add_repo(make_repo("a"))
        r2 = Repo(id="def456", name="b", path="/b", default_branch="main", created_at=now_iso())
        add_repo(r2)
        assert len(list_repos()) == 2


class TestSessions:
    def test_add_and_list(self, tmp_home):
        add_session(make_session())
        sessions = list_sessions()
        assert len(sessions) == 1
        assert sessions[0].task_name == "feat-test"

    def test_get_by_id(self, tmp_home):
        add_session(make_session())
        found = get_session("a1b2c3")
        assert found is not None

    def test_get_partial_id(self, tmp_home):
        add_session(make_session())
        found = get_session("a1b")
        assert found is not None

    def test_get_missing(self, tmp_home):
        assert get_session("zzzzzz") is None

    def test_update(self, tmp_home):
        session = make_session()
        add_session(session)
        session.status = "ended"
        session.ended_at = "2026-03-08T11:00:00"
        updated = update_session(session)
        assert updated is True
        found = get_session("a1b2c3")
        assert found.status == "ended"

    def test_remove(self, tmp_home):
        add_session(make_session())
        removed = remove_session("a1b2c3")
        assert removed is True
        assert list_sessions() == []

    def test_now_iso_format(self):
        ts = now_iso()
        assert "T" in ts
        assert len(ts) == 19  # YYYY-MM-DDTHH:MM:SS

"""JSON-backed storage for repos and sessions."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from orchestrator.config import REPOS_FILE, SESSIONS_FILE, ensure_home
from orchestrator.models import Repo, Session


def _read_json(path) -> list[dict]:
    ensure_home()
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, FileNotFoundError):
        return []


def _write_json(path, data: list[dict]) -> None:
    ensure_home()
    path.write_text(json.dumps(data, indent=2))


# --- Repos ---

def list_repos() -> list[Repo]:
    return [Repo.from_dict(d) for d in _read_json(REPOS_FILE)]


def get_repo(name_or_id: str) -> Repo | None:
    for repo in list_repos():
        if repo.name == name_or_id or repo.id == name_or_id:
            return repo
    return None


def add_repo(repo: Repo) -> None:
    repos = _read_json(REPOS_FILE)
    repos.append(repo.to_dict())
    _write_json(REPOS_FILE, repos)


def remove_repo(name_or_id: str) -> bool:
    repos = _read_json(REPOS_FILE)
    original_len = len(repos)
    repos = [
        r for r in repos
        if r["name"] != name_or_id and r["id"] != name_or_id
    ]
    if len(repos) == original_len:
        return False
    _write_json(REPOS_FILE, repos)
    return True


# --- Sessions ---

def list_sessions() -> list[Session]:
    return [Session.from_dict(d) for d in _read_json(SESSIONS_FILE)]


def get_session(session_id: str) -> Session | None:
    """Get session by full or partial ID."""
    for session in list_sessions():
        if session.id.startswith(session_id):
            return session
    return None


def add_session(session: Session) -> None:
    sessions = _read_json(SESSIONS_FILE)
    sessions.append(session.to_dict())
    _write_json(SESSIONS_FILE, sessions)


def update_session(session: Session) -> bool:
    sessions = _read_json(SESSIONS_FILE)
    for i, s in enumerate(sessions):
        if s["id"] == session.id:
            sessions[i] = session.to_dict()
            _write_json(SESSIONS_FILE, sessions)
            return True
    return False


def remove_session(session_id: str) -> bool:
    sessions = _read_json(SESSIONS_FILE)
    original_len = len(sessions)
    sessions = [s for s in sessions if s["id"] != session_id]
    if len(sessions) == original_len:
        return False
    _write_json(SESSIONS_FILE, sessions)
    return True


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

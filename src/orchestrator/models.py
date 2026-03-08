"""Data models for orchestrator."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal


@dataclass
class Repo:
    id: str
    name: str
    path: str
    default_branch: str
    created_at: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "default_branch": self.default_branch,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> Repo:
        return cls(
            id=d["id"],
            name=d["name"],
            path=d["path"],
            default_branch=d["default_branch"],
            created_at=d["created_at"],
        )


SessionStatus = Literal["active", "ended", "extracted", "failed"]


@dataclass
class Session:
    id: str
    repo_id: str
    task_name: str
    worktree_path: str
    branch_name: str
    tmux_window_index: int
    tmux_window_name: str
    status: SessionStatus
    started_at: str
    ended_at: str | None = None
    extracted_at: str | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "repo_id": self.repo_id,
            "task_name": self.task_name,
            "worktree_path": self.worktree_path,
            "branch_name": self.branch_name,
            "tmux_window_index": self.tmux_window_index,
            "tmux_window_name": self.tmux_window_name,
            "status": self.status,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "extracted_at": self.extracted_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> Session:
        return cls(
            id=d["id"],
            repo_id=d["repo_id"],
            task_name=d["task_name"],
            worktree_path=d["worktree_path"],
            branch_name=d["branch_name"],
            tmux_window_index=d["tmux_window_index"],
            tmux_window_name=d["tmux_window_name"],
            status=d["status"],
            started_at=d["started_at"],
            ended_at=d.get("ended_at"),
            extracted_at=d.get("extracted_at"),
        )

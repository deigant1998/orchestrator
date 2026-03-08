"""DataTable widget showing all sessions."""

from __future__ import annotations

from textual.widgets import DataTable

from orchestrator.models import Session
from orchestrator.store import get_repo, list_sessions

COLUMNS = [
    ("ID", 8),
    ("REPO", 12),
    ("TASK", 20),
    ("STATUS", 10),
    ("STARTED", 18),
]

STATUS_STYLES = {
    "active": "green",
    "ended": "yellow",
    "extracted": "blue",
    "failed": "red",
}


class SessionTable(DataTable):
    """Reactive DataTable of all sessions."""

    def on_mount(self) -> None:
        for col, width in COLUMNS:
            self.add_column(col, width=width)
        self.refresh_sessions()

    def refresh_sessions(self) -> None:
        self.clear()
        sessions = list_sessions()
        for session in sessions:
            repo = get_repo(session.repo_id)
            repo_name = repo.name if repo else session.repo_id[:6]
            status_style = STATUS_STYLES.get(session.status, "white")
            started = session.started_at[:16].replace("T", " ")
            self.add_row(
                session.id,
                repo_name,
                session.task_name,
                f"[{status_style}]{session.status}[/{status_style}]",
                started,
                key=session.id,
            )

    def get_selected_session(self) -> Session | None:
        if self.cursor_row < 0:
            return None
        sessions = list_sessions()
        if self.cursor_row >= len(sessions):
            return None
        return sessions[self.cursor_row]

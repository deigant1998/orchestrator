"""Textual App: main dashboard."""

from __future__ import annotations

# NOTE: orchestrator.session_manager and orchestrator.tmux_manager are imported
# here at module level (not lazily inside methods) so that libtmux is loaded
# *before* OrchestratorApp().run() is called.  libtmux/_compat.py does
#   console_encoding = sys.stdout.encoding
# at import time; Textual replaces sys.stdout with a _PrintCapture object that
# has no .encoding attribute, so the import must happen first.
import traceback

from orchestrator.config import ORC_LOG_FILE, get_logger
from orchestrator.learnings import extract_and_append
from orchestrator.session_manager import clean_session, create_session, end_session
from orchestrator.store import get_repo, list_repos, list_sessions
from orchestrator.tmux_manager import (
    focus_window,
    get_or_create_session,
    is_pane_alive,
)

log = get_logger("dashboard")

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Footer, Header, Label, Static

from orchestrator.dashboard.new_session_modal import NewSessionModal
from orchestrator.dashboard.session_table import SessionTable
from orchestrator.dashboard.status_bar import StatusBar


HELP_TEXT = """\
[bold]Keyboard Shortcuts[/bold]

[bold]n[/bold]       New session
[bold]Enter/f[/bold] Focus selected session in tmux
[bold]e[/bold]       Extract learnings for selected ended session
[bold]d[/bold]       Clean/delete worktree for ended/extracted session
[bold]j/k[/bold]     Move selection (vim-style)
[bold]?[/bold]       Toggle this help
[bold]q[/bold]       Quit
"""


class HelpOverlay(ModalScreen):
    BINDINGS = [("escape", "dismiss_help", "Close"), ("?", "dismiss_help", "Close")]

    def compose(self) -> ComposeResult:
        with Static(id="help-box"):
            yield Label(HELP_TEXT)

    DEFAULT_CSS = """
    HelpOverlay {
        align: center middle;
    }
    #help-box {
        width: 50;
        height: auto;
        background: $surface;
        border: thick $primary;
        padding: 1 2;
    }
    """

    def action_dismiss_help(self) -> None:
        self.dismiss()


class OrchestratorApp(App):
    CSS = """
    Screen {
        layout: vertical;
    }
    #title-bar {
        height: 1;
        background: $primary;
        color: $text;
        padding: 0 1;
        text-align: left;
    }
    SessionTable {
        height: 1fr;
    }
    """

    BINDINGS = [
        Binding("n", "new_session", "New"),
        Binding("f", "focus_session", "Focus"),
        Binding("enter", "focus_session", "Focus", show=False),
        Binding("e", "extract_session", "Extract"),
        Binding("d", "clean_session", "Clean"),
        Binding("j", "cursor_down", "Down", show=False),
        Binding("k", "cursor_up", "Up", show=False),
        Binding("question_mark", "help", "Help"),
        Binding("q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        sessions = list_sessions()
        active = sum(1 for s in sessions if s.status == "active")
        yield Static(
            f"Claude Code Orchestrator    {active} active",
            id="title-bar",
        )
        yield SessionTable()
        yield StatusBar()

    def on_mount(self) -> None:
        # Refresh table every 3s
        self.set_interval(3, self._refresh_table)
        # Poll tmux pane liveness every 5s via worker
        self.set_interval(5, self._poll_pane_liveness)

    def _refresh_table(self) -> None:
        table = self.query_one(SessionTable)
        sessions = list_sessions()
        active = sum(1 for s in sessions if s.status == "active")
        self.query_one("#title-bar", Static).update(
            f"Claude Code Orchestrator    {active} active"
        )
        table.refresh_sessions()

    def _poll_pane_liveness(self) -> None:
        """Detect dead tmux panes and mark sessions as ended."""
        try:
            tmux_session = get_or_create_session()
        except Exception:
            return

        for session in list_sessions():
            if session.status != "active":
                continue
            alive = is_pane_alive(tmux_session, session.tmux_window_index)
            if not alive:
                end_session(session)

    def action_new_session(self) -> None:
        repos = list_repos()
        if not repos:
            self.notify("No repos registered. Run: orc repo add <path>", severity="warning")
            return
        repo_names = [r.name for r in repos]
        self.push_screen(NewSessionModal(repo_names), self._on_new_session_result)

    def _on_new_session_result(self, result: tuple[str, str, str] | None) -> None:
        if result is None:
            return
        repo_name, task_name, initial_prompt = result
        self._create_session_bg(repo_name, task_name, initial_prompt)

    def _create_session_bg(self, repo_name: str, task_name: str, initial_prompt: str = "") -> None:
        log.info("_create_session_bg: repo=%s task=%r prompt=%r", repo_name, task_name, initial_prompt[:80])
        repo = get_repo(repo_name)
        if repo is None:
            log.error("repo not found: %s", repo_name)
            self.notify(f"Repo '{repo_name}' not found", severity="error")
            return
        log.debug("repo found: id=%s path=%s", repo.id, repo.path)
        try:
            session = create_session(repo, task_name, initial_prompt)
            log.info("session created: %s", session.id)
            self.notify(f"Session {session.id} created: {repo_name}/{task_name}")
            self._refresh_table()
        except Exception as e:
            tb = traceback.format_exc()
            log.error("create_session failed:\n%s", tb)
            self.notify(
                f"Error creating session: {e!r}\nSee log: {ORC_LOG_FILE}",
                severity="error",
                timeout=15,
            )

    def action_focus_session(self) -> None:
        table = self.query_one(SessionTable)
        session = table.get_selected_session()
        if session is None:
            return
        log.info("focus_session: %s (window %d)", session.id, session.tmux_window_index)
        try:
            tmux_session = get_or_create_session()
            focus_window(tmux_session, session.tmux_window_index)
        except Exception as e:
            log.error("focus_session failed:\n%s", traceback.format_exc())
            self.notify(f"Cannot focus: {e!r}\nSee log: {ORC_LOG_FILE}", severity="error", timeout=15)

    def action_extract_session(self) -> None:
        table = self.query_one(SessionTable)
        session = table.get_selected_session()
        if session is None:
            return
        if session.status not in ("ended", "active"):
            self.notify(f"Session is already {session.status}", severity="warning")
            return
        self.notify(f"Extracting learnings for {session.id}…")
        self.run_worker(self._extract_worker(session), exclusive=False)

    async def _extract_worker(self, session) -> None:
        log.info("_extract_worker: session=%s", session.id)
        try:
            result = extract_and_append(session)
            if result:
                log.info("extraction complete for %s", session.id)
                self.notify(f"Extraction complete for {session.id}")
            else:
                log.warning("extraction returned None for %s", session.id)
                self.notify(f"Extraction failed for {session.id}", severity="error")
        except Exception as e:
            log.error("extraction error for %s:\n%s", session.id, traceback.format_exc())
            self.notify(f"Extraction error: {e!r}\nSee log: {ORC_LOG_FILE}", severity="error", timeout=15)
        self._refresh_table()

    def action_clean_session(self) -> None:
        table = self.query_one(SessionTable)
        session = table.get_selected_session()
        if session is None:
            return
        if session.status == "active":
            self.notify("Cannot clean an active session", severity="warning")
            return
        log.info("clean_session: %s", session.id)
        try:
            clean_session(session)
            log.info("clean_session done: %s", session.id)
            self.notify(f"Cleaned worktree for {session.id}")
            self._refresh_table()
        except Exception as e:
            log.error("clean_session failed:\n%s", traceback.format_exc())
            self.notify(f"Clean error: {e!r}\nSee log: {ORC_LOG_FILE}", severity="error", timeout=15)

    def action_cursor_down(self) -> None:
        table = self.query_one(SessionTable)
        table.move_cursor(row=table.cursor_row + 1)

    def action_cursor_up(self) -> None:
        table = self.query_one(SessionTable)
        table.move_cursor(row=max(0, table.cursor_row - 1))

    def action_help(self) -> None:
        self.push_screen(HelpOverlay())

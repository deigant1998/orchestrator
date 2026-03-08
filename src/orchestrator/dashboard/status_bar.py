"""Bottom status/shortcuts bar."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widgets import Static


SHORTCUTS = (
    "[bold]n[/bold] New  "
    "[bold]Enter/f[/bold] Focus  "
    "[bold]e[/bold] Extract  "
    "[bold]d[/bold] Clean  "
    "[bold]j/k[/bold] Move  "
    "[bold]?[/bold] Help  "
    "[bold]q[/bold] Quit"
)


class StatusBar(Static):
    DEFAULT_CSS = """
    StatusBar {
        dock: bottom;
        background: $primary-darken-2;
        color: $text;
        padding: 0 1;
        height: 1;
    }
    """

    def render(self) -> str:
        return SHORTCUTS

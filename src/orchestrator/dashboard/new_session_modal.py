"""Modal screen for creating a new session."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static

# Return type: (repo_name, task_name, initial_prompt)  — prompt may be ""
ModalResult = tuple[str, str, str] | None


class NewSessionModal(ModalScreen[ModalResult]):
    """Modal that collects repo, task name, and an optional initial prompt."""

    BINDINGS = [
        Binding("escape", "cancel", "Cancel"),
    ]

    DEFAULT_CSS = """
    NewSessionModal {
        align: center middle;
    }
    NewSessionModal > .modal-box {
        width: 70;
        height: auto;
        background: $surface;
        border: thick $primary;
        padding: 1 2;
    }
    NewSessionModal Label {
        margin-top: 1;
    }
    NewSessionModal Input {
        margin-bottom: 1;
    }
    NewSessionModal #prompt-input {
        height: 5;
    }
    NewSessionModal .buttons {
        layout: horizontal;
        align: center middle;
        margin-top: 1;
    }
    NewSessionModal Button {
        margin: 0 1;
    }
    """

    def __init__(self, repo_names: list[str]) -> None:
        super().__init__()
        self._repo_names = repo_names

    def compose(self) -> ComposeResult:
        options = [(name, name) for name in self._repo_names]
        with Static(classes="modal-box"):
            yield Label("[bold]New Session[/bold]")
            yield Label("Repo:")
            yield Select(options, id="repo-select", prompt="Select a repo...")
            yield Label("Task name:")
            yield Input(placeholder="e.g. feat-login", id="task-input")
            yield Label("Initial prompt: [dim](optional — sent to claude on startup)[/dim]")
            yield Input(
                placeholder="e.g. Implement user authentication with JWT",
                id="prompt-input",
            )
            with Static(classes="buttons"):
                yield Button("Create", variant="primary", id="create")
                yield Button("Cancel", id="cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel":
            self.dismiss(None)
            return

        repo_select = self.query_one("#repo-select", Select)
        task_input = self.query_one("#task-input", Input)
        prompt_input = self.query_one("#prompt-input", Input)

        repo_name = repo_select.value
        task_name = task_input.value.strip()
        initial_prompt = prompt_input.value.strip()

        if not repo_name or repo_name is Select.BLANK:
            self.query_one("#repo-select").focus()
            return
        if not task_name:
            task_input.focus()
            return

        self.dismiss((str(repo_name), task_name, initial_prompt))

    def action_cancel(self) -> None:
        self.dismiss(None)

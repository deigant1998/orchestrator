"""Top-level Typer CLI app and all commands."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.table import Table

from orchestrator.config import ensure_home
from orchestrator.models import Repo, Session
from orchestrator.store import (
    add_repo,
    get_repo,
    get_session,
    list_repos,
    list_sessions,
    now_iso,
    remove_repo,
    update_session,
)
from orchestrator.worktree_manager import (
    WorktreeError,
    get_default_branch,
    is_git_repo,
)

app = typer.Typer(
    name="orc",
    help="Claude Code Multi-Agent Manager",
    no_args_is_help=False,
    invoke_without_command=True,
)

repo_app = typer.Typer(name="repo", help="Manage registered repos")
app.add_typer(repo_app, name="repo")

console = Console()


@app.callback(invoke_without_command=True)
def default(ctx: typer.Context) -> None:
    """Launch the dashboard TUI (default when no subcommand given)."""
    if ctx.invoked_subcommand is None:
        ensure_home()
        from orchestrator.dashboard.app import OrchestratorApp
        OrchestratorApp().run()


# ---------------------------------------------------------------------------
# orc repo *
# ---------------------------------------------------------------------------

@repo_app.command("add")
def repo_add(
    path: Annotated[str, typer.Argument(help="Path to git repo")],
    name: Annotated[Optional[str], typer.Option("--name", "-n", help="Short alias")] = None,
) -> None:
    """Register a git repository."""
    ensure_home()
    repo_path = Path(path).expanduser().resolve()

    if not repo_path.exists():
        console.print(f"[red]Path does not exist: {repo_path}[/red]")
        raise typer.Exit(1)

    if not is_git_repo(repo_path):
        console.print(f"[red]Not a git repo: {repo_path}[/red]")
        raise typer.Exit(1)

    repo_name = name or repo_path.name

    # Check name collision
    existing = get_repo(repo_name)
    if existing:
        console.print(f"[yellow]Repo '{repo_name}' already registered.[/yellow]")
        raise typer.Exit(1)

    default_branch = get_default_branch(repo_path)
    repo = Repo(
        id=secrets.token_hex(3),
        name=repo_name,
        path=str(repo_path),
        default_branch=default_branch,
        created_at=now_iso(),
    )
    add_repo(repo)
    console.print(f"[green]Registered repo '[bold]{repo_name}[/bold]' ({repo_path})[/green]")


@repo_app.command("list")
def repo_list() -> None:
    """List registered repos."""
    ensure_home()
    repos = list_repos()
    if not repos:
        console.print("[dim]No repos registered.[/dim]")
        return

    table = Table(title="Registered Repos")
    table.add_column("ID", style="dim", width=8)
    table.add_column("Name", style="bold")
    table.add_column("Path")
    table.add_column("Branch")
    table.add_column("Added")

    for repo in repos:
        table.add_row(
            repo.id,
            repo.name,
            repo.path,
            repo.default_branch,
            repo.created_at[:10],
        )
    console.print(table)


@repo_app.command("remove")
def repo_remove(
    name: Annotated[str, typer.Argument(help="Repo name or ID to remove")],
) -> None:
    """Unregister a repo."""
    ensure_home()
    removed = remove_repo(name)
    if removed:
        console.print(f"[green]Removed repo '{name}'[/green]")
    else:
        console.print(f"[red]Repo '{name}' not found[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# orc new <repo> <task>
# ---------------------------------------------------------------------------

@app.command("new")
def new_session(
    repo: Annotated[str, typer.Argument(help="Repo name or ID")],
    task: Annotated[str, typer.Argument(help="Task name (e.g. feat-login)")],
    prompt: Annotated[Optional[str], typer.Option("--prompt", "-p", help="Initial prompt sent to claude on startup")] = None,
) -> None:
    """Create a new Claude Code session in a tmux window."""
    ensure_home()
    repo_obj = get_repo(repo)
    if repo_obj is None:
        console.print(f"[red]Repo '{repo}' not found. Run: orc repo add <path>[/red]")
        raise typer.Exit(1)

    from orchestrator.session_manager import create_session
    try:
        session = create_session(repo_obj, task, initial_prompt=prompt or "")
        console.print(
            f"[green]Session [bold]{session.id}[/bold] created: "
            f"{repo_obj.name}/{task}[/green]"
        )
        console.print(f"  Worktree : {session.worktree_path}")
        console.print(f"  Branch   : {session.branch_name}")
        console.print(f"  tmux     : orc:{session.tmux_window_index} ({session.tmux_window_name})")
        console.print(
            "\n[dim]Switch to it with: [bold]orc focus "
            f"{session.id}[/bold] or tmux[/dim]"
        )
    except WorktreeError as e:
        console.print(f"[red]Worktree error: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# orc focus <session-id>
# ---------------------------------------------------------------------------

@app.command("focus")
def focus_session(
    session_id: Annotated[str, typer.Argument(help="Session ID (partial OK)")],
) -> None:
    """Switch tmux to a session's window."""
    ensure_home()
    session = get_session(session_id)
    if session is None:
        console.print(f"[red]Session '{session_id}' not found[/red]")
        raise typer.Exit(1)

    try:
        from orchestrator.tmux_manager import focus_window, get_or_create_session
        tmux_session = get_or_create_session()
        focus_window(tmux_session, session.tmux_window_index)
        console.print(f"[green]Focused window {session.tmux_window_index} ({session.tmux_window_name})[/green]")
    except Exception as e:
        console.print(f"[red]tmux error: {e}[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# orc list
# ---------------------------------------------------------------------------

@app.command("list")
def list_cmd() -> None:
    """Print session table to stdout."""
    ensure_home()
    sessions = list_sessions()
    if not sessions:
        console.print("[dim]No sessions.[/dim]")
        return

    table = Table(title="Sessions")
    table.add_column("ID", style="dim", width=8)
    table.add_column("Repo", width=12)
    table.add_column("Task", width=20)
    table.add_column("Status", width=10)
    table.add_column("Started", width=18)

    status_colors = {
        "active": "green",
        "ended": "yellow",
        "extracted": "blue",
        "failed": "red",
    }

    for session in sessions:
        repo = get_repo(session.repo_id)
        repo_name = repo.name if repo else session.repo_id[:6]
        color = status_colors.get(session.status, "white")
        table.add_row(
            session.id,
            repo_name,
            session.task_name,
            f"[{color}]{session.status}[/{color}]",
            session.started_at[:16].replace("T", " "),
        )
    console.print(table)


# ---------------------------------------------------------------------------
# orc extract <session-id>
# ---------------------------------------------------------------------------

@app.command("extract")
def extract_session(
    session_id: Annotated[str, typer.Argument(help="Session ID (partial OK)")],
) -> None:
    """Manually trigger learning extraction for a session."""
    ensure_home()
    session = get_session(session_id)
    if session is None:
        console.print(f"[red]Session '{session_id}' not found[/red]")
        raise typer.Exit(1)

    from orchestrator.learnings import extract_and_append
    console.print(f"[dim]Extracting learnings for session {session.id}…[/dim]")
    result = extract_and_append(session)
    if result:
        console.print("[green]Extraction complete.[/green]")
        console.print(result)
    else:
        console.print("[red]Extraction failed. Check logs at ~/.orchestrator/logs/[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# orc clean <session-id>  /  orc clean --all
# ---------------------------------------------------------------------------

@app.command("clean")
def clean_session_cmd(
    session_id: Annotated[Optional[str], typer.Argument(help="Session ID (partial OK)")] = None,
    all: Annotated[bool, typer.Option("--all", help="Clean all ended/extracted sessions")] = False,
) -> None:
    """Remove worktree(s) for ended/extracted sessions."""
    ensure_home()
    from orchestrator.session_manager import clean_session

    if all:
        sessions = [s for s in list_sessions() if s.status in ("ended", "extracted")]
        if not sessions:
            console.print("[dim]No ended/extracted sessions to clean.[/dim]")
            return
        for session in sessions:
            try:
                clean_session(session)
                console.print(f"[green]Cleaned {session.id}[/green]")
            except Exception as e:
                console.print(f"[red]Error cleaning {session.id}: {e}[/red]")
        return

    if session_id is None:
        console.print("[red]Provide a session ID or --all[/red]")
        raise typer.Exit(1)

    session = get_session(session_id)
    if session is None:
        console.print(f"[red]Session '{session_id}' not found[/red]")
        raise typer.Exit(1)

    if session.status == "active":
        console.print("[red]Cannot clean an active session[/red]")
        raise typer.Exit(1)

    try:
        clean_session(session)
        console.print(f"[green]Cleaned worktree for {session.id}[/green]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


# ---------------------------------------------------------------------------
# orc learnings
# ---------------------------------------------------------------------------

@app.command("learnings")
def learnings_cmd(
    reset: Annotated[bool, typer.Option("--reset", help="Clear all learnings")] = False,
) -> None:
    """Display or reset accumulated learnings."""
    ensure_home()
    from orchestrator.learnings import read_learnings, reset_learnings

    if reset:
        confirmed = typer.confirm("This will clear all accumulated learnings. Continue?")
        if not confirmed:
            raise typer.Abort()
        reset_learnings()
        console.print("[green]Learnings cleared.[/green]")
        return

    console.print(read_learnings())

"""libtmux wrapper for managing the orc tmux session."""

from __future__ import annotations

import libtmux
from libtmux import Server, Session

from orchestrator.config import DASHBOARD_WINDOW, TMUX_SESSION, get_logger

log = get_logger("tmux")


class TmuxError(Exception):
    pass


def get_server() -> Server:
    log.debug("get_server")
    return libtmux.Server()


def get_or_create_session() -> Session:
    """Ensure the 'orc' tmux session exists; create if missing."""
    log.debug("get_or_create_session: looking for '%s'", TMUX_SESSION)
    server = get_server()

    try:
        sessions = list(server.sessions)
        log.debug("existing tmux sessions: %s", [s.name for s in sessions])
    except Exception as exc:
        log.warning("could not list tmux sessions: %s", exc)

    try:
        s = server.sessions.get(session_name=TMUX_SESSION)
        log.debug("found session via .get(): %s", s)
        return s
    except Exception as exc:
        log.debug("sessions.get() raised %s: %s", type(exc).__name__, exc)

    # Check by iterating (libtmux API varies)
    for s in server.sessions:
        if s.name == TMUX_SESSION:
            log.debug("found session via iteration: %s", s)
            return s

    log.info("'%s' session not found – creating it", TMUX_SESSION)
    session = server.new_session(
        session_name=TMUX_SESSION,
        window_name=DASHBOARD_WINDOW,
    )
    log.info("created new tmux session: %s", session)
    return session


def create_window(session: Session, window_name: str, cwd: str) -> tuple[int, str]:
    """Create a new tmux window with a split layout.

    Layout (top/bottom):
      Pane 0 (top, ~70%) — claude
      Pane 1 (bottom, ~30%) — shell terminal in worktree

    Returns (window_index, window_name).
    """
    from libtmux.pane import PaneDirection

    log.info("create_window: name=%r cwd=%s", window_name, cwd)
    window = session.new_window(window_name=window_name, start_directory=cwd)

    # Split: create pane below (pane 1) at 30% of window height
    terminal_pane = window.split(
        direction=PaneDirection.Below,
        size="30%",
        start_directory=cwd,
    )
    log.debug("terminal pane created: %s", terminal_pane)

    # Leave focus on pane 0 (where claude will run)
    window.panes[0].select()

    log.info("created window index=%s name=%r (2 panes)", window.index, window.name)
    return int(window.index), window.name


def send_to_window(session: Session, window_index: int, command: str) -> None:
    """Send a command to pane 0 (the claude pane) of a window."""
    log.debug("send_to_window: index=%d cmd=%r", window_index, command)
    for window in session.windows:
        if int(window.index) == window_index:
            pane = window.panes[0]
            log.debug("sending keys to pane %s", pane)
            pane.send_keys(command)
            log.debug("send_keys done")
            return
    raise TmuxError(f"Window index {window_index} not found in session '{session.name}'")


def send_initial_prompt(window_index: int, prompt: str, delay: float = 3.0) -> None:
    """Send an initial prompt to pane 0 after a delay (runs in background).

    Uses a background shell process so we don't block session creation.
    The delay gives claude time to start and render its UI before receiving input.
    """
    import shlex
    import subprocess

    target = f"{TMUX_SESSION}:{window_index}.0"
    log.info("send_initial_prompt: target=%s delay=%.1fs prompt=%r", target, delay, prompt[:80])
    cmd = (
        f"sleep {delay} && "
        f"tmux send-keys -t {shlex.quote(target)} {shlex.quote(prompt)} Enter"
    )
    subprocess.Popen(["bash", "-c", cmd])


def focus_window(session: Session, window_index: int) -> None:
    """Move the current tmux client to the target window."""
    import os
    import subprocess

    target = f"{TMUX_SESSION}:{window_index}"
    log.debug("focus_window: target=%s TMUX=%s", target, os.environ.get("TMUX"))

    if os.environ.get("TMUX"):
        # We're inside tmux — switch-client moves the client to the target window.
        result = subprocess.run(
            ["tmux", "switch-client", "-t", target],
            capture_output=True, text=True,
        )
        log.debug("switch-client exit=%d stderr=%r", result.returncode, result.stderr)
        if result.returncode != 0:
            raise TmuxError(f"tmux switch-client failed: {result.stderr.strip()}")
    else:
        # Not inside tmux — can't steal focus; just select the window so it's
        # active when the user next attaches.
        result = subprocess.run(
            ["tmux", "select-window", "-t", target],
            capture_output=True, text=True,
        )
        log.debug("select-window exit=%d stderr=%r", result.returncode, result.stderr)
        raise TmuxError(
            f"Dashboard is not running inside tmux. "
            f"Run: tmux attach -t {TMUX_SESSION} and navigate to window {window_index}."
        )


def kill_window(session: Session, window_index: int) -> None:
    """Kill a tmux window by index."""
    for window in session.windows:
        if int(window.index) == window_index:
            window.kill()
            return


def is_pane_alive(session: Session, window_index: int) -> bool:
    """Check if the pane in a window is still running a process."""
    for window in session.windows:
        if int(window.index) == window_index:
            try:
                pane = window.panes[0]
                # Check if pane has a running process (pid > 0)
                pid = pane.pane_pid
                if pid:
                    return True
                return False
            except Exception:
                return False
    return False


def list_windows(session: Session) -> list[dict]:
    """Return list of {index, name} for all windows."""
    return [
        {"index": int(w.index), "name": w.name}
        for w in session.windows
    ]


def attach_to_session() -> None:
    """Attach the terminal to the orc tmux session."""
    import os
    import subprocess
    subprocess.run(["tmux", "attach-session", "-t", TMUX_SESSION])

"""Path constants and configuration for orchestrator."""

import logging
import logging.handlers
from pathlib import Path

ORCHESTRATOR_HOME = Path.home() / ".orchestrator"

REPOS_FILE = ORCHESTRATOR_HOME / "repos.json"
SESSIONS_FILE = ORCHESTRATOR_HOME / "sessions.json"
LEARNINGS_FILE = ORCHESTRATOR_HOME / "learnings.md"
WORKTREES_DIR = ORCHESTRATOR_HOME / "worktrees"
LOGS_DIR = ORCHESTRATOR_HOME / "logs"
ORC_LOG_FILE = LOGS_DIR / "orc.log"

TMUX_SESSION = "orc"
DASHBOARD_WINDOW = "dashboard"

_logging_configured = False


def configure_logging() -> None:
    """Set up rotating file logging to ~/.orchestrator/logs/orc.log."""
    global _logging_configured
    if _logging_configured:
        return
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        ORC_LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")
    )
    root = logging.getLogger("orchestrator")
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    _logging_configured = True


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the 'orchestrator' namespace."""
    configure_logging()
    return logging.getLogger(f"orchestrator.{name}")


def ensure_home() -> None:
    """Create ~/.orchestrator directory structure if not present."""
    ORCHESTRATOR_HOME.mkdir(parents=True, exist_ok=True)
    WORKTREES_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    if not REPOS_FILE.exists():
        REPOS_FILE.write_text("[]")

    if not SESSIONS_FILE.exists():
        SESSIONS_FILE.write_text("[]")

    if not LEARNINGS_FILE.exists():
        LEARNINGS_FILE.write_text(
            "# Coding Preferences & Learnings\n\n"
            "_No sessions extracted yet._\n"
        )

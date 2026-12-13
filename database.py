"""SQLite database layer for the Multi-Agent Campus Companion application."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

DB_PATH = Path(__file__).resolve().parent / "campus_companion.db"


def current_timestamp() -> str:
    """Return a clean human-readable local timestamp string."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def get_connection(db_path: Path | str = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection configured with row factory and foreign keys."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str = DB_PATH) -> None:
    """Create all four required SQLite tables if they do not already exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
                project_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT,
                event_name TEXT,
                topic TEXT,
                expected_outcome TEXT,
                status TEXT
            );

            CREATE TABLE IF NOT EXISTS agent_tasks (
                task_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                agent_name TEXT,
                task_description TEXT,
                task_status TEXT,
                output TEXT,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS agent_messages (
                message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                from_agent TEXT,
                to_agent TEXT,
                message_content TEXT,
                created_at TEXT,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS project_results (
                result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                final_plan TEXT,
                reviewer_feedback TEXT,
                created_at TEXT,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );
            """
        )


def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# projects helpers
# ---------------------------------------------------------------------------

def create_project(
    student_name: str,
    event_name: str,
    topic: str,
    expected_outcome: str,
    status: str = "IN_PROGRESS",
    db_path: Path | str = DB_PATH,
) -> int:
    """Insert a new project row and return its generated project_id."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO projects (student_name, event_name, topic, expected_outcome, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (student_name, event_name, topic, expected_outcome, status),
        )
        return int(cursor.lastrowid)


def update_project_status(
    project_id: int,
    status: str,
    db_path: Path | str = DB_PATH,
) -> None:
    """Update the status of an existing project."""
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE projects SET status = ? WHERE project_id = ?",
            (status, project_id),
        )


def get_project(project_id: int, db_path: Path | str = DB_PATH) -> dict[str, Any] | None:
    """Fetch a single project by ID."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        return dict(row) if row else None


def get_all_projects(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """Return all projects ordered newest first."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY project_id DESC"
        ).fetchall()
        return _rows_to_dicts(rows)


# ---------------------------------------------------------------------------
# agent_tasks helpers
# ---------------------------------------------------------------------------

def create_agent_task(
    project_id: int,
    agent_name: str,
    task_description: str,
    task_status: str = "PENDING",
    output: str = "",
    db_path: Path | str = DB_PATH,
) -> int:
    """Insert an agent task row and return its task_id."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO agent_tasks (project_id, agent_name, task_description, task_status, output)
            VALUES (?, ?, ?, ?, ?)
            """,
            (project_id, agent_name, task_description, task_status, output),
        )
        return int(cursor.lastrowid)


def update_agent_task(
    task_id: int,
    task_status: str,
    output: str | None = None,
    db_path: Path | str = DB_PATH,
) -> None:
    """Update task_status and optionally output for an agent task."""
    with get_connection(db_path) as conn:
        if output is None:
            conn.execute(
                "UPDATE agent_tasks SET task_status = ? WHERE task_id = ?",
                (task_status, task_id),
            )
        else:
            conn.execute(
                "UPDATE agent_tasks SET task_status = ?, output = ? WHERE task_id = ?",
                (task_status, output, task_id),
            )


def get_tasks_for_project(
    project_id: int,
    db_path: Path | str = DB_PATH,
) -> list[dict[str, Any]]:
    """Return all tasks associated with a project in creation order."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM agent_tasks WHERE project_id = ? ORDER BY task_id ASC",
            (project_id,),
        ).fetchall()
        return _rows_to_dicts(rows)


def get_all_tasks(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """Return all rows in agent_tasks."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM agent_tasks ORDER BY task_id ASC"
        ).fetchall()
        return _rows_to_dicts(rows)


# ---------------------------------------------------------------------------
# agent_messages helpers
# ---------------------------------------------------------------------------

def log_agent_message(
    project_id: int,
    from_agent: str,
    to_agent: str,
    message_content: str,
    created_at: str | None = None,
    db_path: Path | str = DB_PATH,
) -> int:
    """Record an inter-agent or orchestrator message with timestamp."""
    timestamp = created_at or current_timestamp()
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO agent_messages (project_id, from_agent, to_agent, message_content, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (project_id, from_agent, to_agent, message_content, timestamp),
        )
        return int(cursor.lastrowid)


def get_messages_for_project(
    project_id: int,
    db_path: Path | str = DB_PATH,
) -> list[dict[str, Any]]:
    """Return chronological agent messages for a project."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM agent_messages WHERE project_id = ? ORDER BY message_id ASC",
            (project_id,),
        ).fetchall()
        return _rows_to_dicts(rows)


def get_all_messages(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """Return all rows in agent_messages."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM agent_messages ORDER BY message_id ASC"
        ).fetchall()
        return _rows_to_dicts(rows)


# ---------------------------------------------------------------------------
# project_results helpers
# ---------------------------------------------------------------------------

def save_project_result(
    project_id: int,
    final_plan: str,
    reviewer_feedback: str,
    created_at: str | None = None,
    db_path: Path | str = DB_PATH,
) -> int:
    """Insert a result record for a project and return its result_id."""
    timestamp = created_at or current_timestamp()
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO project_results (project_id, final_plan, reviewer_feedback, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (project_id, final_plan, reviewer_feedback, timestamp),
        )
        return int(cursor.lastrowid)


def get_latest_result_for_project(
    project_id: int,
    db_path: Path | str = DB_PATH,
) -> dict[str, Any] | None:
    """Return the most recent project_results entry for a project."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT * FROM project_results
            WHERE project_id = ?
            ORDER BY result_id DESC
            LIMIT 1
            """,
            (project_id,),
        ).fetchone()
        return dict(row) if row else None


def get_all_results(db_path: Path | str = DB_PATH) -> list[dict[str, Any]]:
    """Return all rows in project_results."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM project_results ORDER BY result_id ASC"
        ).fetchall()
        return _rows_to_dicts(rows)


def reset_database(db_path: Path | str = DB_PATH) -> None:
    """Delete all rows from all 4 tables and reset autoincrement sequences."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            DELETE FROM project_results;
            DELETE FROM agent_messages;
            DELETE FROM agent_tasks;
            DELETE FROM projects;
            DELETE FROM sqlite_sequence;
            """
        )

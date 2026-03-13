"""Write operations for the GitHub org stats database."""

import sqlite3
from typing import Any


def init_db(db_path: str) -> sqlite3.Connection:
    """Create the repo_stats table and indexes if they don't exist, return an open connection."""
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS repo_stats (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            org          TEXT    NOT NULL,
            repo         TEXT    NOT NULL,
            date         TEXT    NOT NULL,
            stars        INTEGER NOT NULL,
            open_issues  INTEGER NOT NULL,
            open_prs     INTEGER NOT NULL,
            forks        INTEGER NOT NULL,
            language     TEXT,
            description  TEXT,
            collected_at TEXT    NOT NULL,
            UNIQUE(org, repo, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_repo_stats_org_date ON repo_stats(org, date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_repo_stats_repo ON repo_stats(org, repo)")
    conn.commit()
    return conn


def upsert_stat(conn: sqlite3.Connection, row: dict[str, Any]) -> None:
    """Insert or update a single repo snapshot using ON CONFLICT upsert semantics."""
    conn.execute(
        """
        INSERT INTO repo_stats (org, repo, date, stars, open_issues, open_prs, forks, language, description, collected_at)
        VALUES (:org, :repo, :date, :stars, :open_issues, :open_prs, :forks, :language, :description, :collected_at)
        ON CONFLICT(org, repo, date) DO UPDATE SET
            stars        = excluded.stars,
            open_issues  = excluded.open_issues,
            open_prs     = excluded.open_prs,
            forks        = excluded.forks,
            language     = excluded.language,
            description  = excluded.description,
            collected_at = excluded.collected_at
        """,
        row,
    )

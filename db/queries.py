"""All database query operations for GitHub org stats."""

import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

BLOCKED_SQL_KEYWORDS = {"drop", "delete", "update", "insert", "alter", "create", "attach", "detach"}


def get_db(db_path: str) -> sqlite3.Connection:
    """Open SQLite database in read-only mode with Row factory."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def today() -> str:
    """Return today's date as YYYY-MM-DD string in UTC."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def n_days_ago(n: int) -> str:
    """Return the date N days ago as YYYY-MM-DD string in UTC."""
    return (datetime.now(timezone.utc) - timedelta(days=n)).strftime("%Y-%m-%d")


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    """Convert a list of sqlite3.Row objects to plain dicts."""
    return [dict(r) for r in rows]


def resolve_date(conn: sqlite3.Connection, org: str, date: str) -> str:
    """Resolve date shortcuts ('latest', 'today', 'yesterday') to YYYY-MM-DD."""
    if date in ("latest", ""):
        row = conn.execute("SELECT MAX(date) as d FROM repo_stats WHERE org = ?", (org,)).fetchone()
        return row["d"] or today()
    if date == "today":
        return today()
    if date == "yesterday":
        return n_days_ago(1)
    return date


def list_repos(db_path: str, org: str, date: str = "latest") -> list[dict[str, Any]]:
    """Return all repos for an org on a given date, sorted by stars."""
    with get_db(db_path) as conn:
        date = resolve_date(conn, org, date)
        return rows_to_dicts(conn.execute(
            "SELECT repo, stars, open_issues, open_prs, forks, language, description "
            "FROM repo_stats WHERE org = ? AND date = ? ORDER BY stars DESC",
            (org, date),
        ).fetchall())


def get_repo_stats(db_path: str, org: str, repo: str, days: int = 30) -> list[dict[str, Any]]:
    """Return daily snapshots for a single repo over the last N days."""
    since = n_days_ago(days)
    with get_db(db_path) as conn:
        return rows_to_dicts(conn.execute(
            "SELECT date, stars, open_issues, open_prs, forks "
            "FROM repo_stats WHERE org = ? AND repo = ? AND date >= ? ORDER BY date",
            (org, repo, since),
        ).fetchall())


def repos_with_most_stars(db_path: str, org: str, top_n: int = 10, date: str = "latest") -> list[dict[str, Any]]:
    """Return top N repos ranked by star count on a given date."""
    with get_db(db_path) as conn:
        date = resolve_date(conn, org, date)
        return rows_to_dicts(conn.execute(
            "SELECT repo, stars, open_issues, open_prs, forks, language "
            "FROM repo_stats WHERE org = ? AND date = ? ORDER BY stars DESC LIMIT ?",
            (org, date, top_n),
        ).fetchall())


def repos_by_star_growth(db_path: str, org: str, days: int = 7, top_n: int = 10) -> list[dict[str, Any]]:
    """Return top N repos ranked by absolute star growth over the last N days."""
    since = n_days_ago(days)
    with get_db(db_path) as conn:
        latest = resolve_date(conn, org, "latest")
        return rows_to_dicts(conn.execute(
            """
            SELECT
                new.repo,
                new.stars AS stars_now,
                old.stars AS stars_then,
                (new.stars - old.stars) AS star_growth
            FROM repo_stats new
            JOIN repo_stats old ON new.org = old.org AND new.repo = old.repo
            WHERE new.org = ?
              AND new.date = ?
              AND old.date = (
                  SELECT MAX(date) FROM repo_stats
                  WHERE org = new.org AND repo = new.repo AND date <= ?
              )
            ORDER BY star_growth DESC LIMIT ?
            """,
            (org, latest, since, top_n),
        ).fetchall())


def repos_with_open_prs_above(db_path: str, org: str, threshold: int = 50, date: str = "latest") -> list[dict[str, Any]]:
    """Return repos whose open PR count exceeds the threshold on a given date."""
    with get_db(db_path) as conn:
        date = resolve_date(conn, org, date)
        return rows_to_dicts(conn.execute(
            "SELECT repo, open_prs, open_issues, stars "
            "FROM repo_stats WHERE org = ? AND date = ? AND open_prs > ? ORDER BY open_prs DESC",
            (org, date, threshold),
        ).fetchall())


def repos_with_open_issues_above(db_path: str, org: str, threshold: int = 100, date: str = "latest") -> list[dict[str, Any]]:
    """Return repos whose open issue count exceeds the threshold on a given date."""
    with get_db(db_path) as conn:
        date = resolve_date(conn, org, date)
        return rows_to_dicts(conn.execute(
            "SELECT repo, open_issues, open_prs, stars "
            "FROM repo_stats WHERE org = ? AND date = ? AND open_issues > ? ORDER BY open_issues DESC",
            (org, date, threshold),
        ).fetchall())


def get_stats_on_date(db_path: str, org: str, repo: str, date: str) -> dict[str, Any]:
    """Return stars, open issues, and open PRs for a repo on a specific date."""
    with get_db(db_path) as conn:
        date = resolve_date(conn, org, date)
        row = conn.execute(
            "SELECT repo, date, stars, open_issues, open_prs, forks, language, description "
            "FROM repo_stats WHERE org = ? AND repo = ? AND date = ?",
            (org, repo, date),
        ).fetchone()
    return dict(row) if row else {"error": f"No data for {org}/{repo} on {date}"}


def compare_repos(db_path: str, org: str, repos: list[str], days: int = 7) -> dict[str, list[dict[str, Any]]]:
    """Return daily stats for multiple repos side-by-side over the last N days."""
    since = n_days_ago(days)
    result = {}
    with get_db(db_path) as conn:
        for repo in repos:
            result[repo] = rows_to_dicts(conn.execute(
                "SELECT date, stars, open_issues, open_prs "
                "FROM repo_stats WHERE org = ? AND repo = ? AND date >= ? ORDER BY date",
                (org, repo, since),
            ).fetchall())
    return result


def search_repos(db_path: str, org: str, query: str, date: str = "latest") -> list[dict[str, Any]]:
    """Search repos whose name or description contains the query string (case-insensitive)."""
    with get_db(db_path) as conn:
        date = resolve_date(conn, org, date)
        like = f"%{query}%"
        return rows_to_dicts(conn.execute(
            "SELECT repo, stars, open_issues, open_prs, language, description "
            "FROM repo_stats WHERE org = ? AND date = ? "
            "AND (repo LIKE ? OR description LIKE ?) ORDER BY stars DESC",
            (org, date, like, like),
        ).fetchall())


def get_org_summary(db_path: str, org: str, date: str = "latest") -> dict[str, Any]:
    """Return aggregate totals for the entire org on a given date."""
    with get_db(db_path) as conn:
        date = resolve_date(conn, org, date)
        row = conn.execute(
            "SELECT COUNT(*) as total_repos, SUM(stars) as total_stars, "
            "SUM(open_issues) as total_open_issues, SUM(open_prs) as total_open_prs, "
            "SUM(forks) as total_forks, ? as date "
            "FROM repo_stats WHERE org = ? AND date = ?",
            (date, org, date),
        ).fetchone()
    return dict(row) if row else {"error": f"No data for '{org}'"}


def custom_query(db_path: str, org: str, sql_where: str, date: str = "latest") -> list[dict[str, Any]]:
    """Run a filtered read-only query with a custom SQL WHERE clause."""
    if any(kw in sql_where.lower() for kw in BLOCKED_SQL_KEYWORDS):
        return [{"error": "Blocked SQL keyword in query"}]
    with get_db(db_path) as conn:
        date = resolve_date(conn, org, date)
        rows = conn.execute(
            f"SELECT repo, stars, open_issues, open_prs, language, description "  # noqa: S608
            f"FROM repo_stats WHERE org = ? AND date = ? AND ({sql_where}) ORDER BY stars DESC",
            (org, date),
        ).fetchall()
    return rows_to_dicts(rows)

"""MCP server exposing GitHub org stats as queryable tools."""

import argparse
import os
from typing import Any

from dotenv import load_dotenv
from fastmcp import FastMCP

import db.queries as queries

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "./data/github_stats.db")

mcp = FastMCP("gh-stats")


@mcp.tool()
def list_repos(org: str, date: str = "latest") -> list[dict[str, Any]]:
    """List all repos with their latest stats."""
    return queries.list_repos(DB_PATH, org, date)


@mcp.tool()
def get_repo_stats(org: str, repo: str, days: int = 30) -> list[dict[str, Any]]:
    """Return daily snapshots for a single repo over the last N days."""
    return queries.get_repo_stats(DB_PATH, org, repo, days)


@mcp.tool()
def repos_with_most_stars(org: str, top_n: int = 10, date: str = "latest") -> list[dict[str, Any]]:
    """Return top N repositories ranked by star count on a given date."""
    return queries.repos_with_most_stars(DB_PATH, org, top_n, date)


@mcp.tool()
def repos_by_star_growth(org: str, days: int = 7, top_n: int = 10) -> list[dict[str, Any]]:
    """Return top N repos ranked by absolute star growth over the last N days."""
    return queries.repos_by_star_growth(DB_PATH, org, days, top_n)


@mcp.tool()
def repos_with_open_prs_above(org: str, threshold: int = 50, date: str = "latest") -> list[dict[str, Any]]:
    """Return repos whose open PR count exceeds the given threshold on a given date."""
    return queries.repos_with_open_prs_above(DB_PATH, org, threshold, date)


@mcp.tool()
def repos_with_open_issues_above(org: str, threshold: int = 100, date: str = "latest") -> list[dict[str, Any]]:
    """Return repos whose open issue count exceeds the given threshold on a given date."""
    return queries.repos_with_open_issues_above(DB_PATH, org, threshold, date)


@mcp.tool()
def get_stats_on_date(org: str, repo: str, date: str) -> dict[str, Any]:
    """Return stars, open issues, and open PRs for a repo on a specific date."""
    return queries.get_stats_on_date(DB_PATH, org, repo, date)


@mcp.tool()
def compare_repos(org: str, repos: list[str], days: int = 7) -> dict[str, list[dict[str, Any]]]:
    """Return daily stats for multiple repos side-by-side over the last N days."""
    return queries.compare_repos(DB_PATH, org, repos, days)


@mcp.tool()
def search_repos(org: str, query: str, date: str = "latest") -> list[dict[str, Any]]:
    """Search repos whose name or description contains the query string (case-insensitive)."""
    return queries.search_repos(DB_PATH, org, query, date)


@mcp.tool()
def get_org_summary(org: str, date: str = "latest") -> dict[str, Any]:
    """Return aggregate totals for the entire org on a given date."""
    return queries.get_org_summary(DB_PATH, org, date)


@mcp.tool()
def custom_query(org: str, sql_where: str, date: str = "latest") -> list[dict[str, Any]]:
    """Run a filtered read-only query with a custom SQL WHERE clause."""
    return queries.custom_query(DB_PATH, org, sql_where, date)


def main() -> None:
    """Parse CLI arguments and start the MCP server."""
    global DB_PATH
    parser = argparse.ArgumentParser(description="GitHub stats MCP server")
    parser.add_argument("--db", default=os.getenv("DB_PATH", "./data/github_stats.db"))
    args = parser.parse_args()
    DB_PATH = args.db
    mcp.run()


if __name__ == "__main__":
    main()

"""Daily collector of GitHub org repository statistics."""

import argparse
import re
import time
from datetime import datetime, timezone
from typing import Any

import requests
from dotenv import load_dotenv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import db.writer as writer

load_dotenv()

GITHUB_API = "https://api.github.com"


def get_headers(token: str | None) -> dict[str, str]:
    """Build GitHub API request headers, optionally including a Bearer token."""
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def get_all_public_repos(org: str, headers: dict[str, str]) -> list[dict[str, Any]]:
    """Fetch all public repos for an org."""
    repos = []
    page = 1
    while True:
        resp = _get_with_retry(
            f"{GITHUB_API}/orgs/{org}/repos",
            headers=headers,
            params={"type": "public", "per_page": 100, "page": page},
        )
        batch = resp.json()
        if not batch:
            break
        repos.extend(batch)
        page += 1
    return repos


def get_open_pr_count(org: str, repo: str, headers: dict[str, str]) -> int:
    """Get open PR count via Link header pagination trick."""
    resp = _get_with_retry(
        f"{GITHUB_API}/repos/{org}/{repo}/pulls",
        headers=headers,
        params={"state": "open", "per_page": 1},
    )
    link = resp.headers.get("Link", "")
    if 'rel="last"' in link:
        for part in link.split(","):
            if 'rel="last"' in part:
                match = re.search(r"page=(\d+)", part)
                if match:
                    return int(match.group(1))
    items = resp.json()
    return len(items)


def _get_with_retry(url: str, headers: dict[str, str], params: dict | None = None) -> requests.Response:
    """GET with exponential backoff on rate limit."""
    for attempt in range(5):
        resp = requests.get(url, headers=headers, params=params, timeout=30)
        if resp.status_code == 200:
            return resp
        if resp.status_code in (403, 429):
            reset = int(resp.headers.get("X-RateLimit-Reset", time.time() + 60))
            wait = max(reset - int(time.time()), 1) + 2 ** attempt
            print(f"Rate limited. Waiting {wait}s...")
            time.sleep(wait)
        else:
            resp.raise_for_status()
    raise RuntimeError(f"Failed to GET {url} after retries")


def collect(org: str, db_path: str, token: str | None) -> None:
    """Fetch today's stats for all public repos in an org and upsert them into SQLite."""
    headers = get_headers(token)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    collected_at = datetime.now(timezone.utc).isoformat()

    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)
    conn = writer.init_db(db_path)

    print(f"Fetching public repos for {org}...")
    repos = get_all_public_repos(org, headers)
    print(f"Found {len(repos)} repos. Collecting stats...")

    for i, repo_data in enumerate(repos, 1):
        repo_name = repo_data["name"]
        stars = repo_data["stargazers_count"]
        forks = repo_data["forks_count"]
        language = repo_data.get("language")
        description = repo_data.get("description")

        open_prs = get_open_pr_count(org, repo_name, headers)
        # open_issues_count includes PRs — subtract to get pure issues
        open_issues = max(repo_data["open_issues_count"] - open_prs, 0)

        writer.upsert_stat(conn, {
            "org": org,
            "repo": repo_name,
            "date": today,
            "stars": stars,
            "open_issues": open_issues,
            "open_prs": open_prs,
            "forks": forks,
            "language": language,
            "description": description,
            "collected_at": collected_at,
        })

        print(f"[{i}/{len(repos)}] {repo_name}: ⭐{stars} issues={open_issues} prs={open_prs}")
        time.sleep(0.3)

    conn.commit()
    conn.close()
    print(f"\nDone. Data saved to {db_path}")


def main() -> None:
    """Parse CLI arguments and run the collector."""
    parser = argparse.ArgumentParser(description="Collect GitHub org repo stats")
    parser.add_argument("--org", default=os.getenv("GITHUB_ORG"), required=not os.getenv("GITHUB_ORG"))
    parser.add_argument("--db", default=os.getenv("DB_PATH", "./data/github_stats.db"))
    parser.add_argument("--token", default=os.getenv("GITHUB_TOKEN"))
    args = parser.parse_args()

    collect(args.org, args.db, args.token)


if __name__ == "__main__":
    main()

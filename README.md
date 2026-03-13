# gh-stats-mcp

Daily tracker for GitHub organization repository statistics with an AI-powered CLI chat assistant.

## What it does

- Collects daily snapshots of stars, open issues, and open PRs for all public repos in a GitHub org
- Stores data in a local SQLite database (one row per repo per day)
- Exposes the data as an MCP server
- Provides a CLI chat assistant powered by a local Ollama model

## Architecture

```
GitHub API
    │
    ▼
collector/collect.py  ──►  data/github_stats.db
                                    │
                      ┌─────────────┴─────────────┐
                      ▼                           ▼
             mcp_server/server.py            chat.py
             (MCP tools for Claude)     (CLI chat via Ollama)
                      │
                  db/queries.py  ◄──── shared query layer
```

## Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/)
- [Ollama](https://ollama.com) with `llama3.1:8b` (for CLI chat)
- GitHub personal access token (for collecting real data)

## Setup

```bash
git clone https://github.com/your-username/gh-stats-mcp
cd gh-stats-mcp
uv sync
cp .env.example .env  # fill in GITHUB_TOKEN and GITHUB_ORG
```

## Usage

### 1. Collect data from GitHub

```bash
uv run python collector/collect.py --org openai
```

### 2. Start CLI chat

```bash
ollama pull llama3.1:8b
uv run python chat.py --org openai --model llama3.1:8b
```

Example questions:
- Which repos have more than 100 open pull requests?
- Which repo gained the most stars in the last 2 days?
- How many open issues did tiktoken have yesterday?
- Show me a summary of the openai org
- Compare whisper and CLIP over the last 7 days

### 3. Start MCP server

```bash
uv run python mcp_server/server.py --db ./data/github_stats.db
```

## Automated collection (GitHub Actions)

The workflow at `.github/workflows/collect.yml` runs daily at 02:00 UTC.

Required repository secrets:
- `GITHUB_ORG` — organization to track (e.g. `openai`)

`GITHUB_TOKEN` is provided automatically by GitHub Actions.

## Project structure

```
gh-stats-mcp/
├── collector/
│   └── collect.py          # fetches GitHub API and upserts into SQLite
├── db/
│   ├── queries.py          # read-only SQL query functions (shared by server and chat)
│   └── writer.py           # write operations (init_db, upsert_stat)
├── mcp_server/
│   └── server.py           # FastMCP server exposing 11 query tools
├── chat.py                 # Ollama-powered CLI chat with tool calling
├── data/
│   └── github_stats.db     # SQLite database (auto-created on first run)
├── .github/
│   └── workflows/
│       └── collect.yml     # daily cron job
├── pyproject.toml
└── .env.example
```

## Available MCP tools

| Tool | Description |
|---|---|
| `list_repos` | All repos with latest stats |
| `get_repo_stats` | Daily history for one repo |
| `repos_with_most_stars` | Top N repos by star count |
| `repos_by_star_growth` | Repos with most star growth in N days |
| `repos_with_open_prs_above` | Repos exceeding a PR threshold |
| `repos_with_open_issues_above` | Repos exceeding an issues threshold |
| `get_stats_on_date` | Stats for a repo on a specific date |
| `compare_repos` | Side-by-side comparison of multiple repos |
| `search_repos` | Search by repo name or description |
| `get_org_summary` | Aggregate totals for the whole org |
| `custom_query` | Filtered query with a custom WHERE clause |

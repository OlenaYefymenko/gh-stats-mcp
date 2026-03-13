"""CLI chat assistant powered by Ollama with GitHub org stats tools."""

import argparse
import json
import os
from typing import Any

from dotenv import load_dotenv
import ollama

import db.queries as queries

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "./data/github_stats.db")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

def _coerce_args(args: dict[str, Any]) -> dict[str, Any]:
    """Coerce string values to int for known integer parameters."""
    int_params = {"days", "top_n", "threshold"}
    return {k: int(v) if k in int_params and isinstance(v, str) else v for k, v in args.items()}


def call_tool(name: str, args: dict[str, Any]) -> str:
    """Dispatch a tool call by name, execute it against the DB, and return JSON result."""
    args = _coerce_args(args)
    tools = {
        "list_repos":                 lambda: queries.list_repos(DB_PATH, **args),
        "get_repo_stats":             lambda: queries.get_repo_stats(DB_PATH, **args),
        "repos_with_most_stars":      lambda: queries.repos_with_most_stars(DB_PATH, **args),
        "repos_by_star_growth":       lambda: queries.repos_by_star_growth(DB_PATH, **args),
        "repos_with_open_prs_above":  lambda: queries.repos_with_open_prs_above(DB_PATH, **args),
        "repos_with_open_issues_above": lambda: queries.repos_with_open_issues_above(DB_PATH, **args),
        "get_stats_on_date":          lambda: queries.get_stats_on_date(DB_PATH, **args),
        "compare_repos":              lambda: queries.compare_repos(DB_PATH, **args),
        "search_repos":               lambda: queries.search_repos(DB_PATH, **args),
        "get_org_summary":            lambda: queries.get_org_summary(DB_PATH, **args),
        "custom_query":               lambda: queries.custom_query(DB_PATH, **args),
    }
    fn = tools.get(name)
    if fn is None:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        return json.dumps(fn(), ensure_ascii=False, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc)})


# ---------------------------------------------------------------------------
# Ollama tool schemas
# ---------------------------------------------------------------------------

TOOLS = [
    {"type": "function", "function": {
        "name": "list_repos",
        "description": "List all tracked repositories with latest stats",
        "parameters": {"type": "object", "required": ["org"], "properties": {
            "org": {"type": "string"},
            "date": {"type": "string", "default": "latest"},
        }},
    }},
    {"type": "function", "function": {
        "name": "get_repo_stats",
        "description": "Daily stats for a single repo over N days",
        "parameters": {"type": "object", "required": ["org", "repo"], "properties": {
            "org": {"type": "string"},
            "repo": {"type": "string"},
            "days": {"type": "integer", "default": 30},
        }},
    }},
    {"type": "function", "function": {
        "name": "repos_with_most_stars",
        "description": "Top N repos by star count",
        "parameters": {"type": "object", "required": ["org"], "properties": {
            "org": {"type": "string"},
            "top_n": {"type": "integer", "default": 10},
            "date": {"type": "string", "default": "latest"},
        }},
    }},
    {"type": "function", "function": {
        "name": "repos_by_star_growth",
        "description": "Repos ranked by star growth over last N days",
        "parameters": {"type": "object", "required": ["org"], "properties": {
            "org": {"type": "string"},
            "days": {"type": "integer", "default": 7},
            "top_n": {"type": "integer", "default": 10},
        }},
    }},
    {"type": "function", "function": {
        "name": "repos_with_open_prs_above",
        "description": "Repos where open PR count exceeds threshold",
        "parameters": {"type": "object", "required": ["org"], "properties": {
            "org": {"type": "string"},
            "threshold": {"type": "integer", "default": 50},
            "date": {"type": "string", "default": "latest"},
        }},
    }},
    {"type": "function", "function": {
        "name": "repos_with_open_issues_above",
        "description": "Repos where open issue count exceeds threshold",
        "parameters": {"type": "object", "required": ["org"], "properties": {
            "org": {"type": "string"},
            "threshold": {"type": "integer", "default": 100},
            "date": {"type": "string", "default": "latest"},
        }},
    }},
    {"type": "function", "function": {
        "name": "get_stats_on_date",
        "description": "Stats for a repo on a specific date. Use 'yesterday' or 'today' as shortcuts.",
        "parameters": {"type": "object", "required": ["org", "repo", "date"], "properties": {
            "org": {"type": "string"},
            "repo": {"type": "string"},
            "date": {"type": "string"},
        }},
    }},
    {"type": "function", "function": {
        "name": "compare_repos",
        "description": "Compare multiple repos side-by-side over N days",
        "parameters": {"type": "object", "required": ["org", "repos"], "properties": {
            "org": {"type": "string"},
            "repos": {"type": "array", "items": {"type": "string"}},
            "days": {"type": "integer", "default": 7},
        }},
    }},
    {"type": "function", "function": {
        "name": "search_repos",
        "description": "Search repos by name or description keyword",
        "parameters": {"type": "object", "required": ["org", "query"], "properties": {
            "org": {"type": "string"},
            "query": {"type": "string"},
            "date": {"type": "string", "default": "latest"},
        }},
    }},
    {"type": "function", "function": {
        "name": "get_org_summary",
        "description": "Aggregate statistics for the whole organization",
        "parameters": {"type": "object", "required": ["org"], "properties": {
            "org": {"type": "string"},
            "date": {"type": "string", "default": "latest"},
        }},
    }},
    {"type": "function", "function": {
        "name": "custom_query",
        "description": "Filtered query with a custom SQL WHERE clause (read-only)",
        "parameters": {"type": "object", "required": ["org", "sql_where"], "properties": {
            "org": {"type": "string"},
            "sql_where": {"type": "string"},
            "date": {"type": "string", "default": "latest"},
        }},
    }},
]


# ---------------------------------------------------------------------------
# Chat loop
# ---------------------------------------------------------------------------

def chat(org: str, model: str) -> None:
    """Run the interactive CLI chat loop with Ollama tool calling against org stats."""
    client = ollama.Client(host=OLLAMA_HOST)
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                f"You are a helpful assistant that answers questions about GitHub organization '{org}' "
                "repository statistics. You have tools to query a local database with real data.\n\n"
                "RULES:\n"
                "1. ALWAYS call a tool first before answering any question about stats.\n"
                "2. After receiving tool results, use ONLY the data from those results in your answer.\n"
                "3. NEVER say there is no data or the list is empty unless the tool returned an empty list [].\n"
                "4. If the tool returned results, list them explicitly with names and numbers.\n"
                "5. Answer in the same language the user used.\n"
                "6. Tool results are ALWAYS real data from the database. Never doubt or ignore them."
            ),
        }
    ]

    print(f"GitHub Stats Chat — org: {org} | model: {model}")
    print("Type 'quit' to exit.\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if user_input.lower() in ("quit", "exit", "q"):
            print("Bye!")
            break
        if not user_input:
            continue

        messages.append({"role": "user", "content": user_input})

        # agentic loop — up to 5 tool call rounds
        for _ in range(5):
            response = client.chat(model=model, messages=messages, tools=TOOLS)
            msg = response.message

            if msg.tool_calls:
                print(f"  [calling tools: {', '.join(tc.function.name for tc in msg.tool_calls)}]")
                messages.append({
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.function.name,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": dict(tc.function.arguments),
                            },
                        }
                        for tc in msg.tool_calls
                    ],
                })
                for tc in msg.tool_calls:
                    result = call_tool(tc.function.name, dict(tc.function.arguments))
                    messages.append({
                        "role": "tool",
                        "content": result,
                        "name": tc.function.name,
                    })
            else:
                print(f"\nAssistant: {msg.content}\n")
                messages.append({"role": "assistant", "content": msg.content})
                break


def main() -> None:
    """Parse CLI arguments and start the chat assistant."""
    global DB_PATH
    parser = argparse.ArgumentParser(description="CLI chat assistant for GitHub org stats")
    parser.add_argument("--org", default=os.getenv("GITHUB_ORG", "openai"))
    parser.add_argument("--db", default=os.getenv("DB_PATH", "./data/github_stats.db"))
    parser.add_argument("--model", default=os.getenv("OLLAMA_MODEL", "llama3.2"))
    args = parser.parse_args()

    DB_PATH = args.db
    chat(args.org, args.model)


if __name__ == "__main__":
    main()

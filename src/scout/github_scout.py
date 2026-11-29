#!/usr/bin/env python3
"""Find recently created repositories with strong average star velocity."""

import argparse
from datetime import date, datetime, time, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import tempfile

from dotenv import load_dotenv
import requests


ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "seen_repos.json"
TOPICS = ("ai", "llm", "ai-agents", "mcp")
SEARCH_URL = "https://api.github.com/search/repositories"


def load_seen(path):
    if not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or any(type(item) is not int or item <= 0 for item in data):
        raise ValueError("seen repository state must be a JSON array of positive integer IDs")
    return set(data)


def search(token, since, as_of, topics=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    results = {}
    for topic in topics or TOPICS:
        response = requests.get(
            SEARCH_URL,
            headers=headers,
            params={
                "q": f"topic:{topic} created:>{since.isoformat()} created:<{(as_of + timedelta(days=1)).isoformat()}",
                "sort": "stars",
                "order": "desc",
                "per_page": 100,
                "page": 1,
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("incomplete_results"):
            raise ValueError(f"GitHub returned incomplete results for topic {topic}")
        for repo in payload["items"]:
            results[repo["id"]] = repo
    return results.values()


def candidates(repos, seen, as_of):
    end = datetime.combine(as_of + timedelta(days=1), time.min, tzinfo=timezone.utc)
    selected = []
    for repo in repos:
        if repo["id"] in seen:
            continue
        created = datetime.fromisoformat(repo["created_at"].replace("Z", "+00:00"))
        age_days = max((end - created).total_seconds() / 86400, 1)
        selected.append({
            "id": repo["id"],
            "full_name": repo["full_name"],
            "html_url": repo["html_url"],
            "description": repo["description"],
            "created_at": repo["created_at"],
            "stars": repo["stargazers_count"],
            "stars_per_day": round(repo["stargazers_count"] / age_days, 2),
            "language": repo["language"],
            "topics": sorted(repo.get("topics") or []),
        })
    return sorted(selected, key=lambda repo: (-repo["stars_per_day"], -repo["stars"], repo["id"]))


def save_seen(path, ids):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(sorted(ids), handle, indent=2)
            handle.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", type=date.fromisoformat, help="exclusive creation date (default: seven days before --as-of)")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(timezone.utc).date(), help="inclusive UTC date (default: today)")
    parser.add_argument("--limit", type=int, default=20, help="maximum number of candidates (default: 20)")
    parser.add_argument("--mark-seen", action="store_true", help="persist emitted IDs after a successful scan")
    args = parser.parse_args(argv)
    since = args.since or args.as_of - timedelta(days=7)
    if since >= args.as_of or args.limit < 1:
        parser.error("--since must precede --as-of and --limit must be positive")

    load_dotenv(ROOT / ".env")
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is required; set it in .env", file=sys.stderr)
        return 1
    try:
        seen = load_seen(STATE)
        selected = candidates(search(token, since, args.as_of), seen, args.as_of)[:args.limit]
        if args.mark_seen:
            save_seen(STATE, seen | {repo["id"] for repo in selected})
        print(json.dumps(selected, indent=2, ensure_ascii=False))
    except (requests.RequestException, ValueError, KeyError, TypeError, OSError) as exc:
        print(f"Scout failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

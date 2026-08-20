#!/usr/bin/env python3
"""Create a daily GitHub briefing and optionally publish it to Notion."""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
import textwrap
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "daily-briefings"
DEFAULT_NOTION_DATABASE_ID = "0543b4fd0b9445b091bd836a7a8d7ce4"


def run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    return proc.returncode, proc.stdout.strip()


def gh_json(endpoint: str, *, params: dict[str, str] | None = None) -> Any:
    cmd = ["gh", "api", endpoint]
    for key, value in (params or {}).items():
        cmd.extend(["-f", f"{key}={value}"])
    code, out = run(cmd)
    if code != 0:
        return {"error": out}
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"error": out}


def gh_search(query: str, limit: int = 20) -> list[dict[str, Any]]:
    data = gh_json(
        "search/issues",
        params={"q": query, "sort": "updated", "order": "desc", "per_page": str(limit)},
    )
    if isinstance(data, dict) and "items" in data:
        return data["items"]
    return []


def item_line(item: dict[str, Any]) -> str:
    repo = item.get("repository_url", "").rsplit("/", 2)[-2:]
    repo_name = "/".join(repo) if repo else "unknown/repo"
    title = item.get("title", "(untitled)")
    number = item.get("number", "?")
    url = item.get("html_url", "")
    updated = item.get("updated_at", "")
    return f"- [{repo_name}#{number}]({url}) - {title} _(updated {updated})_"


def section(title: str, lines: list[str]) -> str:
    body = "\n".join(lines) if lines else "- Nothing found."
    return f"## {title}\n{body}\n"


def build_briefing() -> tuple[str, dict[str, str]]:
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    user_data = gh_json("user")
    login = user_data.get("login") if isinstance(user_data, dict) else None

    if not login:
        body = textwrap.dedent(
            f"""\
            # {today} Daily Briefing

            ## GitHub
            - Could not determine the authenticated GitHub user.
            - Run `gh auth status` to check credentials.
            """
        )
        props = {
            "status": "Needs Attention",
            "attention": "__YES__",
            "priorities": "Fix GitHub CLI authentication for the daily briefing cron job.",
            "github": "GitHub user lookup failed.",
            "questions": "Is gh authenticated in the cron environment?",
        }
        return body, props

    queries = {
        "PRs Authored By You": f"is:pr is:open author:{login} archived:false",
        "Review Requests": f"is:pr is:open review-requested:{login} archived:false",
        "PRs Involving You": f"is:pr is:open involves:{login} archived:false",
        "Issues Involving You": f"is:issue is:open involves:{login} archived:false",
    }
    results = {name: gh_search(query) for name, query in queries.items()}

    updated_since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).isoformat()
    recent = gh_search(f"involves:{login} updated:>={updated_since} archived:false", limit=30)

    lines = [f"# {today} Daily Briefing", ""]
    lines.append(f"Generated at {dt.datetime.now(dt.timezone.utc).isoformat()} UTC for GitHub user `{login}`.\n")
    lines.append(section("What Changed Recently", [item_line(item) for item in recent[:15]]))
    for name, items in results.items():
        lines.append(section(name, [item_line(item) for item in items[:15]]))
    lines.append(
        textwrap.dedent(
            """\
            ## Running Work
            - Check local/CI jobs manually if needed; this script tracks GitHub state but does not inspect every machine process.

            ## Needs Attention Today
            - Review anything in Review Requests.
            - Check recently updated items where your response is likely blocking progress.

            ## Next Steps
            - Triage review requests first.
            - Then work through authored PRs and involved issues by most recent activity.
            """
        )
    )

    attention = bool(results["Review Requests"])
    highlights = (
        f"{len(results['Review Requests'])} review request(s), "
        f"{len(results['PRs Authored By You'])} authored open PR(s), "
        f"{len(results['Issues Involving You'])} open involved issue(s)."
    )
    props = {
        "status": "Needs Attention" if attention else "Ready",
        "attention": "__YES__" if attention else "__NO__",
        "priorities": "Review requested PRs first; then triage recently updated involved issues and authored PRs.",
        "github": highlights,
        "questions": "Add calendar/email connectors separately if those should be included in this cron-generated brief.",
    }
    return "\n".join(lines), props


def notion_blocks(markdown: str) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            blocks.append({"object": "block", "type": "heading_1", "heading_1": {"rich_text": [{"type": "text", "text": {"content": line[2:][:2000]}}]}})
        elif line.startswith("## "):
            blocks.append({"object": "block", "type": "heading_2", "heading_2": {"rich_text": [{"type": "text", "text": {"content": line[3:][:2000]}}]}})
        elif line.startswith("- "):
            blocks.append({"object": "block", "type": "bulleted_list_item", "bulleted_list_item": {"rich_text": [{"type": "text", "text": {"content": line[2:][:2000]}}]}})
        else:
            blocks.append({"object": "block", "type": "paragraph", "paragraph": {"rich_text": [{"type": "text", "text": {"content": line[:2000]}}]}})
        if len(blocks) >= 90:
            blocks.append({"object": "block", "type": "paragraph", "paragraph": {"rich_text": [{"type": "text", "text": {"content": "Brief truncated for Notion block limit; see local Markdown file for full details."}}]}})
            break
    return blocks


def publish_to_notion(title: str, markdown: str, props: dict[str, str]) -> str | None:
    token = os.environ.get("NOTION_TOKEN")
    if not token:
        return None

    database_id = os.environ.get("NOTION_DATABASE_ID", DEFAULT_NOTION_DATABASE_ID)
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    payload = {
        "parent": {"database_id": database_id},
        "properties": {
            "Briefing": {"title": [{"text": {"content": title}}]},
            "Date": {"date": {"start": today}},
            "Status": {"select": {"name": props["status"]}},
            "Focus": {"multi_select": [{"name": "GitHub"}, {"name": "Next Steps"}]},
            "Attention Needed": {"checkbox": props["attention"] == "__YES__"},
            "Top Priorities": {"rich_text": [{"text": {"content": props["priorities"][:2000]}}]},
            "GitHub Highlights": {"rich_text": [{"text": {"content": props["github"][:2000]}}]},
            "Open Questions": {"rich_text": [{"text": {"content": props["questions"][:2000]}}]},
        },
        "children": notion_blocks(markdown),
    }
    request = urllib.request.Request(
        "https://api.notion.com/v1/pages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Notion-Version": "2022-06-28",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
            return data.get("url")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Notion publish failed: HTTP {exc.code}: {detail}") from exc


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    markdown, props = build_briefing()
    out_file = OUT_DIR / f"{today}.md"
    out_file.write_text(markdown + "\n", encoding="utf-8")

    title = f"{today} Daily Briefing"
    notion_url = publish_to_notion(title, markdown, props)
    print(f"Wrote {out_file}")
    if notion_url:
        print(f"Published {notion_url}")
    else:
        print("Skipped Notion publish: NOTION_TOKEN is not set.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)

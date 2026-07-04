#!/usr/bin/env python3
"""
jira_client.py - Jira REST API client for RevOps task management

Usage:
    JIRA_API_TOKEN=<token> uv run --project <SKILL_DIR> python <SKILL_DIR>/scripts/jira_client.py <command> [options]

Commands:
    read    --issue KEY
    search  --query TEXT [--status STATUS] [--assignee EMAIL]
    create  --summary TEXT --description TEXT [--parent KEY] [--priority P] [--assignee EMAIL]
    update  --issue KEY [--comment TEXT] [--description TEXT] [--status STATUS]
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
import requests
from requests.auth import HTTPBasicAuth

JIRA_BASE = "https://snowflake.atlassian.net"
JIRA_EMAIL = "michael.lemke@snowflake.com"
DEFAULT_PROJECT = "REVOPS"
DEFAULT_ASSIGNEE = "michael.lemke@snowflake.com"


def get_auth():
    token = os.environ.get("JIRA_API_TOKEN", "").strip()
    if not token:
        print("ERROR: JIRA_API_TOKEN environment variable is not set.", file=sys.stderr)
        print("Store it with: cortex secret store JIRA_API_TOKEN --value '<token>'", file=sys.stderr)
        sys.exit(1)
    return HTTPBasicAuth(JIRA_EMAIL, token)


def api_get(path, params=None):
    resp = requests.get(
        f"{JIRA_BASE}/rest/api/3{path}",
        auth=get_auth(),
        headers={"Accept": "application/json"},
        params=params,
    )
    if resp.status_code == 401:
        print("ERROR: Authentication failed. Check your JIRA_API_TOKEN.", file=sys.stderr)
        sys.exit(1)
    if not resp.ok:
        print(f"ERROR {resp.status_code}: {resp.text}", file=sys.stderr)
        sys.exit(1)
    return resp.json()


def api_post(path, body):
    resp = requests.post(
        f"{JIRA_BASE}/rest/api/3{path}",
        auth=get_auth(),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        json=body,
    )
    if resp.status_code == 401:
        print("ERROR: Authentication failed. Check your JIRA_API_TOKEN.", file=sys.stderr)
        sys.exit(1)
    if not resp.ok:
        print(f"ERROR {resp.status_code}: {resp.text}", file=sys.stderr)
        sys.exit(1)
    return resp.json() if resp.content else {}


def api_put(path, body):
    resp = requests.put(
        f"{JIRA_BASE}/rest/api/3{path}",
        auth=get_auth(),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        json=body,
    )
    if resp.status_code == 401:
        print("ERROR: Authentication failed. Check your JIRA_API_TOKEN.", file=sys.stderr)
        sys.exit(1)
    if not resp.ok:
        print(f"ERROR {resp.status_code}: {resp.text}", file=sys.stderr)
        sys.exit(1)


def text_to_adf(text: str) -> dict:
    """Convert plain text to Atlassian Document Format."""
    paragraphs = []
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("- [ ]") or stripped.startswith("- [x]"):
            checked = stripped.startswith("- [x]")
            content = stripped[5:].strip() if checked else stripped[5:].strip()
            paragraphs.append({
                "type": "taskItem",
                "attrs": {"localId": str(len(paragraphs)), "state": "DONE" if checked else "TODO"},
                "content": [{"type": "text", "text": content}] if content else []
            })
        elif stripped.startswith("- ") or stripped.startswith("* "):
            content = stripped[2:].strip()
            paragraphs.append({
                "type": "bulletList",
                "content": [{
                    "type": "listItem",
                    "content": [{"type": "paragraph", "content": [{"type": "text", "text": content}]}]
                }]
            })
        elif stripped.startswith("**") and stripped.endswith("**"):
            # Bold header-like line
            inner = stripped.strip("*")
            paragraphs.append({
                "type": "paragraph",
                "content": [{"type": "text", "text": inner, "marks": [{"type": "strong"}]}]
            })
        elif stripped == "":
            pass  # skip blank lines — they're spacing
        else:
            paragraphs.append({
                "type": "paragraph",
                "content": [{"type": "text", "text": stripped}]
            })
    return {"type": "doc", "version": 1, "content": paragraphs if paragraphs else [{"type": "paragraph", "content": []}]}


def format_issue(issue: dict, verbose: bool = True) -> str:
    key = issue.get("key", "")
    fields = issue.get("fields", {})
    summary = fields.get("summary", "")
    status = fields.get("status", {}).get("name", "")
    assignee = fields.get("assignee") or {}
    assignee_name = assignee.get("emailAddress", assignee.get("displayName", "Unassigned"))
    priority = fields.get("priority", {}).get("name", "")
    issue_type = fields.get("issuetype", {}).get("name", "")
    parent = fields.get("parent", {})
    parent_key = parent.get("key", "") if parent else ""

    lines = [
        f"┌─ {key}: {summary}",
        f"│  Type: {issue_type}  │  Status: {status}  │  Priority: {priority}",
        f"│  Assignee: {assignee_name}",
    ]
    if parent_key:
        lines.append(f"│  Parent: {parent_key}")

    if verbose:
        desc = fields.get("description")
        if desc and isinstance(desc, dict):
            # Extract text from ADF
            raw = _extract_text_from_adf(desc)
            if raw:
                lines.append("│")
                lines.append("│  Description:")
                for dline in raw.split("\n")[:20]:
                    lines.append(f"│    {dline}")

        subtasks = fields.get("subtasks", [])
        if subtasks:
            lines.append("│")
            lines.append(f"│  Subtasks ({len(subtasks)}):")
            for sub in subtasks:
                sub_key = sub.get("key", "")
                sub_summary = sub.get("fields", {}).get("summary", "")
                sub_status = sub.get("fields", {}).get("status", {}).get("name", "")
                lines.append(f"│    [{sub_status}] {sub_key}: {sub_summary}")

    lines.append(f"└─ URL: {JIRA_BASE}/browse/{key}")
    return "\n".join(lines)


def _extract_text_from_adf(node: dict) -> str:
    """Recursively extract plain text from ADF nodes."""
    if not isinstance(node, dict):
        return ""
    node_type = node.get("type", "")
    if node_type == "text":
        return node.get("text", "")
    parts = []
    for child in node.get("content", []):
        parts.append(_extract_text_from_adf(child))
    sep = "\n" if node_type in ("paragraph", "heading", "bulletList", "orderedList", "listItem") else ""
    return sep.join(p for p in parts if p)


def cmd_read(args):
    issue = api_get(f"/issue/{args.issue}", params={"fields": "summary,status,assignee,priority,issuetype,description,subtasks,parent,comment"})
    print(format_issue(issue, verbose=True))

    # Show recent comments
    comment_data = issue.get("fields", {}).get("comment", {})
    comments = comment_data.get("comments", [])
    if comments:
        print("\n  Recent Comments:")
        for c in comments[-5:]:
            author = c.get("author", {}).get("displayName", "")
            created = c.get("created", "")[:16].replace("T", " ")
            body_text = _extract_text_from_adf(c.get("body", {}))
            print(f"  [{created}] {author}: {body_text[:200]}")


def cmd_search(args):
    jql_parts = [f"project = {DEFAULT_PROJECT}"]
    if args.query:
        jql_parts.append(f'text ~ "{args.query}"')
    if args.status:
        jql_parts.append(f'status = "{args.status}"')
    if args.assignee:
        jql_parts.append(f'assignee = "{args.assignee}"')
    jql_parts.append("ORDER BY updated DESC")
    jql = " AND ".join(jql_parts)

    result = api_get("/search", params={"jql": jql, "maxResults": args.limit, "fields": "summary,status,assignee,priority,issuetype,parent"})
    issues = result.get("issues", [])
    total = result.get("total", 0)
    print(f"Found {total} issue(s) (showing {len(issues)}):\n")
    for issue in issues:
        print(format_issue(issue, verbose=False))
        print()


def cmd_create(args):
    fields: dict = {
        "project": {"key": DEFAULT_PROJECT},
        "summary": args.summary,
        "issuetype": {"name": "Subtask" if args.parent else "Task"},
        "priority": {"name": args.priority},
    }

    if args.description:
        fields["description"] = text_to_adf(args.description)

    if args.parent:
        fields["parent"] = {"key": args.parent}

    assignee_email = args.assignee or DEFAULT_ASSIGNEE
    # Look up accountId for assignee
    try:
        users = api_get("/user/search", params={"query": assignee_email})
        if users:
            fields["assignee"] = {"accountId": users[0]["accountId"]}
    except Exception:
        pass  # Assignee lookup failed — skip, Jira will use default

    result = api_post("/issue", {"fields": fields})
    key = result.get("key", "")
    print(f"Created: {key}")
    print(f"URL: {JIRA_BASE}/browse/{key}")


def cmd_update(args):
    if not args.comment and not args.description and not args.status:
        print("ERROR: Provide at least one of --comment, --description, or --status", file=sys.stderr)
        sys.exit(1)

    updated = []

    if args.description:
        api_put(f"/issue/{args.issue}", {"fields": {"description": text_to_adf(args.description)}})
        updated.append("description")

    if args.comment:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        comment_text = args.comment if args.comment.startswith(ts[:10]) else f"{ts} — {args.comment}"
        api_post(f"/issue/{args.issue}/comment", {"body": text_to_adf(comment_text)})
        updated.append("comment")

    if args.status:
        # Get available transitions
        transitions = api_get(f"/issue/{args.issue}/transitions")
        match = next((t for t in transitions.get("transitions", []) if t["name"].lower() == args.status.lower()), None)
        if match:
            api_post(f"/issue/{args.issue}/transitions", {"transition": {"id": match["id"]}})
            updated.append(f"status → {args.status}")
        else:
            available = [t["name"] for t in transitions.get("transitions", [])]
            print(f"WARNING: Status '{args.status}' not available. Options: {available}", file=sys.stderr)

    print(f"Updated {args.issue}: {', '.join(updated)}")
    print(f"URL: {JIRA_BASE}/browse/{args.issue}")


def main():
    parser = argparse.ArgumentParser(description="Jira RevOps task manager")
    sub = parser.add_subparsers(dest="command", required=True)

    # read
    p_read = sub.add_parser("read", help="Read an issue")
    p_read.add_argument("--issue", required=True, help="Issue key, e.g. REVOPS-123")

    # search
    p_search = sub.add_parser("search", help="Search issues")
    p_search.add_argument("--query", default="", help="Text search")
    p_search.add_argument("--status", default="", help="Filter by status")
    p_search.add_argument("--assignee", default="", help="Filter by assignee email")
    p_search.add_argument("--limit", type=int, default=20, help="Max results")

    # create
    p_create = sub.add_parser("create", help="Create a task or subtask")
    p_create.add_argument("--summary", required=True)
    p_create.add_argument("--description", default="")
    p_create.add_argument("--parent", default="", help="Parent issue key for subtasks")
    p_create.add_argument("--priority", default="Medium", choices=["Highest", "High", "Medium", "Low", "Lowest"])
    p_create.add_argument("--assignee", default="", help="Assignee email (default: michael.lemke@snowflake.com)")

    # update
    p_update = sub.add_parser("update", help="Update a task: add comment and/or rewrite description")
    p_update.add_argument("--issue", required=True, help="Issue key")
    p_update.add_argument("--comment", default="", help="Timestamped comment text")
    p_update.add_argument("--description", default="", help="New description (replaces existing)")
    p_update.add_argument("--status", default="", help="Transition to this status name")

    args = parser.parse_args()

    if args.command == "read":
        cmd_read(args)
    elif args.command == "search":
        cmd_search(args)
    elif args.command == "create":
        cmd_create(args)
    elif args.command == "update":
        cmd_update(args)


if __name__ == "__main__":
    main()

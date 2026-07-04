# Jira Task Manager

> Full CRUD on Jira tasks and subtasks from within Cortex Code — no browser required.

A [Cortex Code Desktop](https://docs.snowflake.com/en/user-guide/cortex-code/cortex-code) skill for Michael Lemke's RevOps workflows at Snowflake.

## What It Does

Manages tasks in the REVOPS Jira project at `snowflake.atlassian.net`. Reads and searches tasks, creates new tasks and subtasks under a parent, and updates task descriptions with timestamped comment logs. Auth via `JIRA_API_TOKEN` injected from the Cortex secret store.

## Business Value

| Metric | Impact |
|--------|--------|
| Context switches eliminated | 0 browser tabs opened for Jira task management |
| Logging time | From 3–5 min manual entry to seconds via natural language |
| Data completeness | Every workflow automatically logged without reminder |

Implements the "Log all tasks in Jira" operational principle — no work goes unrecorded because the logging happens in the same tool where the work is done.

## How It Works

1. **Intent detection** — Determines READ / CREATE / UPDATE from natural language
2. **Auth** — Injects `JIRA_API_TOKEN` from Cortex secret store (never exposed in conversation)
3. **Execute** — Runs `jira_client.py` via `uv` against the Jira REST API
4. **Present** — Returns structured summary: key, summary, status, assignee, subtasks

## Prerequisites

- Cortex Code Desktop (CoCo)
- Jira API token stored: `cortex secret store JIRA_API_TOKEN --from-file /dev/stdin`
- Access to `REVOPS` project at `snowflake.atlassian.net`

## Usage

Invoke in CoCo:
```
jira-task-manager
```

Natural language triggers: "read REVOPS-123", "create a new task for X", "log work on Y", "what's the status of Z", "add a subtask under REVOPS-456"

## Technologies

- **Snowflake Cortex Code Desktop** — AI-powered IDE and skill runtime
- **Jira REST API** — `https://snowflake.atlassian.net/rest/api/3/`
- **Python** (uv) — `jira_client.py` wrapper script
- **Cortex Secret Store** — Secure API token injection

## Value Realization

This skill is the backbone of the **RevOps automation system's logging layer**. By making Jira management as natural as a conversation, every task, decision, and piece of work gets recorded — creating a complete audit trail that feeds into sprint planning, performance reviews, and capacity analysis without any extra effort.

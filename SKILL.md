---
name: jira-task-manager
description: "Manage Jira tasks for RevOps workflows. Use when: reading, creating, updating, or logging notes to Jira tasks or subtasks. Always use this skill when the user mentions Jira, tasks, tickets, issues, subtasks, or wants to log work. Triggers: jira, task, ticket, subtask, log work, update task, create task, check jira, jira update, record progress, jira notes."
---

# Jira Task Manager

Manages tasks in the REVOPS Jira project at snowflake.atlassian.net.
- **Read**: Fetch a task or search for tasks
- **Create**: New task or subtask under a parent
- **Update**: Refresh description as current-state summary + add timestamped comment

**Authentication:** Reads `JIRA_API_TOKEN` from the Cortex secret store, injected automatically via `secret_env` when running Bash commands. If the secret is missing, instruct the user to store it:
```bash
echo "<your-token>" | cortex secret store JIRA_API_TOKEN --from-file /dev/stdin
```

---

## Workflow

### Step 0: Verify Auth

The `JIRA_API_TOKEN` secret is injected by passing `secret_env: {"JIRA_API_TOKEN": "JIRA_API_TOKEN"}` on every Bash tool call that runs `jira_client.py`. CoCo will prompt the user once for consent. If the user reports auth errors, ask them to re-store the token using the command above.

---

### Intent Detection

| User says | Intent |
|-----------|--------|
| "read", "show", "what's the status of", "find task" | READ |
| "create", "add", "new task", "new subtask" | CREATE |
| "update", "log", "record", "mark done", "add note" | UPDATE |

---

### READ: Fetch a Task

**If user provides an issue key** (e.g. `REVOPS-123`), use the Bash tool with `secret_env: {"JIRA_API_TOKEN": "JIRA_API_TOKEN"}`:
```bash
SKILL_DIR="$HOME/.snowflake/cortex/skills/jira-task-manager"
uv run --project "$SKILL_DIR" python "$SKILL_DIR/scripts/jira_client.py" \
  read --issue REVOPS-123
```

**If user wants to search** (by keyword, status, assignee):
```bash
SKILL_DIR="$HOME/.snowflake/cortex/skills/jira-task-manager"
uv run --project "$SKILL_DIR" python "$SKILL_DIR/scripts/jira_client.py" \
  search --query "quota automation" --status "In Progress"
```

**Present results** to the user in a readable summary: key, summary, status, assignee, description excerpt, any subtasks.

---

### CREATE: New Task or Subtask

**Ask** the user (via ask_user_question if needed):
- Summary (required)
- Description / detail
- Is this a subtask? If yes, parent issue key
- Priority (default: Medium)
- Assignee (default: self — `michael.lemke@snowflake.com`)

Use the Bash tool with `secret_env: {"JIRA_API_TOKEN": "JIRA_API_TOKEN"}`:
```bash
SKILL_DIR="$HOME/.snowflake/cortex/skills/jira-task-manager"
uv run --project "$SKILL_DIR" python "$SKILL_DIR/scripts/jira_client.py" \
  create \
  --summary "Summary of the task" \
  --description "Detailed description of current state and goal" \
  --priority Medium
  # add --parent REVOPS-XX for subtasks
```

**⚠️ STOP**: Confirm details with user before creating.

**After creation:** Present the new issue key and URL:
`https://snowflake.atlassian.net/browse/REVOPS-XXX`

---

### UPDATE: Log Work + Refresh Description

This is the primary recording workflow. Every update does **two things**:
1. Adds a **timestamped comment** with what was done / decisions made / blockers
2. **Rewrites the description** as a clean, current-state summary (not a log — reads as "where things stand today")

**Step 1:** If the user hasn't provided the issue key, ask for it or search to find it.

**Step 2:** Fetch the current task (Bash tool with `secret_env: {"JIRA_API_TOKEN": "JIRA_API_TOKEN"}`):
```bash
SKILL_DIR="$HOME/.snowflake/cortex/skills/jira-task-manager"
uv run --project "$SKILL_DIR" python "$SKILL_DIR/scripts/jira_client.py" read --issue REVOPS-XX
```

**Step 3:** Compose (or ask the user for) the update content:
- **Comment**: Timestamped note — what was done, decisions, outcomes, next steps, blockers
- **New description**: Synthesize old description + this update into a clean summary paragraph. Write as "current state" prose (not a changelog). Include: objective, current status, key decisions made, open items, and next actions.

**Step 4:** Apply both updates (Bash tool with `secret_env: {"JIRA_API_TOKEN": "JIRA_API_TOKEN"}`):
```bash
SKILL_DIR="$HOME/.snowflake/cortex/skills/jira-task-manager"
uv run --project "$SKILL_DIR" python "$SKILL_DIR/scripts/jira_client.py" \
  update --issue REVOPS-XX \
  --comment "YYYY-MM-DD HH:MM — <what was done, decisions, next steps>" \
  --description "<clean current-state summary paragraph>"
```

**After update:** Confirm both changes applied and show the Jira URL.

---

## Description Writing Guidelines

When rewriting a description, structure it as:
```
**Objective:** [one line — what this task is trying to accomplish]

**Current Status:** [one clear sentence on where things stand]

**Key Decisions / Context:** [bullet points of important decisions or constraints]

**Open Items:**
- [ ] Item 1
- [ ] Item 2

**Next Actions:** [what happens next]
```

Keep it concise. A reader who has never seen this task should understand the full context in 30 seconds.

---

## Tools

### jira_client.py

**Usage:**
```bash
JIRA_API_TOKEN=<token> uv run --project <SKILL_DIR> python <SKILL_DIR>/scripts/jira_client.py <command> [options]
```

**Commands:**
- `read --issue KEY` — Fetch issue details + subtasks
- `search --query "JQL or text" [--status STATUS] [--assignee EMAIL]` — Search REVOPS project
- `create --summary TEXT --description TEXT [--parent KEY] [--priority P] [--assignee EMAIL]`
- `update --issue KEY [--comment TEXT] [--description TEXT] [--status STATUS]`

---

## Stopping Points

- ✋ Before CREATE: confirm details with user
- ✋ Before UPDATE if description rewrite is substantial: show user the new description draft before applying

## Error Handling

- **401 Unauthorized**: Token is wrong or expired — ask user to re-store the token
- **404 Not Found**: Issue key doesn't exist or user lacks access — verify the key
- **400 Bad Request**: Show the API error message; likely a missing required field

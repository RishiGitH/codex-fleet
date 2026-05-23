# Agent orchestration

codex-fleet uses Plane as the visible control plane. Humans create top-level work in Plane, and the daemon turns durable agent assignments into Plane child tasks so the task graph stays inspectable.

## Workflow Modes

- `execute_only`: run the root task or one implementer child and move the root task to `Needs Human Input` after success.
- `plan_only`: run a planner child task, create child tasks in Backlog/Ready, and leave the root task waiting for a human decision.
- `plan_execute`: run a planner child task, create eligible child tasks, auto-run within depth and parallel limits, and move the root task to `Needs Human Input`.
- `full_auto`: run planner, scout/implementer/reviewer children, attach the best proof to the root task, and move the root task to `Needs Human Input`.

No mode moves a root task to `Done` merely because agents finished. The human
approval step is `Merge`; delivery mode decides whether Codex Fleet performs a
local merge, creates a PR, or runs another configured delivery action.

## Task Graph

Every durable subagent assignment becomes a Plane child task:

- planner
- code scout
- implementer
- harness reviewer
- security reviewer
- token reviewer
- delivery manager, only when legacy/configured delivery-task mode is enabled

`task_metadata` stores the local graph: parent/root ids, depth, dependencies, role, workflow mode, model/settings, delivery status, and terminal outcome. Plane comments stay concise; raw logs and large evidence stay in local artifacts.

## Planner Contract

Planner output is structured JSON only. The Codex CLI runner parses one fenced `codex-fleet-planner-output` block:

````text
```codex-fleet-planner-output
{
  "summary": "Split implementation and review.",
  "tasks": [
    {
      "title": "Add regression coverage",
      "description": "Cover the new state transition.",
      "role": "implementer",
      "priority": "high",
      "depends_on": [],
      "workflow_mode": "execute_only"
    }
  ],
  "reviewers": ["harness_reviewer"]
}
```
````

Invalid planner output creates a blocker and moves the task to Rework or `Needs Human Input`. Planners do not edit files. Implementers work only on assigned tasks. Reviewers report findings only. Delivery managers are legacy/configured-only.

## State Ownership

Plane users and Plane UI can create tasks, edit tasks, move tasks to Ready, and request a run. codex-fleet owns deterministic run state:

```text
Ready -> Running -> root-owned worktree -> Codex runner -> evidence collection
```

Successful root work moves to `Needs Human Input` for proof review. Child agent work normally moves to Done. Legacy `Needs Input` and `Human Review` states are normalized to `Needs Human Input` for older boards. Failed work moves to Rework. Local setup/auth/config failures move to Blocked. User questions move the root task to `Needs Human Input`.

Running parents are reconciled before dispatch:

- all required children passed: parent moves to `Needs Human Input`
- any required child failed/cancelled/needs input: parent stays reviewable with a clear blocker comment
- children still active: parent stays Running

Max depth and max parallel agents are enforced by daemon code, not only prompt text.

## Evidence

Each run records local evidence in SQLite:

- `runs`: status, branch, worktree, runner, agent identity, model/settings, token usage when available, and error
- `events`: append-only orchestration milestones
- `artifacts`: local file evidence with path, kind, size, SHA-256 when available, and redaction class
- `claims`: duplicate-dispatch prevention
- `task_metadata`: Plane-visible task graph

Token usage is shown only when reliable. Missing usage is reported as unavailable, never fabricated.

## Operator Controls

Retry releases the latest claim, records a retry event, comments in Plane, and moves the item back to Ready. Cancel records cancellation events, marks the latest run cancelled, releases the claim, comments in Plane, and moves the item to Cancelled.

## Safety

- Plane web never shells out or starts Codex directly.
- codex-fleet never broad-mounts the filesystem by default.
- codex-fleet delivers only after a human moves the root task to `Merge`.
- GitHub is optional; default delivery can fall back to a local merge.

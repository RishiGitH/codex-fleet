# Workflow

The canonical lifecycle is:

```text
Backlog -> Ready -> Running -> Needs Human Input -> Merge -> Done
```

## Normal Flow

1. Create a root work item in Plane.
2. Click `Run with Codex` or let the daemon pick a ready item.
3. Codex Fleet runs the configured workflow.
4. Proof is attached to the root task.
5. The root task moves to `Needs Human Input`.
6. The human reviews the proof.
7. The human either comments with requested changes or moves the task to `Merge`.
8. Codex Fleet delivers the branch and moves the task to `Done` on success.

## Full Auto

Full-auto may create child tasks for planning, implementation, and review. The
root task remains the product surface. Child tasks should not become the final
review or merge control.

## Delivery

Delivery is explicit. The human approves it by moving the root task to `Merge`.
Project config controls whether delivery is local merge, draft PR, auto-merge PR,
or deploy.

Default public behavior should stay conservative: local-first, no deploy, and no
surprise remote writes.

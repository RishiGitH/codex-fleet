# Concepts

## Root Task

The human-requested Plane work item. It is the visible unit of work and owns the
review/merge decision.

## Child Task

Planner, implementer, reviewer, or test-reviewer work created by full-auto mode.
Child tasks are subordinate to the root task.

## Proof Pack

The evidence attached to a task after Codex runs: preview URL, Playwright video,
screenshots, logs, changed files, branch, and worktree.

## Needs Human Input

The review state. Codex Fleet has finished the work it can do automatically and
is asking the human to review proof or request changes.

## Merge

The approval state. Moving the root task to `Merge` means Codex Fleet should
deliver according to project configuration, such as local merge or pull request.

## Plane Fork

Codex Fleet uses a shallow branded Plane fork for local UX. Plane remains AGPL.
Codex Fleet-specific local actions go through the loopback Codex Fleet API.

from __future__ import annotations

import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from codex_fleet.config import FleetConfig
from codex_fleet.git_refs import branch_exists, resolve_target_branch
from codex_fleet.models import WorkItem, WorkItemState
from codex_fleet.store import RunStore, StoredWorkspace, TaskMetadata
from codex_fleet.tracker import Tracker
from codex_fleet.workspace_cleanup import WorkspaceCleanupPlan, ensure_root_delivery_workspace


class DeliveryError(RuntimeError):
    pass


@dataclass(frozen=True)
class DeliveryResult:
    ok: bool
    state: str
    error: str | None = None


def complete_delivery(
    config: FleetConfig,
    tracker: Tracker,
    store: RunStore,
    item_id: str,
    *,
    require_delivery_role: bool = False,
) -> DeliveryResult:
    items = tracker.fetch_items_by_ids([item_id])
    if not items:
        raise DeliveryError(f"Delivery work item not found: {item_id}")
    item = items[0]
    metadata = store.get_task_metadata(item_id)
    if require_delivery_role and (metadata is None or metadata.role != "delivery_manager"):
        raise DeliveryError("Only delivery-manager work items can be completed through this endpoint.")

    root_item_id = _root_item_id(item, metadata)
    workspace = store.get_workspace_lifecycle(root_item_id)
    repair_plan = WorkspaceCleanupPlan(actions=())
    repair_plan = ensure_root_delivery_workspace(config, store, root_item_id)
    repair_error = _repair_blocker(repair_plan)
    if repair_error:
        _needs_input(tracker, store, item, metadata, repair_error)
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "workspace repair blocked")
    workspace = store.get_workspace_lifecycle(root_item_id) or workspace
    latest = store.latest_run_for_item(item_id)
    branch = _branch(metadata, latest, workspace)
    worktree = _worktree(metadata, latest, workspace)
    target_branch = _target_branch(config, metadata, workspace)
    if not branch:
        _needs_input(tracker, store, item, metadata, "Delivery cannot complete because no branch was recorded.")
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "missing branch")
    if not worktree:
        _needs_input(tracker, store, item, metadata, "Delivery cannot complete because no worktree was recorded.")
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "missing worktree")

    worktree_path = Path(worktree).expanduser().resolve()
    workspace_root = _workspace_root(config)
    if not _is_relative_to(worktree_path, workspace_root):
        _needs_input(tracker, store, item, metadata, "Delivery cleanup refused because the worktree path is outside the registered workspace root.")
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "unsafe worktree")

    if not _branch_exists(config.repo, branch):
        _needs_input(tracker, store, item, metadata, f"Delivery cannot merge because branch `{branch}` does not exist.")
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "missing branch ref")
    if not _branch_exists(config.repo, target_branch):
        _needs_input(tracker, store, item, metadata, f"Delivery cannot merge because target branch `{target_branch}` does not exist.")
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "missing target branch")

    checkout = _run(["git", "-C", str(config.repo), "checkout", target_branch])
    if checkout.returncode != 0:
        _needs_input(tracker, store, item, metadata, f"Delivery cannot checkout target branch `{target_branch}`.\n\nDetails:\n```\n{_tail((checkout.stdout or '') + (checkout.stderr or ''), limit=1500)}\n```")
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "target checkout failed")

    clean = _main_worktree_status(config)
    if clean.returncode != 0 or clean.stdout.strip():
        _needs_input(tracker, store, item, metadata, "Delivery cannot merge because the main project worktree has uncommitted changes.")
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "main worktree dirty")

    original_head = _current_head(config.repo)
    if not original_head:
        _needs_input(tracker, store, item, metadata, f"Delivery cannot record current `{target_branch}` HEAD before merge.")
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "target head unknown")

    merge = _merge(config, branch, target_branch=target_branch, item=item)
    if merge.returncode != 0:
        _needs_input(
            tracker,
            store,
            item,
            metadata,
            "Delivery merge failed. Resolve conflicts manually, then move the task back to Merge.\n\n"
            f"Details:\n```\n{_tail((merge.stdout or '') + (merge.stderr or ''), limit=1500)}\n```",
        )
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "merge failed")

    check_error = _run_final_checks(config)
    if check_error:
        rollback = _rollback_target(config, original_head)
        rollback_details = ""
        if rollback.returncode != 0:
            rollback_details = (
                "\n\nRollback also failed; inspect the main worktree before retrying delivery.\n\n"
                f"Rollback details:\n```\n{_tail((rollback.stdout or '') + (rollback.stderr or ''), limit=1500)}\n```"
            )
        _needs_input(tracker, store, item, metadata, check_error + rollback_details)
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, "final checks failed")

    cleanup_error = _cleanup(config, branch=branch, worktree_path=worktree_path)
    merged_at = int(time.time())
    cleaned_at = merged_at if not cleanup_error else None
    _update_lifecycle(store, item, metadata, root_item_id, branch, worktree_path, target_branch=target_branch, merged_at=merged_at, cleaned_at=cleaned_at, cleanup_error=cleanup_error)
    event_run_id = latest.id if latest is not None else item.id
    event_payload: dict[str, Any] = {
        "branch": branch,
        "worktree": str(worktree_path),
        "cleanup_error": cleanup_error or None,
    }
    if repair_plan.actions:
        event_payload["workspace_repair"] = [
            {"item_id": action.item_id, "branch": action.branch, "action": action.action, "applied": action.applied}
            for action in repair_plan.actions
        ]
    store.add_event(
        event_run_id,
        "delivery_completed" if not cleanup_error else "delivery_cleanup_failed",
        event_payload,
    )
    if cleanup_error:
        tracker.create_comment(item.id, f"codex-fleet merged `{branch}`, but cleanup needs input.\n\nDetails:\n```\n{cleanup_error}\n```")
        tracker.update_item_state(item.id, WorkItemState.NEEDS_HUMAN_INPUT.value)
        return DeliveryResult(False, WorkItemState.NEEDS_HUMAN_INPUT.value, cleanup_error)

    tracker.create_comment(item.id, f"codex-fleet merged `{branch}`, removed worktree `{worktree_path}`, and deleted the local branch when safe.")
    tracker.update_item_state(item.id, WorkItemState.DONE.value)
    return DeliveryResult(True, WorkItemState.DONE.value)


def _root_item_id(item: WorkItem, metadata: TaskMetadata | None) -> str:
    if metadata is not None and metadata.root_item_id:
        return metadata.root_item_id
    if metadata is not None and metadata.parent_item_id:
        return metadata.parent_item_id
    return item.id


def _branch(metadata: TaskMetadata | None, latest: object | None, workspace: StoredWorkspace | None) -> str:
    if workspace is not None:
        value = getattr(workspace, "branch_name", "")
        if value:
            return str(value).strip()
    settings = metadata.settings if metadata is not None else {}
    value = (settings.get("work_branch") or settings.get("branch")) if isinstance(settings, dict) else None
    return str(value or getattr(latest, "branch_name", "") or "").strip()


def _worktree(metadata: TaskMetadata | None, latest: object | None, workspace: StoredWorkspace | None) -> str:
    if workspace is not None:
        value = getattr(workspace, "worktree_path", "")
        if value:
            return str(value).strip()
    settings = metadata.settings if metadata is not None else {}
    value = settings.get("worktree") if isinstance(settings, dict) else None
    return str(value or getattr(latest, "worktree_path", "") or "").strip()


def _target_branch(config: FleetConfig, metadata: TaskMetadata | None, workspace: StoredWorkspace | None) -> str:
    if workspace is not None and workspace.target_branch:
        return resolve_target_branch(config.repo, workspace.target_branch)
    settings = metadata.settings if metadata is not None else {}
    value = settings.get("target_branch") if isinstance(settings, dict) else None
    return resolve_target_branch(config.repo, value or config.delivery.target_branch)


def _repair_blocker(plan: WorkspaceCleanupPlan) -> str | None:
    blockers = [action for action in plan.actions if action.action in {"blocked", "conflict"} or (not action.applied and action.action == "create_root_workspace")]
    if not blockers:
        return None
    details = "\n".join(f"- `{action.branch}`: {action.detail}" for action in blockers)
    return f"Delivery could not repair the root workspace automatically.\n\n{details}"


def _workspace_root(config: FleetConfig) -> Path:
    root = config.workspace.root.expanduser()
    if not root.is_absolute():
        root = config.repo / root
    return root.resolve()


def _run_final_checks(config: FleetConfig) -> str | None:
    for command in config.delivery.final_check_commands:
        completed = _run(shlex.split(command), cwd=config.repo)
        if completed.returncode != 0:
            return (
                f"Delivery final check failed: `{command}`\n\n"
                f"Details:\n```\n{_tail((completed.stdout or '') + (completed.stderr or ''), limit=1500)}\n```"
            )
    return None


def _current_head(repo: Path) -> str:
    completed = _run(["git", "-C", str(repo), "rev-parse", "HEAD"])
    if completed.returncode != 0:
        return ""
    return completed.stdout.strip()


def _rollback_target(config: FleetConfig, original_head: str) -> subprocess.CompletedProcess[str]:
    return _run(["git", "-C", str(config.repo), "reset", "--hard", original_head])


def _branch_exists(repo: Path, branch: str) -> bool:
    return branch_exists(repo, branch)


def _main_worktree_status(config: FleetConfig) -> subprocess.CompletedProcess[str]:
    exclude = [
        ".codex-fleet/runs.sqlite3",
        ".codex-fleet/runtime.json",
        ".codex-fleet/artifacts/",
        ".codex-fleet/workspaces/",
        ".codex-fleet/tooling/",
        ".codex-fleet/project.json",
        ".codex-fleet/secrets.env",
        ".codex-fleet-app-server-transcript.txt",
        ".codex-fleet-install.log",
        ".codex/",
        ".agents/",
        "node_modules/",
        ".codex-fleet.yml",
        "AGENTS.md",
        "WORKFLOW.md",
    ]
    return _run(["git", "-C", str(config.repo), "status", "--porcelain", "--untracked-files=all", "--", ".", *[f":(exclude){path}" for path in exclude]])


def _merge(config: FleetConfig, branch: str, *, target_branch: str, item: WorkItem) -> subprocess.CompletedProcess[str]:
    mode = _effective_delivery_mode(config)
    if mode in {"draft_pr", "auto_merge_pr"}:
        return _github_pr_delivery(config, branch, target_branch=target_branch, item=item, merge_pr=mode == "auto_merge_pr")
    if mode == "deploy":
        return subprocess.CompletedProcess(["delivery"], 1, "", "delivery.mode `deploy` requires explicit deploy support and is not automatic.")
    if config.delivery.merge_strategy == "squash":
        squash = _run(["git", "-C", str(config.repo), "merge", "--squash", branch])
        if squash.returncode != 0:
            return squash
        return _run(["git", "-C", str(config.repo), "commit", "-m", f"Merge {branch}"])
    return _run(["git", "-C", str(config.repo), "merge", "--no-ff", branch])


def _effective_delivery_mode(config: FleetConfig) -> str:
    if config.delivery.mode != "auto":
        return config.delivery.mode
    return "auto_merge_pr" if _github_delivery_available(config.repo) else "local_merge"


def _github_delivery_available(repo: Path) -> bool:
    remote = _run(["git", "-C", str(repo), "remote", "get-url", "origin"])
    if remote.returncode != 0 or "github.com" not in (remote.stdout + remote.stderr).lower():
        return False
    auth = _run(["gh", "auth", "status"], cwd=repo)
    return auth.returncode == 0


def _github_pr_delivery(
    config: FleetConfig,
    branch: str,
    *,
    target_branch: str,
    item: WorkItem,
    merge_pr: bool,
) -> subprocess.CompletedProcess[str]:
    push = _run(["git", "-C", str(config.repo), "push", "-u", "origin", branch])
    if push.returncode != 0:
        return push

    pr_url = _run(["gh", "pr", "view", branch, "--json", "url", "--jq", ".url"], cwd=config.repo)
    if pr_url.returncode != 0:
        create = _run(
            [
                "gh",
                "pr",
                "create",
                "--base",
                target_branch,
                "--head",
                branch,
                "--title",
                f"{item.identifier}: {item.title}",
                "--body",
                f"Codex Fleet delivery for `{item.identifier}`.",
            ],
            cwd=config.repo,
        )
        if create.returncode != 0:
            return create
        pr_url = create
    if not merge_pr:
        return subprocess.CompletedProcess(["delivery", "draft_pr"], 0, pr_url.stdout, pr_url.stderr)
    return _run(["gh", "pr", "merge", branch, "--merge"], cwd=config.repo)


def _cleanup(config: FleetConfig, *, branch: str, worktree_path: Path) -> str:
    errors: list[str] = []
    if config.delivery.cleanup_worktree_after_merge:
        remove = _run(["git", "-C", str(config.repo), "worktree", "remove", str(worktree_path)])
        if remove.returncode != 0:
            errors.append(_tail((remove.stdout or "") + (remove.stderr or ""), limit=1000))
        _run(["git", "-C", str(config.repo), "worktree", "prune"])
    if config.delivery.delete_branch_after_merge:
        delete = _run(["git", "-C", str(config.repo), "branch", "-d", branch])
        if delete.returncode != 0:
            errors.append(_tail((delete.stdout or "") + (delete.stderr or ""), limit=1000))
    return "\n".join(error for error in errors if error.strip())


def _update_lifecycle(
    store: RunStore,
    item: WorkItem,
    metadata: TaskMetadata | None,
    root_item_id: str,
    branch: str,
    worktree_path: Path,
    *,
    target_branch: str,
    merged_at: int,
    cleaned_at: int | None,
    cleanup_error: str,
) -> None:
    settings = dict(metadata.settings if metadata is not None else {})
    settings.update(
        {
            "delivery_status": "complete" if not cleanup_error else "merged_cleanup_needs_input",
            "branch": branch,
            "work_branch": branch,
            "worktree": str(worktree_path),
            "target_branch": target_branch,
            "merged_at": merged_at,
            "cleaned_at": cleaned_at,
            "cleanup_error": cleanup_error or None,
        }
    )
    if metadata is not None:
        store.update_task_settings(item.id, settings)
    store.upsert_workspace_lifecycle(
        item_id=root_item_id,
        root_item_id=root_item_id,
        branch_name=branch,
        worktree_path=str(worktree_path),
        lifecycle_status="cleaned" if not cleanup_error else "cleanup_needs_input",
        target_branch=target_branch,
        merged_at=merged_at,
        cleaned_at=cleaned_at,
        cleanup_error=cleanup_error or None,
    )
    for child_workspace in store.list_workspace_lifecycle_for_root(root_item_id):
        if child_workspace.item_id == root_item_id:
            continue
        store.upsert_workspace_lifecycle(
            item_id=child_workspace.item_id,
            root_item_id=root_item_id,
            branch_name=child_workspace.branch_name,
            worktree_path=child_workspace.worktree_path,
            lifecycle_status="cleaned" if not cleanup_error else "cleanup_needs_input",
            target_branch=child_workspace.target_branch or target_branch,
            merged_at=merged_at,
            cleaned_at=cleaned_at,
            cleanup_error=cleanup_error or None,
        )


def _needs_input(tracker: Tracker, store: RunStore, item: WorkItem, metadata: TaskMetadata | None, message: str) -> None:
    if metadata is not None:
        settings = dict(metadata.settings or {})
        settings["delivery_status"] = "needs_input"
        store.update_task_settings(item.id, settings)
    latest = store.latest_run_for_item(item.id)
    store.add_event(latest.id if latest is not None else item.id, "delivery_needs_input", {"error": message})
    tracker.create_comment(item.id, message)
    tracker.update_item_state(item.id, WorkItemState.NEEDS_HUMAN_INPUT.value)


def _run(command: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)
    except FileNotFoundError as exc:
        return subprocess.CompletedProcess(command, 127, "", str(exc))


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _tail(value: str, *, limit: int = 1200) -> str:
    if len(value) <= limit:
        return value
    return value[-limit:]

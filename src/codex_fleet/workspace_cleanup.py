from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from codex_fleet.config import FleetConfig
from codex_fleet.factory import default_store_path
from codex_fleet.git_refs import resolve_target_branch
from codex_fleet.store import RunStore, StoredWorkspace, TaskMetadata

GENERATED_WORKTREE_PATHS = (
    ".codex-fleet/",
    ".codex-fleet-app-server-transcript.txt",
    ".codex-fleet-install.log",
    "node_modules/",
)


@dataclass(frozen=True)
class WorkspaceCleanupAction:
    root_item_id: str
    item_id: str
    branch: str
    worktree: str
    action: str
    detail: str
    applied: bool = False


@dataclass(frozen=True)
class WorkspaceCleanupPlan:
    actions: tuple[WorkspaceCleanupAction, ...]


def plan_workspace_cleanup(config: FleetConfig) -> WorkspaceCleanupPlan:
    return _cleanup(config, apply=False)


def apply_workspace_cleanup(config: FleetConfig) -> WorkspaceCleanupPlan:
    return _cleanup(config, apply=True)


def ensure_root_delivery_workspace(config: FleetConfig, store: RunStore, root_item_id: str) -> WorkspaceCleanupPlan:
    """Repair legacy child-owned workspaces for one root before delivery.

    Older codex-fleet builds created durable branches/worktrees for child Plane
    tasks. Delivery is rooted on the human-requested task, so those projects need
    a just-in-time repair path: create the missing root branch/worktree, merge
    child branches into it, and clean safe child worktrees.
    """
    rows = store.list_workspace_lifecycle_for_root(root_item_id)
    if not rows:
        return WorkspaceCleanupPlan(actions=())
    root = next((row for row in rows if row.item_id == root_item_id), None)
    active_children = [
        row
        for row in rows
        if row.item_id != root_item_id and row.lifecycle_status not in {"cleaned", "merged", "cleanup_needs_input"}
    ]
    if root is not None and not active_children:
        return WorkspaceCleanupPlan(actions=())
    metadata = {item.item_id: item for item in store.list_task_metadata()}
    actions: list[WorkspaceCleanupAction] = []
    _cleanup_root(config, store, root_item_id, rows, metadata, apply=True, actions=actions)
    return WorkspaceCleanupPlan(actions=tuple(actions))


def _cleanup(config: FleetConfig, *, apply: bool) -> WorkspaceCleanupPlan:
    store = RunStore(default_store_path(config.repo))
    workspaces = store.list_workspace_lifecycle()
    metadata = {item.item_id: item for item in store.list_task_metadata()}
    groups: dict[str, list[StoredWorkspace]] = {}
    for workspace in workspaces:
        root_id = workspace.root_item_id or workspace.item_id
        groups.setdefault(root_id, []).append(workspace)

    actions: list[WorkspaceCleanupAction] = []
    for root_id, rows in groups.items():
        _cleanup_root(config, store, root_id, rows, metadata, apply=apply, actions=actions)
    return WorkspaceCleanupPlan(actions=tuple(actions))


def _cleanup_root(
    config: FleetConfig,
    store: RunStore,
    root_id: str,
    rows: list[StoredWorkspace],
    metadata: dict[str, TaskMetadata],
    *,
    apply: bool,
    actions: list[WorkspaceCleanupAction],
) -> StoredWorkspace | None:
    root = next((row for row in rows if row.item_id == root_id), None)
    children = [
        row
        for row in rows
        if row.item_id != root_id and row.lifecycle_status not in {"cleaned", "merged", "cleanup_needs_input"}
    ]
    if root is not None and not children:
        return root
    if not children:
        return root
    root = root or _create_root_workspace(config, store, root_id, rows, metadata, apply=apply, actions=actions)
    if root is None:
        return None
    root_branch = root.branch_name
    root_worktree = Path(root.worktree_path)
    ordered_children = sorted(children, key=lambda row: _metadata_sort_key(metadata.get(row.item_id)))
    for child in ordered_children:
        if child.branch_name == root_branch:
            actions.append(_mark_child_cleaned(store, root_id, child, "same_branch", "Child already uses the root branch.", apply=apply))
            continue
        if not _branch_exists(config.repo, child.branch_name):
            actions.append(_mark_child_cleaned(store, root_id, child, "missing_branch", "Child branch is already gone.", apply=apply))
            continue
        if _is_ancestor(config.repo, child.branch_name, root_branch):
            actions.append(_remove_child_workspace(config, store, root_id, child, root_branch, "already_merged", "Child branch is already contained in the root branch.", apply=apply))
            continue
        merge = _run(["git", "merge", "--no-ff", child.branch_name], root_worktree) if apply else None
        if merge is not None and merge.returncode != 0:
            _run(["git", "merge", "--abort"], root_worktree)
            actions.append(
                WorkspaceCleanupAction(
                    root_item_id=root_id,
                    item_id=child.item_id,
                    branch=child.branch_name,
                    worktree=child.worktree_path,
                    action="conflict",
                    detail=f"Merge into {root_branch} failed; child worktree/branch preserved.",
                    applied=False,
                )
            )
            continue
        actions.append(
            _remove_child_workspace(
                config,
                store,
                root_id,
                child,
                root_branch,
                "merged_into_root",
                f"Child branch merged into {root_branch}, then child worktree/branch cleaned.",
                apply=apply,
            )
        )
    return store.get_workspace_lifecycle(root_id) if apply else root


def _create_root_workspace(
    config: FleetConfig,
    store: RunStore,
    root_id: str,
    rows: list[StoredWorkspace],
    metadata: dict[str, TaskMetadata],
    *,
    apply: bool,
    actions: list[WorkspaceCleanupAction],
) -> StoredWorkspace | None:
    root_meta = metadata.get(root_id)
    target_branch = resolve_target_branch(
        config.repo,
        (root_meta.settings if root_meta is not None else {}).get("target_branch") or rows[0].target_branch,
    )
    root_key = _root_key(root_id, rows, metadata)
    branch = str((root_meta.settings if root_meta is not None else {}).get("work_branch") or f"codex-fleet/{root_key}")
    worktree = (config.workspace.root / config.repo.name / root_key).resolve()
    actions.append(
        WorkspaceCleanupAction(
            root_item_id=root_id,
            item_id=root_id,
            branch=branch,
            worktree=str(worktree),
            action="create_root_workspace",
            detail=f"Create missing root workspace from {target_branch}.",
            applied=apply,
        )
    )
    if not apply:
        return StoredWorkspace(root_id, root_id, branch, str(worktree), "active", target_branch, None, None, None, "")
    worktree.parent.mkdir(parents=True, exist_ok=True)
    if worktree.exists():
        created = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], worktree)
        if created.returncode != 0 or created.stdout.strip() != branch:
            actions.append(WorkspaceCleanupAction(root_id, root_id, branch, str(worktree), "blocked", "Existing root worktree is not on the expected branch.", False))
            return None
    elif _branch_exists(config.repo, branch):
        created = _run(["git", "worktree", "add", str(worktree), branch], config.repo)
    else:
        created = _run(["git", "worktree", "add", "-b", branch, str(worktree), target_branch], config.repo)
    if "created" in locals() and created.returncode != 0:
        actions.append(WorkspaceCleanupAction(root_id, root_id, branch, str(worktree), "blocked", created.stderr.strip() or "Could not create root worktree.", False))
        return None
    store.upsert_workspace_lifecycle(
        item_id=root_id,
        root_item_id=root_id,
        branch_name=branch,
        worktree_path=str(worktree),
        lifecycle_status="active",
        target_branch=target_branch,
    )
    return store.get_workspace_lifecycle(root_id)


def _root_key(root_id: str, rows: list[StoredWorkspace], metadata: dict[str, TaskMetadata]) -> str:
    root_meta = metadata.get(root_id)
    if root_meta is not None and isinstance(root_meta.settings.get("identifier"), str):
        return _safe(str(root_meta.settings["identifier"]))
    for row in rows:
        child_meta = metadata.get(row.item_id)
        if child_meta is not None and child_meta.parent_identifier:
            return _safe(child_meta.parent_identifier)
    return _safe(root_id)


def _metadata_sort_key(metadata: TaskMetadata | None) -> tuple[int, str, str]:
    if metadata is None:
        return (99, "", "")
    role_rank = {"planner": 0, "code_scout": 1, "implementer": 2, "quality_reviewer": 3, "test_reviewer": 4}
    return (role_rank.get(str(metadata.role), 50), metadata.created_at, metadata.item_id)


def _mark_child_cleaned(store: RunStore, root_id: str, child: StoredWorkspace, action: str, detail: str, *, apply: bool) -> WorkspaceCleanupAction:
    if apply:
        store.upsert_workspace_lifecycle(
            item_id=child.item_id,
            root_item_id=root_id,
            branch_name=child.branch_name,
            worktree_path=child.worktree_path,
            lifecycle_status="cleaned",
            target_branch=child.target_branch,
        )
    return WorkspaceCleanupAction(root_id, child.item_id, child.branch_name, child.worktree_path, action, detail, applied=apply)


def _remove_child_workspace(config: FleetConfig, store: RunStore, root_id: str, child: StoredWorkspace, root_branch: str, action: str, detail: str, *, apply: bool) -> WorkspaceCleanupAction:
    if apply:
        path = Path(child.worktree_path)
        if path.exists():
            remove_command = ["git", "worktree", "remove", str(path)]
            if not _has_real_worktree_changes(path):
                remove_command.insert(3, "--force")
            removed = _run(remove_command, config.repo)
            if removed.returncode != 0:
                return WorkspaceCleanupAction(
                    root_id,
                    child.item_id,
                    child.branch_name,
                    child.worktree_path,
                    "blocked",
                    removed.stderr.strip() or "Could not remove child worktree; branch preserved.",
                    applied=False,
                )
        _run(["git", "worktree", "prune"], config.repo)
        if _branch_exists(config.repo, child.branch_name) and not _is_ancestor(config.repo, child.branch_name, root_branch):
            return WorkspaceCleanupAction(
                root_id,
                child.item_id,
                child.branch_name,
                child.worktree_path,
                "blocked",
                f"Refused to delete child branch because it is not contained in {root_branch}.",
                applied=False,
            )
        deleted = _run(["git", "branch", "-D", child.branch_name], config.repo)
        if deleted.returncode != 0:
            return WorkspaceCleanupAction(
                root_id,
                child.item_id,
                child.branch_name,
                child.worktree_path,
                "blocked",
                deleted.stderr.strip() or "Could not delete child branch.",
                applied=False,
            )
        store.upsert_workspace_lifecycle(
            item_id=child.item_id,
            root_item_id=root_id,
            branch_name=child.branch_name,
            worktree_path=child.worktree_path,
            lifecycle_status="cleaned",
            target_branch=child.target_branch,
        )
    return WorkspaceCleanupAction(root_id, child.item_id, child.branch_name, child.worktree_path, action, detail, applied=apply)


def _branch_exists(repo: Path, branch: str) -> bool:
    return _run(["git", "rev-parse", "--verify", "--quiet", branch], repo).returncode == 0


def _is_ancestor(repo: Path, branch: str, base: str) -> bool:
    return _run(["git", "merge-base", "--is-ancestor", branch, base], repo).returncode == 0


def _safe(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in value)


def _has_real_worktree_changes(path: Path) -> bool:
    status = _run(["git", "status", "--porcelain", "--untracked-files=all"], path)
    if status.returncode != 0:
        return True
    for line in status.stdout.splitlines():
        changed = line[3:].strip()
        if not changed:
            continue
        if " -> " in changed:
            changed = changed.split(" -> ", maxsplit=1)[-1].strip()
        if not any(changed == generated.rstrip("/") or changed.startswith(generated) for generated in GENERATED_WORKTREE_PATHS):
            return True
    return False


def _run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)

from __future__ import annotations

import subprocess
from pathlib import Path

from codex_fleet.config import DeliveryConfig, FleetConfig, WorkspaceConfig
from codex_fleet.delivery import complete_delivery
from codex_fleet.models import RunStatus, WorkItem
from codex_fleet.store import RunStore
from codex_fleet.tracker import MemoryTracker


def _run(repo: Path, *command: str) -> None:
    subprocess.run(["git", *command], cwd=repo, text=True, capture_output=True, check=True)


def _init(repo: Path) -> None:
    _run(repo, "init", "-b", "main")
    _run(repo, "config", "user.email", "codex-fleet-local@example.invalid")
    _run(repo, "config", "user.name", "codex-fleet local")
    (repo / "README.md").write_text("base\n")
    _run(repo, "add", ".")
    _run(repo, "commit", "-m", "base")


def test_delivery_merges_removes_worktree_and_deletes_branch(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)
    workspace_root = tmp_path / "workspaces"
    worktree = workspace_root / "repo" / "CF-1"
    _run(repo, "worktree", "add", "-b", "codex-fleet/CF-1", str(worktree))
    (worktree / "feature.txt").write_text("feature\n")
    _run(worktree, "add", ".")
    _run(worktree, "commit", "-m", "feature")

    item = WorkItem(id="1", identifier="CF-1", title="Feature", description=None, state="Merge")
    tracker = MemoryTracker([item], active_states=["Ready"])
    store = RunStore(tmp_path / "runs.sqlite3")
    store.upsert_run(
        run_id="run-1",
        item_id="1",
        identifier="CF-1",
        status=RunStatus.NEEDS_INPUT.value,
        branch_name="codex-fleet/CF-1",
        worktree_path=str(worktree),
    )
    config = FleetConfig(repo=repo, workspace=WorkspaceConfig(root=workspace_root)).resolved()

    result = complete_delivery(config, tracker, store, "1")

    assert result.ok is True
    assert tracker.fetch_items_by_ids(["1"])[0].state == "Done"
    assert (repo / "feature.txt").read_text() == "feature\n"
    assert not worktree.exists()
    branches = subprocess.run(["git", "branch", "--format=%(refname:short)"], cwd=repo, text=True, capture_output=True, check=True).stdout
    assert "codex-fleet/CF-1" not in branches


def test_delivery_uses_root_workspace_when_root_has_no_direct_run(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)
    workspace_root = tmp_path / "workspaces"
    worktree = workspace_root / "repo" / "CF-1"
    _run(repo, "worktree", "add", "-b", "codex-fleet/CF-1", str(worktree), "main")
    (worktree / "feature.txt").write_text("feature\n")
    _run(worktree, "add", ".")
    _run(worktree, "commit", "-m", "feature")

    item = WorkItem(id="1", identifier="CF-1", title="Feature", description=None, state="Merge")
    tracker = MemoryTracker([item], active_states=["Ready"])
    store = RunStore(tmp_path / "runs.sqlite3")
    store.upsert_task_metadata(item_id="1", source="human-requested", depth=0, settings={"target_branch": "main"})
    store.upsert_workspace_lifecycle(
        item_id="1",
        root_item_id="1",
        branch_name="codex-fleet/CF-1",
        worktree_path=str(worktree),
        lifecycle_status="active",
        target_branch="main",
    )
    config = FleetConfig(repo=repo, workspace=WorkspaceConfig(root=workspace_root)).resolved()

    result = complete_delivery(config, tracker, store, "1")

    assert result.ok is True
    assert tracker.fetch_items_by_ids(["1"])[0].state == "Done"
    assert (repo / "feature.txt").read_text() == "feature\n"
    assert not worktree.exists()


def test_delivery_repairs_legacy_child_workspaces_before_merge(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)
    workspace_root = tmp_path / "workspaces"

    child_plan = workspace_root / "repo" / "CF-2"
    _run(repo, "worktree", "add", "-b", "codex-fleet/CF-2", str(child_plan), "main")
    (child_plan / "plan.txt").write_text("plan\n")
    _run(child_plan, "add", ".")
    _run(child_plan, "commit", "-m", "plan")

    child_impl = workspace_root / "repo" / "CF-3"
    _run(repo, "worktree", "add", "-b", "codex-fleet/CF-3", str(child_impl), "main")
    (child_impl / "feature.txt").write_text("feature\n")
    _run(child_impl, "add", ".")
    _run(child_impl, "commit", "-m", "feature")

    item = WorkItem(id="root-1", identifier="CF-1", title="Feature", description=None, state="Merge")
    tracker = MemoryTracker([item], active_states=["Ready"])
    store = RunStore(tmp_path / "runs.sqlite3")
    store.upsert_task_metadata(
        item_id="root-1",
        source="human-requested",
        depth=0,
        root_item_id="root-1",
        role="orchestrator",
        settings={"identifier": "CF-1", "target_branch": "main"},
    )
    store.upsert_task_metadata(
        item_id="child-2",
        source="agent-followup",
        depth=1,
        parent_item_id="root-1",
        parent_identifier="CF-1",
        root_item_id="root-1",
        role="planner",
    )
    store.upsert_task_metadata(
        item_id="child-3",
        source="agent-followup",
        depth=1,
        parent_item_id="root-1",
        parent_identifier="CF-1",
        root_item_id="root-1",
        role="implementer",
    )
    store.upsert_workspace_lifecycle(
        item_id="child-2",
        root_item_id="root-1",
        branch_name="codex-fleet/CF-2",
        worktree_path=str(child_plan),
        lifecycle_status="active",
        target_branch="main",
    )
    store.upsert_workspace_lifecycle(
        item_id="child-3",
        root_item_id="root-1",
        branch_name="codex-fleet/CF-3",
        worktree_path=str(child_impl),
        lifecycle_status="active",
        target_branch="main",
    )
    config = FleetConfig(repo=repo, workspace=WorkspaceConfig(root=workspace_root)).resolved()

    result = complete_delivery(config, tracker, store, "root-1")

    assert result.ok is True
    assert tracker.fetch_items_by_ids(["root-1"])[0].state == "Done"
    assert (repo / "feature.txt").read_text() == "feature\n"
    assert (repo / "plan.txt").read_text() == "plan\n"
    assert not (workspace_root / "repo" / "CF-1").exists()
    assert not child_plan.exists()
    assert not child_impl.exists()
    branches = subprocess.run(["git", "branch", "--format=%(refname:short)"], cwd=repo, text=True, capture_output=True, check=True).stdout
    assert "codex-fleet/CF-1" not in branches
    assert "codex-fleet/CF-2" not in branches
    assert "codex-fleet/CF-3" not in branches
    assert any(event.kind == "delivery_completed" for event in store.list_recent_events())


def test_delivery_ignores_generated_runtime_files_when_checking_main_dirty(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)
    workspace_root = tmp_path / "workspaces"
    worktree = workspace_root / "repo" / "CF-1"
    _run(repo, "worktree", "add", "-b", "codex-fleet/CF-1", str(worktree), "main")
    (worktree / "feature.txt").write_text("feature\n")
    _run(worktree, "add", ".")
    _run(worktree, "commit", "-m", "feature")
    for path in [
        ".codex-fleet/tooling/log.txt",
        ".codex-fleet/project.json",
        ".codex-fleet/secrets.env",
        ".codex-fleet-app-server-transcript.txt",
        ".codex-fleet-install.log",
        ".codex/settings.json",
        ".agents/skills/README.md",
        "node_modules/.cache/tool.txt",
        ".codex-fleet.yml",
        "AGENTS.md",
        "WORKFLOW.md",
    ]:
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("generated\n")

    item = WorkItem(id="1", identifier="CF-1", title="Feature", description=None, state="Merge")
    tracker = MemoryTracker([item], active_states=["Ready"])
    store = RunStore(tmp_path / "runs.sqlite3")
    store.upsert_workspace_lifecycle(
        item_id="1",
        root_item_id="1",
        branch_name="codex-fleet/CF-1",
        worktree_path=str(worktree),
        lifecycle_status="active",
        target_branch="main",
    )
    config = FleetConfig(repo=repo, workspace=WorkspaceConfig(root=workspace_root)).resolved()

    result = complete_delivery(config, tracker, store, "1")

    assert result.ok is True
    assert (repo / "feature.txt").read_text() == "feature\n"


def test_delivery_failure_keeps_worktree_and_moves_to_needs_input(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)
    workspace_root = tmp_path / "workspaces"
    worktree = workspace_root / "repo" / "CF-1"
    _run(repo, "worktree", "add", "-b", "codex-fleet/CF-1", str(worktree))
    (repo / "dirty.txt").write_text("dirty\n")

    item = WorkItem(id="1", identifier="CF-1", title="Feature", description=None, state="Merge")
    tracker = MemoryTracker([item], active_states=["Ready"])
    store = RunStore(tmp_path / "runs.sqlite3")
    store.upsert_run(
        run_id="run-1",
        item_id="1",
        identifier="CF-1",
        status=RunStatus.NEEDS_INPUT.value,
        branch_name="codex-fleet/CF-1",
        worktree_path=str(worktree),
    )
    config = FleetConfig(repo=repo, workspace=WorkspaceConfig(root=workspace_root)).resolved()

    result = complete_delivery(config, tracker, store, "1")

    assert result.ok is False
    assert tracker.fetch_items_by_ids(["1"])[0].state == "Needs Human Input"
    assert worktree.exists()
    assert "uncommitted changes" in tracker.comments["1"][-1]


def test_delivery_final_checks_run_after_merge_and_roll_back_on_failure(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)
    workspace_root = tmp_path / "workspaces"
    worktree = workspace_root / "repo" / "CF-1"
    _run(repo, "worktree", "add", "-b", "codex-fleet/CF-1", str(worktree), "main")
    (worktree / "feature.txt").write_text("feature\n")
    _run(worktree, "add", ".")
    _run(worktree, "commit", "-m", "feature")
    original_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, text=True, capture_output=True, check=True).stdout.strip()

    item = WorkItem(id="1", identifier="CF-1", title="Feature", description=None, state="Merge")
    tracker = MemoryTracker([item], active_states=["Ready"])
    store = RunStore(tmp_path / "runs.sqlite3")
    store.upsert_workspace_lifecycle(
        item_id="1",
        root_item_id="1",
        branch_name="codex-fleet/CF-1",
        worktree_path=str(worktree),
        lifecycle_status="active",
        target_branch="main",
    )
    config = FleetConfig(
        repo=repo,
        workspace=WorkspaceConfig(root=workspace_root),
        delivery=DeliveryConfig(
            final_check_commands=[
                "python -c \"from pathlib import Path; raise SystemExit(7 if Path('feature.txt').exists() else 0)\""
            ]
        ),
    ).resolved()

    result = complete_delivery(config, tracker, store, "1")

    assert result.ok is False
    assert result.error == "final checks failed"
    assert tracker.fetch_items_by_ids(["1"])[0].state == "Needs Human Input"
    assert "Delivery final check failed" in tracker.comments["1"][-1]
    assert subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, text=True, capture_output=True, check=True).stdout.strip() == original_head
    assert not (repo / "feature.txt").exists()
    assert worktree.exists()
    branches = subprocess.run(["git", "branch", "--format=%(refname:short)"], cwd=repo, text=True, capture_output=True, check=True).stdout
    assert "codex-fleet/CF-1" in branches

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from codex_fleet.store import RunStore, StoredRun, TaskMetadata

_ROLE_PRIORITY = {
    "test_reviewer": 40,
    "quality_reviewer": 30,
    "implementer": 20,
    "planner": 10,
}


def best_proof_run(runs: list[StoredRun]) -> StoredRun | None:
    candidates = [(index, run) for index, run in enumerate(runs) if _has_proof(run)]
    if not candidates:
        return next((run for run in runs if run.agent_role in {"test_reviewer", "quality_reviewer", "implementer", "planner"}), None)
    return max(candidates, key=lambda candidate: (*proof_score(candidate[1]), -candidate[0]))[1]


def proof_score(run: StoredRun) -> tuple[int, int, str]:
    settings = run.settings if isinstance(run.settings, dict) else {}
    proof_kind = _first_string(settings.get("proof_kind")) or ""
    proof_status = _first_string(settings.get("proof_status")) or _first_string(settings.get("test_proof_status")) or ""
    strength = 0
    if _first_string(settings.get("test_video_url")) or _first_string(settings.get("test_video_path")):
        strength = 50
    elif _string_list(settings.get("screenshot_paths")):
        strength = 40
    elif proof_kind == "browser_video" or proof_status in {"passed", "video_failed"}:
        strength = 35
    elif proof_kind == "cli_logs" or proof_status.startswith("cli_"):
        strength = 25
    elif proof_kind == "transcript_only" or proof_status == "transcript_only":
        strength = 10
    role = _ROLE_PRIORITY.get(str(run.agent_role or ""), 0)
    return (strength, role, run.identifier)


def build_parent_proof_settings(store: RunStore, child_metadata: Sequence[TaskMetadata]) -> dict[str, object]:
    runs = [run for metadata in child_metadata if (run := store.latest_run_for_item(str(metadata.item_id))) is not None]
    run = best_proof_run(runs)
    if run is None:
        return {}
    settings = run.settings if isinstance(run.settings, dict) else {}
    proof: dict[str, object] = {
        "proof_source_run_id": run.id,
        "proof_source_identifier": run.identifier,
        "proof_source_role": run.agent_role,
        "branch_name": run.branch_name,
        "worktree_path": run.worktree_path,
    }
    for key in (
        "preview_url",
        "test_video_path",
        "test_video_url",
        "screenshot_paths",
        "test_proof_status",
        "proof_status",
        "proof_kind",
        "proof_warning",
        "proof_log_paths",
    ):
        value = settings.get(key)
        if value:
            proof[key] = value
    return {key: value for key, value in proof.items() if value is not None}


def _has_proof(run: StoredRun) -> bool:
    settings = run.settings if isinstance(run.settings, dict) else {}
    return any(
        settings.get(key)
        for key in ("preview_url", "test_video_path", "test_video_url", "screenshot_paths", "test_proof_status", "proof_status", "proof_kind", "proof_log_paths")
    )


def _first_string(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if item is not None and str(item).strip()]

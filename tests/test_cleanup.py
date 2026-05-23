from __future__ import annotations

import subprocess
from pathlib import Path

from codex_fleet.cleanup import apply_cleanup, plan_cleanup


def _run(repo: Path, *command: str) -> None:
    subprocess.run(["git", *command], cwd=repo, text=True, capture_output=True, check=True)


def _init(repo: Path) -> None:
    _run(repo, "init", "-b", "main")
    _run(repo, "config", "user.email", "codex-fleet-local@example.invalid")
    _run(repo, "config", "user.name", "codex-fleet local")
    (repo / "README.md").write_text("base\n")
    _run(repo, "add", ".")
    _run(repo, "commit", "-m", "base")


def test_cleanup_reports_merged_duplicate_suffix_branches(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)
    _run(repo, "branch", "codex-fleet/CF-1-2")
    _run(repo, "branch", "codex-fleet/CF-1-3")

    plan = plan_cleanup(repo)

    assert {candidate.branch for candidate in plan.candidates} == {"codex-fleet/CF-1-2", "codex-fleet/CF-1-3"}
    assert all(candidate.safe_to_delete for candidate in plan.candidates)
    assert all("duplicate" in candidate.reason for candidate in plan.candidates)


def test_cleanup_apply_deletes_only_safe_local_branches(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)
    _run(repo, "branch", "codex-fleet/CF-1-2")
    _run(repo, "checkout", "-b", "codex-fleet/CF-1-3")
    (repo / "feature.txt").write_text("feature\n")
    _run(repo, "add", ".")
    _run(repo, "commit", "-m", "feature")
    _run(repo, "checkout", "main")

    apply_cleanup(repo)

    branches = subprocess.run(
        ["git", "branch", "--format=%(refname:short)"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.splitlines()
    assert "codex-fleet/CF-1-2" not in branches
    assert "codex-fleet/CF-1-3" in branches

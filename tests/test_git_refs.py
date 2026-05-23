from __future__ import annotations

import subprocess
from pathlib import Path

from codex_fleet.git_refs import default_target_branch, resolve_target_branch


def _run(repo: Path, *command: str) -> None:
    subprocess.run(["git", *command], cwd=repo, text=True, capture_output=True, check=True)


def _init(repo: Path) -> None:
    _run(repo, "init")
    _run(repo, "config", "user.email", "codex-fleet-local@example.invalid")
    _run(repo, "config", "user.name", "codex-fleet local")
    (repo / "README.md").write_text("base\n")
    _run(repo, "add", ".")
    _run(repo, "commit", "-m", "base")


def test_default_target_branch_uses_actual_git_init_branch(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)

    actual = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()

    assert default_target_branch(repo) == actual


def test_resolve_target_branch_falls_back_from_missing_default_main(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _init(repo)

    actual = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()

    assert resolve_target_branch(repo, "main") == actual

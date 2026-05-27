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


def test_default_target_branch_uses_single_nonstandard_branch(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _run(repo, "init", "-b", "trunk")
    _run(repo, "config", "user.email", "codex-fleet-local@example.invalid")
    _run(repo, "config", "user.name", "codex-fleet local")
    (repo / "README.md").write_text("base\n")
    _run(repo, "add", ".")
    _run(repo, "commit", "-m", "base")

    assert default_target_branch(repo) == "trunk"


def test_default_target_branch_does_not_use_checked_out_feature_branch(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _run(repo, "init", "-b", "trunk")
    _run(repo, "config", "user.email", "codex-fleet-local@example.invalid")
    _run(repo, "config", "user.name", "codex-fleet local")
    (repo / "README.md").write_text("base\n")
    _run(repo, "add", ".")
    _run(repo, "commit", "-m", "base")
    _run(repo, "switch", "-c", "feature/current-work")

    assert default_target_branch(repo) == "main"


def test_default_target_branch_uses_origin_head_for_nonstandard_branch(tmp_path: Path) -> None:
    remote = tmp_path / "repo.git"
    subprocess.run(["git", "init", "--bare", str(remote)], text=True, capture_output=True, check=True)

    source = tmp_path / "source"
    source.mkdir()
    _run(source, "init", "-b", "trunk")
    _run(source, "config", "user.email", "codex-fleet-local@example.invalid")
    _run(source, "config", "user.name", "codex-fleet local")
    (source / "README.md").write_text("base\n")
    _run(source, "add", ".")
    _run(source, "commit", "-m", "base")
    _run(source, "remote", "add", "origin", str(remote))
    _run(source, "push", "-u", "origin", "trunk")
    subprocess.run(
        ["git", "symbolic-ref", "HEAD", "refs/heads/trunk"],
        cwd=remote,
        text=True,
        capture_output=True,
        check=True,
    )

    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", str(remote), str(clone)], text=True, capture_output=True, check=True)
    _run(clone, "switch", "-c", "feature/current-work")

    assert default_target_branch(clone) == "trunk"

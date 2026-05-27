from __future__ import annotations

import subprocess
from pathlib import Path


def branch_exists(repo: Path, branch: str) -> bool:
    if not branch:
        return False
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", branch],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


def default_target_branch(repo: Path) -> str:
    for branch in ("main", "master"):
        if branch_exists(repo, branch):
            return branch
    remote_default = _origin_head_branch(repo)
    if remote_default and branch_exists(repo, remote_default):
        return remote_default
    local_branches = _local_branches(repo)
    if len(local_branches) == 1:
        return local_branches[0]
    return "main"


def _origin_head_branch(repo: Path) -> str:
    result = subprocess.run(
        ["git", "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    value = result.stdout.strip()
    if result.returncode != 0 or not value.startswith("origin/"):
        return ""
    return value.removeprefix("origin/")


def _local_branches(repo: Path) -> list[str]:
    result = subprocess.run(
        ["git", "branch", "--format=%(refname:short)"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def resolve_target_branch(repo: Path, preferred: object | None = None) -> str:
    branch = str(preferred or "").strip()
    if branch and branch_exists(repo, branch):
        return branch
    if branch and branch != "main":
        return branch
    return default_target_branch(repo)

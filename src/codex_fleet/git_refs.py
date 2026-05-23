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
    current = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    return current.stdout.strip() or "main"


def resolve_target_branch(repo: Path, preferred: object | None = None) -> str:
    branch = str(preferred or "").strip()
    if branch and branch_exists(repo, branch):
        return branch
    if branch and branch != "main":
        return branch
    return default_target_branch(repo)

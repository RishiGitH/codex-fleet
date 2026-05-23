from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

SUFFIX_BRANCH_RE = re.compile(r"^codex-fleet/.+-\d+-\d+$")


@dataclass(frozen=True)
class CleanupCandidate:
    branch: str
    commit: str
    reason: str
    safe_to_delete: bool


@dataclass(frozen=True)
class CleanupPlan:
    base_branch: str
    candidates: tuple[CleanupCandidate, ...]
    pruned_worktrees: bool = False


def plan_cleanup(repo: Path, *, base_branch: str = "main") -> CleanupPlan:
    branches = _branches(repo)
    candidates: list[CleanupCandidate] = []
    commits: dict[str, list[str]] = {}
    for branch, commit in branches:
        commits.setdefault(commit, []).append(branch)
    for branch, commit in branches:
        if not _looks_stale(branch):
            continue
        merged = _is_merged(repo, branch, base_branch)
        duplicate = len(commits.get(commit, [])) > 1
        reason = "merged suffix branch"
        if duplicate:
            reason = "duplicate merged suffix branch" if merged else "duplicate suffix branch"
        candidates.append(CleanupCandidate(branch=branch, commit=commit, reason=reason, safe_to_delete=merged))
    return CleanupPlan(base_branch=base_branch, candidates=tuple(candidates))


def apply_cleanup(repo: Path, *, base_branch: str = "main") -> CleanupPlan:
    plan = plan_cleanup(repo, base_branch=base_branch)
    for candidate in plan.candidates:
        if candidate.safe_to_delete:
            _run(["git", "branch", "-d", candidate.branch], repo)
    _run(["git", "worktree", "prune"], repo)
    return CleanupPlan(base_branch=base_branch, candidates=plan.candidates, pruned_worktrees=True)


def _looks_stale(branch: str) -> bool:
    return bool(SUFFIX_BRANCH_RE.match(branch)) or branch.startswith("codex-worktree-")


def _branches(repo: Path) -> list[tuple[str, str]]:
    result = _run(["git", "for-each-ref", "--format=%(refname:short) %(objectname:short)", "refs/heads"], repo)
    if result.returncode != 0:
        return []
    rows: list[tuple[str, str]] = []
    for line in result.stdout.splitlines():
        branch, _, commit = line.partition(" ")
        if branch and commit:
            rows.append((branch, commit))
    return rows


def _is_merged(repo: Path, branch: str, base_branch: str) -> bool:
    result = _run(["git", "merge-base", "--is-ancestor", branch, base_branch], repo)
    return result.returncode == 0


def _run(command: list[str], repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=repo, text=True, capture_output=True, check=False)

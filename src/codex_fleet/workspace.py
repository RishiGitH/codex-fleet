from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from codex_fleet.models import WorkItem


class WorkspaceError(RuntimeError):
    pass


@dataclass(frozen=True)
class Workspace:
    path: Path
    branch_name: str
    created_now: bool


class WorktreeManager:
    def __init__(self, repo: Path, root: Path) -> None:
        self.repo = repo.expanduser().absolute()
        self.root = root.expanduser().absolute()

    def prepare(self, item: WorkItem, *, base_branch: str | None = None) -> Workspace:
        return self.prepare_named(
            workspace_key=item.safe_identifier,
            branch_name=item.branch_name or f"codex-fleet/{item.safe_identifier}",
            base_branch=base_branch,
        )

    def prepare_named(self, *, workspace_key: str, branch_name: str, base_branch: str | None = None) -> Workspace:
        self._validate_repo()
        self.root.mkdir(parents=True, exist_ok=True)
        safe_key = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in workspace_key)
        branch = branch_name
        path = (self.root / self.repo.name / safe_key).absolute()
        self._ensure_under_root(path)

        if path.exists():
            self._validate_existing_workspace(path, branch)
            if base_branch:
                self._fast_forward_existing(path, base_branch)
            return Workspace(path=path, branch_name=branch, created_now=False)

        path.parent.mkdir(parents=True, exist_ok=True)
        command = ["git", "worktree", "add", "-b", branch, str(path)]
        if base_branch:
            command.append(base_branch)
        result = subprocess.run(command, cwd=self.repo, text=True, capture_output=True, check=False)
        if result.returncode != 0:
            if self._looks_like_stale_worktree(result.stderr):
                self._prune_stale_worktrees()
                retry_primary = subprocess.run(command, cwd=self.repo, text=True, capture_output=True, check=False)
                if retry_primary.returncode == 0:
                    return Workspace(path=path, branch_name=branch, created_now=True)
                result = retry_primary
            # Branch may already exist from a previous attempt. Reattach the
            # canonical path instead of creating a suffixed branch.
            fallback = subprocess.run(
                ["git", "worktree", "add", str(path), branch],
                cwd=self.repo,
                text=True,
                capture_output=True,
                check=False,
            )
            if fallback.returncode == 0:
                return Workspace(path=path, branch_name=branch, created_now=True)
            if self._looks_like_stale_worktree(fallback.stderr):
                self._prune_stale_worktrees()
                retry_fallback = subprocess.run(
                    ["git", "worktree", "add", str(path), branch],
                    cwd=self.repo,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                if retry_fallback.returncode == 0:
                    return Workspace(path=path, branch_name=branch, created_now=True)
                fallback = retry_fallback
                forced_fallback = subprocess.run(
                    ["git", "worktree", "add", "-f", str(path), branch],
                    cwd=self.repo,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                if forced_fallback.returncode == 0:
                    return Workspace(path=path, branch_name=branch, created_now=True)
                fallback = forced_fallback

            raise WorkspaceError(
                "Failed to create canonical git worktree. "
                "codex-fleet will not create suffixed retry branches automatically. "
                f"branch={branch} path={path} primary={result.stderr.strip()} fallback={fallback.stderr.strip()}"
            )
        return Workspace(path=path, branch_name=branch, created_now=True)

    def _fast_forward_existing(self, path: Path, base_branch: str) -> None:
        result = subprocess.run(
            ["git", "merge", "--ff-only", base_branch],
            cwd=path,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise WorkspaceError(
                "Existing worktree could not fast-forward to dependency branch. "
                f"base_branch={base_branch} stderr={result.stderr.strip()}"
            )

    def _validate_existing_workspace(self, path: Path, branch: str) -> None:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=path,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise WorkspaceError(f"Workspace path exists but is not a git checkout: {path}")
        current = result.stdout.strip()
        if current != branch:
            raise WorkspaceError(f"Workspace path is checked out on {current}, expected {branch}: {path}")

    def _looks_like_stale_worktree(self, stderr: str) -> bool:
        lowered = stderr.lower()
        return "missing but already registered worktree" in lowered or "use 'add -f' to override" in lowered

    def _prune_stale_worktrees(self) -> None:
        self._ensure_under_root(self.root)
        subprocess.run(["git", "worktree", "prune"], cwd=self.repo, text=True, capture_output=True, check=False)

    def _validate_repo(self) -> None:
        if not self.repo.exists():
            raise WorkspaceError(f"Repo does not exist: {self.repo}")
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=self.repo,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise WorkspaceError(f"Not a git repository: {self.repo}")

    def _ensure_under_root(self, path: Path) -> None:
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise WorkspaceError(f"Workspace path escaped root: {path}") from exc

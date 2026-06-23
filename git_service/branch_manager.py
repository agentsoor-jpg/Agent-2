"""Branch manager — create, list, switch, delete git branches via subprocess."""

import subprocess
import logging
from typing import Any

logger = logging.getLogger(__name__)


def _run_git(repo_path: str, args: list[str]) -> tuple[int, str, str]:
    """Run a git command and return (returncode, stdout, stderr)."""
    try:
        result = subprocess.run(
            ["git", "-C", repo_path] + args,
            capture_output=True,
            timeout=30,
        )
        return result.returncode, result.stdout.decode().strip(), result.stderr.decode().strip()
    except subprocess.TimeoutExpired:
        return 1, "", "git command timed out"
    except FileNotFoundError:
        return 1, "", "git not found in PATH"


def is_repo(repo_path: str) -> bool:
    """Check if the path is a git repository."""
    rc, _, _ = _run_git(repo_path, ["rev-parse", "--git-dir"])
    return rc == 0


def init_repo(repo_path: str) -> bool:
    """Initialize a new git repository."""
    rc, _, err = _run_git(repo_path, ["init"])
    if rc != 0:
        logger.error("git init failed: %s", err)
    return rc == 0


def create_branch(repo_path: str, branch_name: str, from_branch: str = "") -> dict[str, Any]:
    """Create a new branch, optionally from a specific base."""
    if not is_repo(repo_path):
        return {"success": False, "error": "Not a git repository"}

    base = from_branch or "HEAD"
    rc, out, err = _run_git(repo_path, ["checkout", "-b", branch_name, base])
    if rc != 0:
        # Branch may already exist — try without -b
        rc2, _, err2 = _run_git(repo_path, ["branch", branch_name, base])
        if rc2 != 0:
            return {"success": False, "error": err or err2}
        return {"success": True, "branch": branch_name, "base": base, "checked_out": False}

    return {"success": True, "branch": branch_name, "base": base, "checked_out": True}


def list_branches(repo_path: str, remote: bool = False) -> dict[str, Any]:
    """List all branches (local or remote)."""
    if not is_repo(repo_path):
        return {"success": False, "error": "Not a git repository", "branches": []}

    args = ["branch", "--format=%(refname:short)"]
    if remote:
        args.insert(1, "-r")

    rc, out, err = _run_git(repo_path, args)
    if rc != 0:
        return {"success": False, "error": err, "branches": []}

    branches = [b.strip() for b in out.split("\n") if b.strip()]
    return {"success": True, "branches": branches}


def switch_branch(repo_path: str, branch_name: str) -> dict[str, Any]:
    """Switch to an existing branch."""
    if not is_repo(repo_path):
        return {"success": False, "error": "Not a git repository"}

    rc, _, err = _run_git(repo_path, ["checkout", branch_name])
    if rc != 0:
        return {"success": False, "error": err}
    return {"success": True, "branch": branch_name}


def delete_branch(repo_path: str, branch_name: str, force: bool = False) -> dict[str, Any]:
    """Delete a branch."""
    if not is_repo(repo_path):
        return {"success": False, "error": "Not a git repository"}

    flag = "-D" if force else "-d"
    rc, _, err = _run_git(repo_path, ["branch", flag, branch_name])
    if rc != 0:
        return {"success": False, "error": err}
    return {"success": True, "deleted": branch_name}


def current_branch(repo_path: str) -> str | None:
    """Return the name of the current branch, or None if not a repo."""
    rc, out, _ = _run_git(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"])
    if rc != 0:
        return None
    return out

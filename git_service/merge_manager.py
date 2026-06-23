"""Merge manager — merge branches, resolve conflicts, abort merges via subprocess."""

import subprocess
import logging
from typing import Any

logger = logging.getLogger(__name__)


def _run_git(repo_path: str, args: list[str]) -> tuple[int, str, str]:
    try:
        result = subprocess.run(
            ["git", "-C", repo_path] + args,
            capture_output=True,
            timeout=60,
        )
        return result.returncode, result.stdout.decode().strip(), result.stderr.decode().strip()
    except subprocess.TimeoutExpired:
        return 1, "", "git command timed out"
    except FileNotFoundError:
        return 1, "", "git not found in PATH"


def merge_branch(
    repo_path: str,
    branch_name: str,
    no_ff: bool = False,
    squash: bool = False,
) -> dict[str, Any]:
    """Merge a branch into the current branch."""
    args = ["merge"]
    if no_ff:
        args.append("--no-ff")
    if squash:
        args.append("--squash")
    args.append(branch_name)

    rc, out, err = _run_git(repo_path, args)

    if rc == 0:
        return {
            "success": True,
            "merged": branch_name,
            "output": out,
            "conflicts": [],
        }

    # Check for conflicts
    conflicts = get_conflicts(repo_path)
    if conflicts:
        return {
            "success": False,
            "error": "Merge conflicts detected",
            "conflicts": conflicts,
            "output": out,
            "stderr": err,
        }

    return {
        "success": False,
        "error": err or out,
        "conflicts": [],
        "output": out,
    }


def get_conflicts(repo_path: str) -> list[str]:
    """Return list of files with merge conflicts."""
    rc, out, _ = _run_git(repo_path, ["diff", "--name-only", "--diff-filter=U"])
    if rc != 0:
        return []
    return [f.strip() for f in out.split("\n") if f.strip()]


def resolve_conflict(repo_path: str, filepath: str, resolution: str = "ours") -> dict[str, Any]:
    """Resolve a conflict for a specific file.

    resolution options: 'ours', 'theirs', or a file path with resolved content.
    """
    if resolution == "ours":
        rc, _, err = _run_git(repo_path, ["checkout", "--ours", filepath])
    elif resolution == "theirs":
        rc, _, err = _run_git(repo_path, ["checkout", "--theirs", filepath])
    else:
        # resolution is treated as file content
        import pathlib
        target = pathlib.Path(repo_path) / filepath
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(resolution, encoding="utf-8")
        rc = 0
        err = ""

    if rc != 0:
        return {"success": False, "error": err}

    # Stage the resolved file
    rc2, _, err2 = _run_git(repo_path, ["add", filepath])
    if rc2 != 0:
        return {"success": False, "error": err2}

    return {"success": True, "file": filepath, "resolution": resolution}


def abort_merge(repo_path: str) -> dict[str, Any]:
    """Abort an in-progress merge."""
    rc, _, err = _run_git(repo_path, ["merge", "--abort"])
    if rc != 0:
        return {"success": False, "error": err}
    return {"success": True, "aborted": True}


def continue_merge(repo_path: str, message: str | None = None) -> dict[str, Any]:
    """Continue a merge after resolving conflicts."""
    args = ["merge", "--continue"]
    if message:
        args.extend(["-m", message])
    else:
        args.append("--no-edit")

    rc, out, err = _run_git(repo_path, args)
    if rc != 0:
        return {"success": False, "error": err, "conflicts": get_conflicts(repo_path)}
    return {"success": True, "output": out}


def is_merging(repo_path: str) -> bool:
    """Check if a merge is in progress."""
    import pathlib
    merge_head = pathlib.Path(repo_path) / ".git" / "MERGE_HEAD"
    return merge_head.exists()


def rebase_branch(repo_path: str, onto: str) -> dict[str, Any]:
    """Rebase the current branch onto another branch."""
    rc, out, err = _run_git(repo_path, ["rebase", onto])
    if rc == 0:
        return {"success": True, "output": out}

    conflicts = get_conflicts(repo_path)
    return {
        "success": False,
        "error": err or "Rebase conflicts",
        "conflicts": conflicts,
        "output": out,
    }


def abort_rebase(repo_path: str) -> dict[str, Any]:
    """Abort an in-progress rebase."""
    rc, _, err = _run_git(repo_path, ["rebase", "--abort"])
    if rc != 0:
        return {"success": False, "error": err}
    return {"success": True}

"""Commit manager — stage, commit, and inspect changes via subprocess."""

import subprocess
import logging
from typing import Any

logger = logging.getLogger(__name__)


def _run_git(repo_path: str, args: list[str]) -> tuple[int, str, str]:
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


def stage_all(repo_path: str) -> dict[str, Any]:
    """Stage all changes (git add -A)."""
    rc, _, err = _run_git(repo_path, ["add", "-A"])
    if rc != 0:
        return {"success": False, "error": err}
    return {"success": True}


def stage_files(repo_path: str, files: list[str]) -> dict[str, Any]:
    """Stage specific files."""
    if not files:
        return {"success": False, "error": "No files specified"}
    rc, _, err = _run_git(repo_path, ["add"] + files)
    if rc != 0:
        return {"success": False, "error": err}
    return {"success": True, "files": files}


def commit(repo_path: str, message: str, author: str | None = None) -> dict[str, Any]:
    """Create a commit with the given message."""
    if not message:
        return {"success": False, "error": "Commit message is required"}

    args = ["commit", "-m", message]
    if author:
        args.extend(["--author", author])

    rc, out, err = _run_git(repo_path, args)
    if rc != 0:
        return {"success": False, "error": err}

    # Get the commit hash
    rc2, hash_out, _ = _run_git(repo_path, ["rev-parse", "HEAD"])
    commit_hash = hash_out if rc2 == 0 else ""

    return {"success": True, "commit_hash": commit_hash, "message": message}


def get_status(repo_path: str) -> dict[str, Any]:
    """Get git status in porcelain format."""
    rc, out, err = _run_git(repo_path, ["status", "--porcelain"])
    if rc != 0:
        return {"success": False, "error": err, "files": []}

    files = []
    for line in out.split("\n"):
        if not line.strip():
            continue
        status = line[:2].strip()
        filepath = line[3:].strip() if len(line) > 3 else ""
        files.append({"status": status, "file": filepath})

    return {"success": True, "files": files}


def get_diff(repo_path: str, staged: bool = True) -> dict[str, Any]:
    """Get the diff of staged or unstaged changes."""
    args = ["diff"]
    if staged:
        args.append("--cached")

    rc, out, err = _run_git(repo_path, args)
    if rc != 0:
        return {"success": False, "error": err, "diff": ""}
    return {"success": True, "diff": out}


def get_log(repo_path: str, limit: int = 10) -> dict[str, Any]:
    """Get recent commit log."""
    rc, out, err = _run_git(
        repo_path,
        ["log", f"-{limit}", "--format=%H|%an|%ae|%ai|%s"],
    )
    if rc != 0:
        return {"success": False, "error": err, "commits": []}

    commits = []
    for line in out.split("\n"):
        if not line.strip():
            continue
        parts = line.split("|", 4)
        if len(parts) == 5:
            commits.append({
                "hash": parts[0],
                "author": parts[1],
                "email": parts[2],
                "date": parts[3],
                "message": parts[4],
            })

    return {"success": True, "commits": commits}


def amend(repo_path: str, message: str | None = None) -> dict[str, Any]:
    """Amend the last commit."""
    args = ["commit", "--amend"]
    if message:
        args.extend(["-m", message])
    else:
        args.append("--no-edit")

    rc, _, err = _run_git(repo_path, args)
    if rc != 0:
        return {"success": False, "error": err}

    rc2, hash_out, _ = _run_git(repo_path, ["rev-parse", "HEAD"])
    return {"success": True, "commit_hash": hash_out if rc2 == 0 else ""}

"""Unit tests for git_service modules."""
import os
import tempfile
import subprocess
import pytest
from git_service.branch_manager import init_repo, is_repo, create_branch, current_branch, list_branches, switch_branch
from git_service.commit_manager import stage_all, commit, get_status, get_log
from git_service.merge_manager import merge_branch, get_conflicts, abort_merge


@pytest.fixture
def git_repo():
    """Create a temporary git repository for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        init_repo(tmpdir)
        # Set local git config for commits
        subprocess.run(["git", "-C", tmpdir, "config", "user.email", "test@aios.local"], capture_output=True)
        subprocess.run(["git", "-C", tmpdir, "config", "user.name", "AIOS Test"], capture_output=True)
        # Create a test file and make initial commit
        test_file = os.path.join(tmpdir, "test.txt")
        with open(test_file, "w") as f:
            f.write("initial content")
        stage_all(tmpdir)
        subprocess.run(
            ["git", "-C", tmpdir, "commit", "-m", "initial"],
            capture_output=True,
        )
        yield tmpdir


class TestBranchManager:
    def test_is_repo(self, git_repo):
        assert is_repo(git_repo)

    def test_not_repo(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            assert not is_repo(tmpdir)

    def test_create_branch(self, git_repo):
        result = create_branch(git_repo, "feature-1")
        assert result["success"]
        assert result["branch"] == "feature-1"

    def test_current_branch(self, git_repo):
        branch = current_branch(git_repo)
        assert branch in ("main", "master")

    def test_list_branches(self, git_repo):
        result = list_branches(git_repo)
        assert result["success"]
        assert len(result["branches"]) >= 1


class TestCommitManager:
    def test_stage_and_commit(self, git_repo):
        # Modify file
        with open(os.path.join(git_repo, "test.txt"), "a") as f:
            f.write("\nnew line")
        result = stage_all(git_repo)
        assert result["success"]
        result = commit(git_repo, "test commit")
        assert result["success"]
        assert result["commit_hash"]

    def test_get_status(self, git_repo):
        result = get_status(git_repo)
        assert result["success"]

    def test_get_log(self, git_repo):
        result = get_log(git_repo)
        assert result["success"]
        assert len(result["commits"]) >= 1


class TestMergeManager:
    def test_merge_no_conflict(self, git_repo):
        # Create and checkout a new branch
        create_branch(git_repo, "feature")
        # Make a change on feature branch
        with open(os.path.join(git_repo, "feature.txt"), "w") as f:
            f.write("feature content")
        stage_all(git_repo)
        commit(git_repo, "feature commit")

        # Go back to main/master
        main_branch = current_branch(git_repo)
        if main_branch:
            switch_branch(git_repo, main_branch)

        # Merge feature
        result = merge_branch(git_repo, "feature")
        assert result["success"]
        assert result["merged"] == "feature"

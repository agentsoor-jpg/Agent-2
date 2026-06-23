"""Test runner — runs unit tests, integration tests, and smoke tests.

Uses pytest under the hood. Supports filtering by marker, parallel execution,
and structured result reporting.
"""

import os
import json
import subprocess
import time
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", "."))
TEST_DIR = PROJECT_ROOT / "tests"


class TestRunner:
    """Runs tests via pytest and collects structured results."""

    def __init__(self, test_dir: str | None = None) -> None:
        self._test_dir = Path(test_dir) if test_dir else TEST_DIR

    def run_unit_tests(self, verbose: bool = True) -> dict[str, Any]:
        """Run unit tests."""
        return self._run_pytest(
            args=[str(self._test_dir / "unit")],
            marker="unit",
            verbose=verbose,
        )

    def run_integration_tests(self, verbose: bool = True) -> dict[str, Any]:
        """Run integration tests."""
        return self._run_pytest(
            args=[str(self._test_dir / "integration")],
            marker="integration",
            verbose=verbose,
        )

    def run_smoke_tests(self, verbose: bool = True) -> dict[str, Any]:
        """Run smoke tests."""
        return self._run_pytest(
            args=[str(self._test_dir / "smoke")],
            marker="smoke",
            verbose=verbose,
        )

    def run_all(self, verbose: bool = True) -> dict[str, Any]:
        """Run all tests."""
        return self._run_pytest(
            args=[str(self._test_dir)],
            verbose=verbose,
        )

    def run_lint(self) -> dict[str, Any]:
        """Run Python linting via py_compile."""
        results: list[dict[str, Any]] = []
        py_files = list(PROJECT_ROOT.rglob("*.py"))
        exclude = {".git", "__pycache__", "node_modules", ".venv", "venv", "source"}

        for py_file in py_files:
            if any(part in exclude for part in py_file.parts):
                continue
            result = subprocess.run(
                ["python", "-m", "py_compile", str(py_file)],
                capture_output=True,
                timeout=10,
            )
            if result.returncode != 0:
                results.append({
                    "file": str(py_file.relative_to(PROJECT_ROOT)),
                    "error": result.stderr.decode().strip(),
                })

        return {
            "success": len(results) == 0,
            "errors": results,
            "files_checked": len(py_files),
        }

    def _run_pytest(
        self,
        args: list[str],
        marker: str | None = None,
        verbose: bool = True,
    ) -> dict[str, Any]:
        """Run pytest with given arguments."""
        cmd = ["python", "-m", "pytest"]
        if verbose:
            cmd.append("-v")
        if marker:
            cmd.extend(["-m", marker])
        cmd.extend(["--tb=short", "--json-report", "--json-report-file=-"])
        cmd.extend(args)

        start = time.time()
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                timeout=120,
                cwd=str(PROJECT_ROOT),
            )
            duration = round(time.time() - start, 3)

            # Parse output
            stdout = result.stdout.decode()
            stderr = result.stderr.decode()

            # Try to parse JSON report
            report: dict[str, Any] = {}
            try:
                # JSON report is on the last line or in stderr
                for line in stdout.split("\n") + stderr.split("\n"):
                    line = line.strip()
                    if line.startswith("{") and "summary" in line:
                        report = json.loads(line)
                        break
            except (json.JSONDecodeError, IndexError):
                pass

            # Parse summary from stdout
            passed = stdout.count(" passed")
            failed = stdout.count(" failed")
            errors = stdout.count(" error")

            return {
                "success": result.returncode == 0,
                "returncode": result.returncode,
                "passed": passed,
                "failed": failed,
                "errors": errors,
                "duration_s": duration,
                "stdout": stdout[-2000:] if verbose else "",
                "stderr": stderr[-1000:] if verbose else "",
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "Test execution timed out (120s)",
                "duration_s": round(time.time() - start, 3),
            }
        except FileNotFoundError:
            return {
                "success": False,
                "error": "pytest not installed",
            }


test_runner = TestRunner()

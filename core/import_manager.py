"""
Import Manager - Safely imports repositories into workspace
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import os
import shutil
from pathlib import Path


@dataclass
class ImportResult:
    success: bool
    imported_files: List[str]
    skipped_files: List[str]
    detected_services: List[str]
    conflict_report: List[str]
    error: Optional[str] = None


class ImportManager:
    def __init__(self, workspace_path: str = "/workspaces"):
        self.workspace_path = Path(workspace_path)
        self._import_history = {}
    
    def import_repo(self, candidate: Dict, mode: str = "partial", workspace: str = "project") -> ImportResult:
        workspace_dir = self.workspace_path / workspace
        imported_files = []
        skipped_files = []
        detected_services = []
        conflicts = []
        
        try:
            workspace_dir.mkdir(parents=True, exist_ok=True)
            
            if mode == "scaffold_only":
                imported_files = self._import_scaffold(candidate, workspace_dir)
                detected_services = ["main_service"]
            elif mode == "partial":
                imported_files = self._import_partial(candidate, workspace_dir)
                detected_services = self._detect_services(candidate)
            elif mode == "full":
                imported_files = self._import_full(candidate, workspace_dir)
                detected_services = self._detect_services(candidate)
            
            return ImportResult(
                success=True,
                imported_files=imported_files,
                skipped_files=skipped_files,
                detected_services=detected_services,
                conflict_report=conflicts
            )
        except Exception as e:
            return ImportResult(
                success=False,
                imported_files=[],
                skipped_files=[],
                detected_services=[],
                conflict_report=[],
                error=str(e)
            )
    
    def _import_scaffold(self, candidate: Dict, workspace_dir: Path) -> List[str]:
        name = candidate.get("name", "project")
        files = [
            f"{name}/README.md",
            f"{name}/package.json",
            f"{name}/requirements.txt",
            f"{name}/src/__init__.py",
        ]
        
        for f in files:
            file_path = workspace_dir / f
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(f"# {f.split('/')[-1]}\n")
        
        return files
    
    def _import_partial(self, candidate: Dict, workspace_dir: Path) -> List[str]:
        files = self._import_scaffold(candidate, workspace_dir)
        
        services = candidate.get("stack", [])
        for service in services[:3]:
            service_file = f"{candidate.get('name', 'project')}/{service}/__init__.py"
            file_path = workspace_dir / service_file
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(f"# {service} module\n")
            files.append(service_file)
        
        return files
    
    def _import_full(self, candidate: Dict, workspace_dir: Path) -> List[str]:
        files = self._import_partial(candidate, workspace_dir)
        
        for subdir in ["models", "api", "services", "tests"]:
            subdir_file = f"{candidate.get('name', 'project')}/{subdir}/__init__.py"
            file_path = workspace_dir / subdir_file
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(f"# {subdir}\n")
            files.append(subdir_file)
        
        return files
    
    def _detect_services(self, candidate: Dict) -> List[str]:
        stack = candidate.get("stack", [])
        return [s for s in stack if s not in ["python", "typescript", "javascript"]]
    
    def rollback_import(self, workspace: str) -> bool:
        workspace_dir = self.workspace_path / workspace
        try:
            if workspace_dir.exists():
                shutil.rmtree(workspace_dir)
            return True
        except Exception:
            return False


import_manager = ImportManager()

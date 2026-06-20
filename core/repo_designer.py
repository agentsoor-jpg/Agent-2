"""
Repo Designer - Generates full project repository structure from roadmaps
"""
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FileTemplate:
    path: str
    name: str
    content: str
    language: str
    description: str


@dataclass
class FolderNode:
    path: str
    name: str
    files: List[FileTemplate] = field(default_factory=list)
    subfolders: List['FolderNode'] = field(default_factory=list)
    owner_agent: str = "openhands"
    description: str = ""


@dataclass
class RepoStructure:
    root: str
    folders: List[str]
    files: List[Dict]
    total_folders: int
    total_files: int
    architecture: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "root": self.root,
            "folders": self.folders,
            "files": self.files,
            "total_folders": self.total_folders,
            "total_files": self.total_files,
            "architecture": self.architecture
        }
    
    def to_tree(self) -> str:
        tree = f"{self.root}/\n"
        for folder in sorted(self.folders):
            indent = "  " * folder.count("/")
            tree += f"{indent}├── {folder.split('/')[-1]}/\n"
        return tree


class RepoDesigner:
    MAX_FOLDERS = 600
    MAX_FILES = 5000
    
    def __init__(self, workspace_path: str = "/workspaces"):
        self.workspace_path = Path(workspace_path)
        self._file_templates = self._load_templates()
    
    def _load_templates(self) -> Dict[str, str]:
        return {
            "python_init": "# {name} module\n",
            "python_model": "# Database models\nfrom sqlalchemy import Column, Integer, String, DateTime\nfrom sqlalchemy.ext.declarative import declarative_base\n\nBase = declarative_base()\n\nclass {class_name}(Base):\n    __tablename__ = \"{table_name}\"\n",
            "python_api": "# API routes\nfrom fastapi import APIRouter\n\nrouter = APIRouter()\n\n",
            "python_service": "# Business logic service\nclass {name}Service:\n    def __init__(self):\n        pass\n",
            "typescript_init": "// {name} module\nexport * from './{name}';\n",
            "typescript_component": "import React from 'react';\n\nexport const {name}: React.FC = () => {{\n  return <div>{name} Component</div>;\n}};\n",
            "typescript_api": "// API client\nexport async function {name}(params: any) {{\n  // API call\n}}\n",
            "dockerfile": "FROM python:3.12-slim\n\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install -r requirements.txt\n\nCOPY . .\n\nCMD [\"python\", \"main.py\"]\n",
            "docker_compose": "version: '3.8'\nservices:\n  app:\n    build: .\n    ports:\n      - \"8000:8000\"\n",
            "readme": "# {project_name}\n\n{description}\n\n## Setup\n\n## Development\n",
            "gitignore": "__pycache__/\n*.pyc\n.env\nnode_modules/\ndist/\n",
            "requirements": "# Python dependencies\nfastapi==0.109.0\nuvicorn==0.27.0\nsqlalchemy==2.0.0\n",
            "package_json": '{{"name": "{name}", "version": "1.0.0", "dependencies": {{"react": "^18.0.0"}}}}',
        }
    
    def create_structure(self, roadmap: Any, project_name: str = "project") -> RepoStructure:
        folders = []
        files = []
        
        # Backend structure
        backend_folders = [
            f"{project_name}/backend",
            f"{project_name}/backend/auth",
            f"{project_name}/backend/api",
            f"{project_name}/backend/models",
            f"{project_name}/backend/services",
            f"{project_name}/backend/database",
            f"{project_name}/backend/utils",
        ]
        
        for comp in roadmap.system_components:
            comp_id = comp.id.replace("_service", "")
            folders.append(f"{project_name}/backend/{comp_id}")
            folders.append(f"{project_name}/backend/{comp_id}/api")
            folders.append(f"{project_name}/backend/{comp_id}/models")
            folders.append(f"{project_name}/backend/{comp_id}/tests")
        
        # Frontend structure
        frontend_folders = [
            f"{project_name}/frontend",
            f"{project_name}/frontend/src",
            f"{project_name}/frontend/src/components",
            f"{project_name}/frontend/src/pages",
            f"{project_name}/frontend/src/services",
            f"{project_name}/frontend/src/utils",
            f"{project_name}/frontend/public",
        ]
        
        for comp in roadmap.system_components:
            if comp.type == "frontend":
                comp_id = comp.id.replace("_app", "")
                folders.append(f"{project_name}/frontend/src/{comp_id}")
        
        # Shared/Infrastructure
        shared_folders = [
            f"{project_name}/shared",
            f"{project_name}/docker",
            f"{project_name}/scripts",
            f"{project_name}/docs",
            f"{project_name}/tests",
        ]
        
        folders.extend(backend_folders + frontend_folders + shared_folders)
        folders = list(set(folders))
        
        # Check limits
        if len(folders) > self.MAX_FOLDERS:
            raise ValueError(f"Generated structure exceeds {self.MAX_FOLDERS} folders limit")
        
        # Generate files
        files.extend(self._create_backend_files(project_name, roadmap))
        files.extend(self._create_frontend_files(project_name, roadmap))
        files.extend(self._create_infrastructure_files(project_name))
        
        if len(files) > self.MAX_FILES:
            raise ValueError(f"Generated structure exceeds {self.MAX_FILES} files limit")
        
        return RepoStructure(
            root=project_name,
            folders=sorted(folders),
            files=files,
            total_folders=len(folders),
            total_files=len(files),
            architecture=roadmap.architecture_type
        )
    
    def _create_backend_files(self, project_name: str, roadmap: Any) -> List[Dict]:
        files = []
        
        # Core backend files
        files.append({"path": f"{project_name}/backend/requirements.txt", "type": "python", "template": "requirements"})
        files.append({"path": f"{project_name}/backend/main.py", "type": "python", "template": "python_api"})
        files.append({"path": f"{project_name}/backend/config.py", "type": "python", "template": "python_init"})
        files.append({"path": f"{project_name}/backend/auth/__init__.py", "type": "python", "template": "python_init"})
        files.append({"path": f"{project_name}/backend/api/__init__.py", "type": "python", "template": "python_init"})
        files.append({"path": f"{project_name}/backend/models/__init__.py", "type": "python", "template": "python_init"})
        files.append({"path": f"{project_name}/backend/services/__init__.py", "type": "python", "template": "python_init"})
        
        for comp in roadmap.system_components:
            if comp.type == "service":
                comp_id = comp.id
                files.append({"path": f"{project_name}/backend/{comp_id}/__init__.py", "type": "python", "template": "python_init"})
                files.append({"path": f"{project_name}/backend/{comp_id}/api.py", "type": "python", "template": "python_api"})
                files.append({"path": f"{project_name}/backend/{comp_id}/models.py", "type": "python", "template": "python_model"})
                files.append({"path": f"{project_name}/backend/{comp_id}/service.py", "type": "python", "template": "python_service"})
        
        return files
    
    def _create_frontend_files(self, project_name: str, roadmap: Any) -> List[Dict]:
        files = []
        
        files.append({"path": f"{project_name}/frontend/package.json", "type": "typescript", "template": "package_json"})
        files.append({"path": f"{project_name}/frontend/src/App.tsx", "type": "typescript", "template": "typescript_component"})
        files.append({"path": f"{project_name}/frontend/src/main.tsx", "type": "typescript", "template": "typescript_init"})
        files.append({"path": f"{project_name}/frontend/src/index.css", "type": "css", "template": "typescript_init"})
        
        for comp in roadmap.system_components:
            if comp.type == "frontend":
                comp_id = comp.id.replace("_app", "")
                files.append({"path": f"{project_name}/frontend/src/{comp_id}/__init__.ts", "type": "typescript", "template": "typescript_init"})
        
        return files
    
    def _create_infrastructure_files(self, project_name: str) -> List[Dict]:
        return [
            {"path": f"{project_name}/Dockerfile", "type": "docker", "template": "dockerfile"},
            {"path": f"{project_name}/docker-compose.yml", "type": "docker", "template": "docker_compose"},
            {"path": f"{project_name}/README.md", "type": "markdown", "template": "readme"},
            {"path": f"{project_name}/.gitignore", "type": "text", "template": "gitignore"},
            {"path": f"{project_name}/backend/.env.example", "type": "text", "template": "typescript_init"},
        ]
    
    def check_conflicts(self, project_name: str) -> Dict[str, List[str]]:
        project_path = self.workspace_path / project_name
        conflicts = {"folders": [], "files": []}
        
        if not project_path.exists():
            return conflicts
        
        for item in project_path.rglob("*"):
            rel_path = item.relative_to(project_path)
            if item.is_dir():
                conflicts["folders"].append(str(rel_path))
            else:
                conflicts["files"].append(str(rel_path))
        
        return conflicts
    
    def write_structure(self, repo_structure: RepoStructure, dry_run: bool = True, overwrite: bool = False) -> Dict[str, Any]:
        result = {"dry_run": dry_run, "written": [], "skipped": []}
        
        if dry_run:
            result["preview"] = repo_structure.to_dict()
            return result
        
        project_path = self.workspace_path / repo_structure.root
        
        if project_path.exists() and not overwrite:
            conflicts = self.check_conflicts(repo_structure.root)
            result["error"] = "Project already exists. Set overwrite=true to replace."
            result["conflicts"] = conflicts
            return result
        
        # Create folders
        for folder in repo_structure.folders:
            folder_path = project_path / folder
            folder_path.mkdir(parents=True, exist_ok=True)
            result["written"].append(f"{folder}/")
        
        # Create files
        for file_info in repo_structure.files:
            file_path = project_path / file_info["path"]
            template_key = file_info.get("template", "python_init")
            content = self._file_templates.get(template_key, "").format(
                name=file_info["path"].split("/")[-1].split(".")[0],
                class_name=file_info["path"].split("/")[-1].split(".")[0].title(),
                table_name=file_info["path"].split("/")[-1].replace(".py", "s"),
                project_name=repo_structure.root,
                description=f"Generated from roadmap"
            )
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content)
            result["written"].append(file_info["path"])
        
        return result


repo_designer = RepoDesigner()

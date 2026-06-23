"""
Rollback Manager - Snapshots and rollback for workflows
"""
import os
import shutil
import json
import time
from typing import Dict, List, Optional, Any
from pathlib import Path
from dataclasses import dataclass, field


@dataclass
class Snapshot:
    id: str
    workflow_id: str
    timestamp: float
    description: str
    file_count: int
    size_bytes: int
    path: str
    is_first: bool = False
    is_last: bool = False


class RollbackManager:
    MAX_SNAPSHOTS = 20
    
    def __init__(self, storage_path: str = "state/snapshots"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self._snapshots: Dict[str, List[Snapshot]] = {}
        self._load_snapshots()
    
    def _load_snapshots(self):
        for workflow_dir in self.storage_path.iterdir():
            if not workflow_dir.is_dir():
                continue
            workflow_id = workflow_dir.name
            self._snapshots[workflow_id] = []
            for snap_file in workflow_dir.glob("*.json"):
                try:
                    data = json.loads(snap_file.read_text())
                    snapshot = Snapshot(**data)
                    self._snapshots[workflow_id].append(snapshot)
                except Exception:
                    pass
            self._snapshots[workflow_id].sort(key=lambda s: s.timestamp)
    
    def create_snapshot(self, workflow_id: str, workspace_path: str, description: str = "") -> Snapshot:
        snapshot_id = f"{workflow_id}_{int(time.time())}"
        snapshot_path = self.storage_path / workflow_id / snapshot_id
        
        # Create snapshot directory
        snapshot_path.mkdir(parents=True, exist_ok=True)
        
        # Count files and calculate size
        file_count = 0
        size_bytes = 0
        
        if os.path.exists(workspace_path):
            for root, dirs, files in os.walk(workspace_path):
                for file in files:
                    file_count += 1
                    file_path = os.path.join(root, file)
                    try:
                        size_bytes += os.path.getsize(file_path)
                    except Exception:
                        pass
        
        # Copy workspace files into snapshot directory
        if os.path.exists(workspace_path):
            for root, dirs, files in os.walk(workspace_path):
                # Skip hidden directories and __pycache__
                dirs[:] = [d for d in dirs if not d.startswith('.') and d != '__pycache__']
                for file in files:
                    src_file = os.path.join(root, file)
                    rel_path = os.path.relpath(src_file, workspace_path)
                    dst_file = os.path.join(snapshot_path, rel_path)
                    try:
                        os.makedirs(os.path.dirname(dst_file), exist_ok=True)
                        shutil.copy2(src_file, dst_file)
                    except (OSError, IOError):
                        pass

        # Create snapshot metadata
        is_first = len(self._snapshots.get(workflow_id, [])) == 0
        snapshot = Snapshot(
            id=snapshot_id,
            workflow_id=workflow_id,
            timestamp=time.time(),
            description=description,
            file_count=file_count,
            size_bytes=size_bytes,
            path=str(snapshot_path),
            is_first=is_first
        )
        
        # Save snapshot metadata
        (snapshot_path / "snapshot.json").write_text(json.dumps({
            "id": snapshot.id,
            "workflow_id": snapshot.workflow_id,
            "timestamp": snapshot.timestamp,
            "description": snapshot.description,
            "file_count": snapshot.file_count,
            "size_bytes": snapshot.size_bytes,
            "path": snapshot.path,
            "is_first": snapshot.is_first
        }, indent=2))
        
        # Track snapshots
        if workflow_id not in self._snapshots:
            self._snapshots[workflow_id] = []
        
        # Update is_last flags
        for s in self._snapshots[workflow_id]:
            s.is_last = False
        
        snapshot.is_last = True
        self._snapshots[workflow_id].append(snapshot)
        
        # Prune old snapshots
        self._prune_snapshots(workflow_id)
        
        return snapshot
    
    def _prune_snapshots(self, workflow_id: str):
        snapshots = self._snapshots.get(workflow_id, [])
        if len(snapshots) <= self.MAX_SNAPSHOTS:
            return
        
        # Sort by timestamp, keeping first and last
        to_remove = []
        sorted_snaps = sorted(snapshots, key=lambda s: s.timestamp)
        
        for i, snap in enumerate(sorted_snaps):
            if snap.is_first or snap.is_last:
                continue
            to_remove.append(snap)
            if len(snapshots) - len(to_remove) <= self.MAX_SNAPSHOTS - 2:
                break
        
        for snap in to_remove:
            try:
                shutil.rmtree(Path(snap.path))
                snapshots.remove(snap)
            except Exception:
                pass
    
    def rollback_to_snapshot(self, workflow_id: str, snapshot_id: str, target_path: str) -> bool:
        snapshot = self.get_snapshot(workflow_id, snapshot_id)
        if not snapshot:
            return False
        
        snapshot_content = Path(snapshot.path)
        if not snapshot_content.exists():
            return False
        
        try:
            # Clear target path
            if os.path.exists(target_path):
                shutil.rmtree(target_path)
            
            # Copy snapshot to target
            shutil.copytree(snapshot_content, target_path)
            return True
        except Exception:
            return False
    
    def get_snapshot(self, workflow_id: str, snapshot_id: str) -> Optional[Snapshot]:
        for snapshot in self._snapshots.get(workflow_id, []):
            if snapshot.id == snapshot_id:
                return snapshot
        return None
    
    def list_snapshots(self, workflow_id: str) -> List[Dict]:
        snapshots = self._snapshots.get(workflow_id, [])
        return [
            {
                "id": s.id,
                "timestamp": s.timestamp,
                "description": s.description,
                "file_count": s.file_count,
                "size_bytes": s.size_bytes,
                "is_first": s.is_first,
                "is_last": s.is_last
            }
            for s in sorted(snapshots, key=lambda x: x.timestamp, reverse=True)
        ]
    
    def delete_snapshot(self, workflow_id: str, snapshot_id: str) -> bool:
        snapshot = self.get_snapshot(workflow_id, snapshot_id)
        if not snapshot:
            return False
        
        try:
            shutil.rmtree(Path(snapshot.path))
            self._snapshots[workflow_id].remove(snapshot)
            return True
        except Exception:
            return False


rollback_manager = RollbackManager()

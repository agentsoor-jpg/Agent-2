"""
AI Engineering OS — Orchestrator API v3.0
FastAPI server. All endpoints are async. Never blocks.
Port is set by ORCHESTRATOR_PORT env var (default 8000).

v3.0 additions:
  - SSE streaming: GET /stream/workflows/{id}
  - 5-phase execution protocol (context→plan→execute→verify→learn)
  - Permanent memory: GET/POST /memory/projects
  - Pre-planning: POST /plan/generate
  - Verification results: GET /verify/{workflow_id}
"""

import asyncio
import json
import os
import sys
import time
import uuid
from pathlib import Path
from typing import AsyncGenerator, Dict, List, Optional

# Allow running as `python orchestrator/main.py` (adds workspace root to path)
_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

# Load .env file if present (no-op in production if file is absent)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from pydantic import BaseModel

# ── API keys (read from env; None-safe — never crash on missing keys) ─────────
OPENAI_API_KEY     = os.getenv("OPENAI_API_KEY")
ANTHROPIC_API_KEY  = os.getenv("ANTHROPIC_API_KEY")
GOOGLE_API_KEY     = os.getenv("GOOGLE_API_KEY")
DEEPSEEK_API_KEY   = os.getenv("DEEPSEEK_API_KEY")
GROQ_API_KEY       = os.getenv("GROQ_API_KEY")

# ── Runtime config ─────────────────────────────────────────────────────────────
REDIS_URL    = os.getenv("REDIS_URL",    "redis://localhost:6379")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///aios.db")
APP_ENV      = os.getenv("APP_ENV",      "development")
LOG_LEVEL    = os.getenv("LOG_LEVEL",    "INFO")

from orchestrator.dispatcher import Dispatcher
from orchestrator import sse_bus

# New v3 modules
from memory.vector_store import (
    store_project, search_similar, get_project_context,
    update_project, list_all_projects, load_context_for_workflow,
    update_user_preferences,
)
from memory.project_context import create_context, drop_context, get_context
from planning.plan_generator import generate_plan
from planning.dependency_resolver import resolve_order
from verification.build_verifier import verify_build
from verification.completeness_checker import check_completeness
from evaluation.validator import validate_agent_output, validate_file_content
from evaluation.consistency_checker import check_consistency

# ── App ───────────────────────────────────────────────────────

app = FastAPI(
    title="AI Engineering OS",
    description="Hybrid AI Engineering Operating System — v3.0 with permanent memory, SSE streaming, and 5-phase protocol",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

dispatcher = Dispatcher()

WORKSPACE_DIR = Path("workspaces")
WORKSPACE_DIR.mkdir(exist_ok=True)
STATIC_DIR = Path("static")
POLICIES_DIR = Path("policies")
ENV_FILE = Path(".env")

# In-memory verification results store
_verification_results: Dict[str, dict] = {}


# ── Request models ────────────────────────────────────────────

class WorkflowRequest(BaseModel):
    requirements: str
    stack: Optional[str] = None
    features: Optional[List[str]] = None


class TaskRequest(BaseModel):
    type: str
    payload: dict
    requirements: Optional[str] = ""


class EnvUpdate(BaseModel):
    variables: Dict[str, str]


class PolicyUpdate(BaseModel):
    name: str
    content: dict


class CommandRequest(BaseModel):
    command: str
    cwd: Optional[str] = None


class PlanRequest(BaseModel):
    requirements: str
    stack: Optional[str] = None
    features: Optional[List[str]] = None


class MemoryProjectRequest(BaseModel):
    name: str
    description: str
    architecture: Optional[str] = ""
    decisions: Optional[List[str]] = []
    patterns: Optional[List[str]] = []
    stack: Optional[List[str]] = []
    files: Optional[dict] = {}


class PreferencesRequest(BaseModel):
    preferences: dict


# ── Dashboard ─────────────────────────────────────────────────

@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
async def dashboard():
    html_file = STATIC_DIR / "index.html"
    if html_file.exists():
        return FileResponse(str(html_file))
    return HTMLResponse("<h1>Dashboard not found — place index.html in static/</h1>", status_code=404)


@app.get("/", include_in_schema=False)
async def root():
    return {
        "name": "AI Engineering OS",
        "version": "3.0.0",
        "dashboard": "/dashboard",
        "docs": "/docs",
        "agents": list(dispatcher.agents.keys()),
        "workflows": list(dispatcher.workflow_policy.get("workflows", {}).keys()),
        "endpoints": [
            "GET  /dashboard", "GET  /health", "GET  /agents/status",
            "POST /workflows/{type}", "GET  /workflows", "GET  /workflows/{id}/status",
            "GET  /stream/workflows/{id}",
            "POST /tasks/route",
            "GET  /env", "POST /env",
            "GET  /policies", "POST /policies",
            "GET  /files", "POST /files/upload",
            "POST /terminal", "GET  /locks",
            "GET  /memory/projects", "POST /memory/projects",
            "GET  /memory/projects/{id}", "POST /memory/search",
            "POST /plan/generate",
            "GET  /verify/{workflow_id}",
        ],
    }


# ── Health ────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "orchestrator",
        "version": "3.0.0",
        "timestamp": time.time(),
        "active_workflows": len(dispatcher.active_workflows),
        "queue_size": dispatcher.get_queue_size(),
        "file_locks": len(dispatcher.get_file_locks()),
        "memory_projects": len(list_all_projects()),
    }


# ── Agents ────────────────────────────────────────────────────

@app.get("/agents/status")
async def agents_status():
    statuses = await dispatcher.get_all_agent_status()
    return {
        "agents": statuses,
        "online_count": sum(1 for s in statuses.values() if s.get("healthy")),
        "total": len(statuses),
        "checked_at": time.time(),
    }


# ── SSE Streaming ─────────────────────────────────────────────

@app.get("/stream/workflows/{workflow_id}", include_in_schema=False)
async def stream_workflow(workflow_id: str):
    """
    SSE endpoint — subscribe to real-time events for a workflow.
    Events: workflow_started, agent_started, agent_completed, agent_failed,
            step_progress, workflow_completed, workflow_failed
    """
    queue = sse_bus.subscribe(workflow_id)

    async def event_generator() -> AsyncGenerator[str, None]:
        # Send connection confirmation
        yield sse_bus.format_sse({"event": "connected", "workflow_id": workflow_id, "timestamp": time.time(), "data": {}})
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=25.0)
                    if event is None:
                        yield sse_bus.format_sse({"event": "stream_closed", "workflow_id": workflow_id, "timestamp": time.time(), "data": {}})
                        break
                    yield sse_bus.format_sse(event)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            sse_bus.unsubscribe(workflow_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ── Workflows — 5-phase protocol ──────────────────────────────

@app.post("/workflows/{workflow_type}")
async def execute_workflow(workflow_type: str, request: WorkflowRequest, background_tasks: BackgroundTasks):
    """
    Execute a workflow using the 5-phase protocol:
      Phase 0 — CONTEXT: Load past projects from memory, find similar patterns
      Phase 1 — PLAN: Generate architecture plan, resolve dependencies
      Phase 2 — EXECUTE: Run agents step by step with SSE streaming
      Phase 3 — VERIFY: Validate outputs, run build checks
      Phase 4 — LEARN: Store everything in permanent memory
    """
    valid = dispatcher.workflow_policy.get("workflows", {})
    if workflow_type not in valid:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown workflow '{workflow_type}'. Available: {list(valid.keys())}",
        )

    payload = request.model_dump()
    requirements = request.requirements

    # ── Phase 0: CONTEXT ─────────────────────────────────────
    memory_context = load_context_for_workflow(requirements)
    payload["_memory_context"] = memory_context

    # Create project context tracker
    workflow_id_placeholder = str(uuid.uuid4())
    proj_ctx = create_context(workflow_id_placeholder, requirements)

    # ── Phase 1: PLAN ─────────────────────────────────────────
    plan = generate_plan(requirements, stack=request.stack, features=request.features)
    resolved = resolve_order(plan["phases"])
    plan["resolved_order"] = resolved
    payload["_plan"] = plan

    # ── Phase 2: EXECUTE ──────────────────────────────────────
    result = await dispatcher.dispatch_workflow(workflow_type, payload, plan=plan)
    workflow_id = result["workflow_id"]

    # Update context tracker with actual workflow_id
    drop_context(workflow_id_placeholder)

    # ── Phase 3: VERIFY ───────────────────────────────────────
    build_result = await verify_build("workspaces")
    completeness = check_completeness(requirements, workspace_path="workspaces")

    # Validate each agent output
    validation_results = []
    for step_result in result.get("results", []):
        vr = validate_agent_output(step_result, step_result.get("action", "unknown"))
        validation_results.append({
            "step": step_result.get("action"),
            "agent": step_result.get("agent_id"),
            "valid": vr["valid"],
            "errors": vr["errors"],
            "warnings": vr["warnings"],
        })

    verification = {
        "workflow_id": workflow_id,
        "build": build_result,
        "completeness": completeness,
        "validation": validation_results,
        "overall_passed": build_result["passed"] and completeness["percentage"] >= 50,
        "verified_at": time.time(),
    }
    _verification_results[workflow_id] = verification
    dispatcher.update_workflow_field(workflow_id, "verification", verification)

    # ── Phase 4: LEARN ────────────────────────────────────────
    project_id = store_project({
        "name": f"Workflow: {workflow_type}",
        "description": requirements,
        "architecture": json.dumps(plan.get("component_tree", {})),
        "decisions": [s.get("summary", "") for s in result.get("results", []) if s.get("summary")],
        "patterns": plan.get("detected_stack", []) + plan.get("detected_features", []),
        "stack": plan.get("detected_stack", []),
        "workflow_id": workflow_id,
        "complexity": plan.get("complexity", "medium"),
    })
    dispatcher.update_workflow_field(workflow_id, "memory_stored", True)
    dispatcher.update_workflow_field(workflow_id, "project_id", project_id)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "Workflow failed"))

    return {
        **result,
        "plan": plan,
        "verification": verification,
        "project_id": project_id,
        "phases_completed": ["context", "plan", "execute", "verify", "learn"],
    }


@app.get("/workflows/{workflow_id}/status")
async def get_workflow_status(workflow_id: str):
    status = await dispatcher.get_workflow_status(workflow_id)
    if not status:
        raise HTTPException(status_code=404, detail=f"Workflow '{workflow_id}' not found")
    return status


@app.get("/workflows")
async def list_workflows():
    workflows = dispatcher.get_all_workflows()
    return {
        "active_workflows": workflows,
        "total": len(workflows),
        "by_status": {
            "running": sum(1 for w in workflows if w.get("status") == "running"),
            "completed": sum(1 for w in workflows if w.get("status") == "completed"),
            "failed": sum(1 for w in workflows if w.get("status") == "failed"),
            "interrupted": sum(1 for w in workflows if w.get("status") == "interrupted"),
        },
    }


# ── Task routing ──────────────────────────────────────────────

@app.post("/tasks/route")
async def route_task(request: TaskRequest):
    agent = await dispatcher.route_task(request.type, request.requirements or "")
    if not agent:
        raise HTTPException(status_code=404, detail=f"No agent for task type: {request.type}")
    return {
        "task_type": request.type,
        "assigned_agent": agent,
        "fallback": await dispatcher.get_fallback(agent),
        "complexity": dispatcher._estimate_complexity(request.requirements or ""),
    }


# ── Pre-execution planning ────────────────────────────────────

@app.post("/plan/generate")
async def generate_plan_endpoint(request: PlanRequest):
    """Generate a detailed architecture plan without executing."""
    plan = generate_plan(request.requirements, stack=request.stack, features=request.features)
    resolved = resolve_order(plan["phases"])
    return {
        "plan": plan,
        "resolved_order": resolved,
        "summary": {
            "complexity": plan["complexity"],
            "phases": plan["total_phases"],
            "agents": plan["agents_involved"],
            "stack": plan["detected_stack"],
            "features": plan["detected_features"],
            "estimated_files": f"{plan['estimates']['files_min']}–{plan['estimates']['files_max']}",
            "estimated_hours": plan["estimates"]["estimated_hours"],
        },
    }


# ── Verification ──────────────────────────────────────────────

@app.get("/verify/{workflow_id}")
async def get_verification(workflow_id: str):
    """Get verification results for a completed workflow."""
    result = _verification_results.get(workflow_id)
    if not result:
        # Run live verification
        build = await verify_build("workspaces")
        wf = dispatcher.active_workflows.get(workflow_id, {})
        completeness = check_completeness(
            wf.get("payload", {}).get("requirements", ""),
            workspace_path="workspaces",
        )
        result = {
            "workflow_id": workflow_id,
            "build": build,
            "completeness": completeness,
            "validation": [],
            "overall_passed": build["passed"],
            "verified_at": time.time(),
        }
    return result


# ── Memory ────────────────────────────────────────────────────

@app.get("/memory/projects")
async def list_memory_projects():
    """List all projects stored in permanent memory."""
    projects = list_all_projects()
    return {
        "projects": projects,
        "total": len(projects),
    }


@app.post("/memory/projects")
async def save_memory_project(request: MemoryProjectRequest):
    """Manually save a project to permanent memory."""
    project_id = store_project(request.model_dump())
    return {"success": True, "project_id": project_id}


@app.get("/memory/projects/{project_id}")
async def get_memory_project(project_id: str):
    """Get full details of a stored project."""
    project = get_project_context(project_id)
    if not project:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found in memory")
    return project


@app.post("/memory/search")
async def search_memory(request: PlanRequest):
    """Search past projects by similarity to requirements."""
    results = search_similar(request.requirements, top_k=5)
    return {"results": results, "query": request.requirements, "total": len(results)}


@app.post("/memory/preferences")
async def set_preferences(request: PreferencesRequest):
    updated = update_user_preferences(request.preferences)
    return {"success": True, "preferences": updated}


# ── Environment variables ─────────────────────────────────────

@app.get("/env")
async def read_env():
    result: Dict[str, str] = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                result[key.strip()] = val.strip()
    return {"variables": result, "file": str(ENV_FILE)}


@app.post("/env")
async def write_env(update: EnvUpdate):
    existing: Dict[str, str] = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                existing[key.strip()] = val.strip()
    existing.update(update.variables)
    content = "\n".join(f"{k}={v}" for k, v in existing.items()) + "\n"
    ENV_FILE.write_text(content)
    return {"success": True, "variables_set": list(update.variables.keys()), "total": len(existing)}


# ── Policies ──────────────────────────────────────────────────

@app.get("/policies")
async def read_policies():
    results = {}
    if POLICIES_DIR.exists():
        for f in POLICIES_DIR.glob("*.json"):
            try:
                results[f.stem] = json.loads(f.read_text())
            except Exception:
                results[f.stem] = {"error": "invalid JSON"}
    return {"policies": results, "count": len(results)}


@app.post("/policies")
async def write_policy(update: PolicyUpdate):
    POLICIES_DIR.mkdir(exist_ok=True)
    policy_file = POLICIES_DIR / f"{update.name}.json"
    policy_file.write_text(json.dumps(update.content, indent=2))
    if update.name == "workflow-policy":
        dispatcher.workflow_policy = update.content
    return {"success": True, "file": str(policy_file)}


# ── File tree ─────────────────────────────────────────────────

@app.get("/files")
async def list_files(path: str = "workspaces"):
    base = Path(path)
    if not base.exists():
        return {"path": str(base), "entries": [], "error": "Path does not exist"}
    entries = []
    try:
        for item in sorted(base.rglob("*")):
            if item.name.startswith("."):
                continue
            entries.append({
                "path": str(item.relative_to(base)),
                "type": "file" if item.is_file() else "dir",
                "size": item.stat().st_size if item.is_file() else None,
                "modified": item.stat().st_mtime if item.is_file() else None,
            })
    except Exception as e:
        return {"path": str(base), "entries": [], "error": str(e)}
    return {"path": str(base), "entries": entries, "count": len(entries)}


@app.post("/files/upload")
async def upload_file(file: UploadFile = File(...), destination: str = "workspaces"):
    dest = Path(destination)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / file.filename
    content = await file.read()
    target.write_bytes(content)
    return {"success": True, "filename": file.filename, "path": str(target), "size": len(content)}


# ── Terminal ──────────────────────────────────────────────────

@app.post("/terminal")
async def run_command(request: CommandRequest):
    try:
        proc = await asyncio.create_subprocess_shell(
            request.command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=request.cwd or str(Path.cwd()),
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30.0)
        except asyncio.TimeoutError:
            proc.kill()
            return {"success": False, "stdout": "", "stderr": "Timed out after 30s", "exit_code": -1, "command": request.command}
        return {
            "success": proc.returncode == 0,
            "stdout": stdout.decode(errors="replace"),
            "stderr": stderr.decode(errors="replace"),
            "exit_code": proc.returncode,
            "command": request.command,
        }
    except Exception as e:
        return {"success": False, "stdout": "", "stderr": str(e), "exit_code": -1, "command": request.command}


# ── File locks ────────────────────────────────────────────────

@app.get("/locks")
async def get_locks():
    return {"locks": dispatcher.get_file_locks()}


# ── v7.0 API Endpoints ─────────────────────────────────────────

# Import new v7.0 modules (optional - graceful degradation)
try:
    from core.security import (
        SecurityHeaders, RateLimiter, APIKeyManager,
        general_rate_limiter, api_key_manager, input_sanitizer,
    )
    from core.reliability import (
        health_check_manager, graceful_shutdown, CircuitBreaker,
    )
    from core.monitoring import (
        metrics_collector, prometheus_exporter, health_dashboard,
        alert_manager, performance_monitor, uptime_tracker,
    )
    from integrations.webhook_manager import webhook_manager
    from integrations.api_gateway import APIGateway, api_gateway
    from coordination.task_orchestrator import task_orchestrator
    from coordination.quality_controller import quality_controller
    from coordination.conflict_resolver import conflict_resolver
    from memory.context_window_manager import context_manager
    from memory.forgetting_curve import forgetting_curve
    
    V70_MODULES_LOADED = True
except ImportError as e:
    print(f"v7.0 modules not fully available: {e}")
    V70_MODULES_LOADED = False


# ── v7.0 Endpoints ───────────────────────────────────────────

@app.get("/api/v1/health")
async def api_health():
    """v7 API health check."""
    uptime_data = {}
    if V70_MODULES_LOADED:
        try:
            uptime_data = uptime_tracker.get_uptime_stats()
        except Exception:
            uptime_data = {}
    return {
        "status": "healthy",
        "version": "7.0.0",
        "uptime": uptime_data,
    }


@app.get("/api/v1/metrics")
async def api_metrics():
    """Prometheus metrics endpoint."""
    if not V70_MODULES_LOADED:
        raise HTTPException(status_code=503, detail="Metrics not available")
    return await prometheus_exporter.get_json()


@app.get("/api/v1/dashboard")
async def api_dashboard():
    """Health dashboard endpoint."""
    if not V70_MODULES_LOADED:
        raise HTTPException(status_code=503, detail="Dashboard not available")
    return await health_dashboard.get_dashboard()


@app.get("/api/v1/quality/agents")
async def api_quality_agents():
    """Get agent quality statistics."""
    if not V70_MODULES_LOADED:
        return {"error": "Quality controller not available"}
    
    results = {}
    for agent_id in dispatcher.agents.keys():
        results[agent_id] = await quality_controller.get_agent_performance(agent_id)
    return results


@app.post("/api/v1/quality/evaluate")
async def api_quality_evaluate(request: TaskRequest):
    """Evaluate agent output quality."""
    if not V70_MODULES_LOADED:
        return {"error": "Quality controller not available"}
    
    result = await quality_controller.evaluate(
        agent_id=request.type,
        code=request.payload.get("code", ""),
        requirements=request.payload.get("requirements", ""),
    )
    return result


@app.get("/api/v1/memory/forgetting")
async def api_memory_forgetting():
    """Get forgetting curve statistics."""
    if not V70_MODULES_LOADED:
        return {"error": "Forgetting curve not available"}
    
    return forgetting_curve.get_stats()


@app.post("/api/v1/memory/forgetting/review/{memory_id}")
async def api_memory_review(memory_id: str, quality: int = 3):
    """Review a memory item (spaced repetition)."""
    if not V70_MODULES_LOADED:
        return {"error": "Forgetting curve not available"}
    
    result = forgetting_curve.review_memory(memory_id, quality)
    if result is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return result


@app.get("/api/v1/context/stats")
async def api_context_stats():
    """Get context window statistics."""
    if not V70_MODULES_LOADED:
        return {"error": "Context manager not available"}
    
    return context_manager.get_stats()


@app.post("/api/v1/webhooks")
async def api_create_webhook(name: str, url: str, secret: Optional[str] = None):
    """Create a webhook."""
    if not V70_MODULES_LOADED:
        return {"error": "Webhook manager not available"}
    
    webhook_id = webhook_manager.register_webhook(name, url, secret)
    return {"success": True, "webhook_id": webhook_id}


@app.get("/api/v1/webhooks")
async def api_list_webhooks():
    """List all webhooks."""
    if not V70_MODULES_LOADED:
        return {"error": "Webhook manager not available"}
    
    return {"webhooks": webhook_manager.list_webhooks()}


@app.post("/webhooks/github")
async def webhook_github(request: Request):
    """GitHub webhook endpoint."""
    if not V70_MODULES_LOADED:
        raise HTTPException(status_code=503, detail="Webhook manager not available")
    
    payload = await request.json()
    event = request.headers.get("X-GitHub-Event", "push")
    
    await webhook_manager.handle_event(f"github.{event}", payload)
    return {"success": True}


@app.post("/webhooks/slack")
async def webhook_slack(request: Request):
    """Slack webhook endpoint."""
    if not V70_MODULES_LOADED:
        raise HTTPException(status_code=503, detail="Webhook manager not available")
    
    payload = await request.body()
    await webhook_manager.handle_event("slack.interaction", {"raw": payload.decode()})
    return {"success": True}


@app.post("/api/v1/api-keys")
async def api_create_key(name: str, tier: str = "free"):
    """Create an API key."""
    if not V70_MODULES_LOADED:
        return {"error": "API gateway not available"}
    
    key, metadata = api_gateway.generate_key(name, tier)
    return {"key": key, "metadata": metadata}


@app.get("/api/v1/api-keys")
async def api_list_keys():
    """List API keys."""
    if not V70_MODULES_LOADED:
        return {"error": "API gateway not available"}
    
    return {"keys": api_gateway.list_keys()}


# ── Dependency Tracker Endpoints ────────────────────────────────────────────────

@app.get("/dependencies/{project_id}")
async def api_dependencies(project_id: str):
    """Get dependency graph for a project."""
    try:
        from core.dependency_tracker import dependency_tracker
        result = dependency_tracker.scan_project(f"workspaces/{project_id}")
        return result
    except Exception as e:
        return {"error": str(e)}


@app.get("/dependencies/{project_id}/broken")
async def api_dependencies_broken(project_id: str):
    """Get broken imports in a project."""
    try:
        from core.dependency_tracker import dependency_tracker
        result = dependency_tracker.check_broken_imports(f"workspaces/{project_id}")
        return {"broken_imports": result}
    except Exception as e:
        return {"error": str(e)}


@app.get("/dependencies/{project_id}/impact/{file_path:path}")
async def api_dependencies_impact(project_id: str, file_path: str):
    """Get impact analysis for a file."""
    try:
        from core.dependency_tracker import dependency_tracker
        result = dependency_tracker.impact_analysis(f"workspaces/{project_id}", file_path)
        return result
    except Exception as e:
        return {"error": str(e)}


# ── Smart Rollback Endpoints ──────────────────────────────────────────────────

@app.get("/rollback/history")
async def api_rollback_history():
    """Get checkpoint history."""
    try:
        from core.smart_rollback import smart_rollback
        history = smart_rollback.rollback_history()
        return {"checkpoints": history}
    except Exception as e:
        return {"error": str(e)}


@app.post("/rollback/{checkpoint_id}")
async def api_rollback_to_checkpoint(checkpoint_id: str, project_id: str, agent_id: str, task_id: str, workspace_path: str = "workspaces"):
    """Rollback to a checkpoint."""
    try:
        from core.smart_rollback import smart_rollback
        result = await smart_rollback.rollback_agent_only(project_id, agent_id, task_id, f"{workspace_path}/{project_id}")
        return result
    except Exception as e:
        return {"error": str(e)}


@app.get("/rollback/diff/{checkpoint_id}")
async def api_rollback_diff(checkpoint_id: str):
    """Get diff for a checkpoint."""
    try:
        from core.smart_rollback import smart_rollback
        result = smart_rollback.get_checkpoint_diff(checkpoint_id)
        return result
    except Exception as e:
        return {"error": str(e)}


# ── Cost Estimator Endpoints ─────────────────────────────────────────────────

@app.post("/cost/estimate")
async def api_cost_estimate(request: Request):
    """Estimate cost for a task."""
    try:
        from core.cost_estimator import cost_estimator
        data = await request.json()
        result = cost_estimator.estimate_cost(
            task_description=data.get("requirements", data.get("task", "")),
            agent_type=data.get("agent_type", "openhands"),
            model=data.get("model", "gpt-3.5-turbo")
        )
        return result
    except Exception as e:
        return {"error": str(e)}


@app.get("/cost/project/{project_id}")
async def api_cost_project(project_id: str):
    """Get project cost breakdown."""
    try:
        from core.cost_estimator import cost_estimator
        result = cost_estimator.get_project_cost(project_id)
        return result
    except Exception as e:
        return {"error": str(e)}


@app.get("/cost/daily")
async def api_cost_daily(days: int = 7):
    """Get daily costs."""
    try:
        from core.cost_estimator import cost_estimator
        result = cost_estimator.get_daily_costs(days)
        return {"daily": result}
    except Exception as e:
        return {"error": str(e)}


@app.put("/cost/budget")
async def api_cost_budget(request: Request):
    """Set budget limit."""
    try:
        from core.cost_estimator import cost_estimator
        data = await request.json()
        cost_estimator.set_budget(data["project_id"], data["max_budget"])
        return {"success": True}
    except Exception as e:
        return {"error": str(e)}


# ── Templates Endpoints ────────────────────────────────────────────────────────

@app.get("/templates")
async def api_templates():
    """List all templates."""
    try:
        from templates.manager import template_manager
        templates = template_manager.list_templates()
        return {"templates": templates}
    except Exception as e:
        return {"error": str(e)}


@app.post("/templates/apply")
async def api_templates_apply(request: Request):
    """Apply a template to a new project."""
    try:
        from templates.manager import template_manager
        data = await request.json()
        result = template_manager.apply_template(
            template_name=data["template"],
            project_path=data.get("project_path", f"workspaces/{data['template']}"),
            project_name=data.get("name")
        )
        return result
    except Exception as e:
        return {"error": str(e)}


@app.post("/templates/create")
async def api_templates_create(request: Request):
    """Save a project as a template."""
    try:
        from templates.manager import template_manager
        data = await request.json()
        result = template_manager.create_template_from_project(
            project_path=data["project_path"],
            template_name=data["template_name"],
            description=data.get("description", "")
        )
        return result
    except Exception as e:
        return {"error": str(e)}


# ── Meta-Agent Layer ─────────────────────────────────────────────────────────────

try:
    from core.meta_agent import meta_agent, MetaAgentRequest, ExecutionMode
    from core.goal_decomposer import goal_decomposer
    from core.planning_engine import planning_engine
    from core.learning_engine import learning_engine
    from core.roadmap_generator import roadmap_generator
    from core.repo_designer import repo_designer
    from core.clarification_engine import clarification_engine, ClarificationMode
    from core.assumption_manager import assumption_manager
    from core.scope_resolver import scope_resolver
    from core.explain_engine import explain_engine
    from core.rollback_manager import rollback_manager
    from core.reuse_engine import reuse_engine
    from core.repo_search_engine import repo_search_engine
    from core.repo_evaluator import repo_evaluator
    from core.template_matcher import template_matcher
    from core.import_manager import import_manager
    from core.adaptation_engine import adaptation_engine
    META_AGENT_AVAILABLE = True
except ImportError as e:
    META_AGENT_AVAILABLE = False
    print(f"Warning: Meta-Agent not available: {e}")


class MetaExecuteRequest(BaseModel):
    goal: str
    stack: Optional[str] = None
    constraints: Optional[Dict] = None
    mode: Optional[str] = "safe"
    resume: Optional[bool] = True


@app.post("/meta/plan")
async def meta_plan(request: MetaExecuteRequest):
    """
    Generate a plan for a goal WITHOUT executing it.
    Returns the decomposed structure for visualization.
    """
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        from core.intent_engine import intent_engine
        intent = intent_engine.analyze(request.goal, request.stack)
        goal_size = planning_engine.detect_goal_size(request.goal, intent)
        
        if goal_size.value in ["large", "platform"]:
            decomposed = goal_decomposer.decompose(request.goal, request.stack)
            return {
                "goal": request.goal,
                "goal_size": goal_size.value,
                "is_large_goal": True,
                "components": [
                    {"id": c.id, "name": c.name, "type": c.component_type.value}
                    for c in decomposed.components
                ],
                "phases": [
                    {"id": p.id, "name": p.name, "components": [c.id for c in p.components]}
                    for p in decomposed.phases
                ],
                "total_tasks": decomposed.total_tasks,
                "estimated_duration_minutes": decomposed.estimated_duration_minutes,
                "recommendations": decomposed.recommendations
            }
        else:
            plan = planning_engine.generate_plan(intent, request.goal)
            return {
                "goal": request.goal,
                "goal_size": goal_size.value,
                "is_large_goal": False,
                "phases": [p.to_dict() for p in plan.phases] if hasattr(plan, 'phases') else [],
                "total_tasks": plan.total_tasks if hasattr(plan, 'total_tasks') else 0
            }
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/execute")
async def meta_execute(request: MetaExecuteRequest):
    """
    Execute a goal through the Meta-Agent intelligent control layer.
    
    The Meta-Agent:
    1. Analyzes intent and classifies the task
    2. Generates an execution plan with subtasks
    3. Coordinates agent selection and assignment
    4. Guards against runaway execution
    5. Validates output quality
    6. Stores workflow state in memory
    7. Assembles final unified result
    
    Request Body:
        goal: High-level user goal (required)
        stack: Technology stack hint (optional)
        constraints: Execution constraints (optional)
        mode: Execution mode - safe/fast/strict (optional, default: safe)
    
    Returns:
        Workflow result with intent, plan, subtask results, and quality scores
    """
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available", "detail": "Import failed"}
    
    try:
        # Convert mode string to enum
        mode = ExecutionMode.SAFE
        if request.mode == "fast":
            mode = ExecutionMode.FAST
        elif request.mode == "strict":
            mode = ExecutionMode.STRICT
        
        # Create meta-agent request
        meta_request = MetaAgentRequest(
            goal=request.goal,
            stack=request.stack,
            constraints=request.constraints,
            mode=mode
        )
        
        # Execute through meta-agent
        result = await meta_agent.execute(meta_request)
        
        return {
            "workflow_id": result.workflow_id,
            "success": result.success,
            "goal": result.goal,
            "goal_size": result.goal_size,
            "intent": result.intent,
            "plan": result.plan,
            "current_phase": result.current_phase,
            "phases_summary": result.phases_summary,
            "subtask_results": result.subtask_results,
            "agent_assignments": result.agent_assignments,
            "quality_scores": result.quality_scores,
            "execution_summary": result.execution_summary,
            "errors": result.errors,
            "execution_time": result.execution_time,
            "resumed": result.resumed
        }
    except Exception as e:
        return {"error": str(e), "workflow_id": None}


@app.get("/meta/workflow/{workflow_id}")
async def meta_get_workflow(workflow_id: str):
    """Get the state of a meta-agent workflow."""
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        from core.memory_manager import memory_manager
        state = memory_manager.get_workflow_state(workflow_id)
        if state:
            return state.to_dict()
        return {"error": "Workflow not found"}
    except Exception as e:
        return {"error": str(e)}


@app.get("/meta/workflows")
async def meta_list_workflows():
    """List all meta-agent workflows."""
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        from core.memory_manager import memory_manager
        workflows = memory_manager.get_all_workflows()
        return {
            "workflows": [
                {"workflow_id": w.workflow_id, "goal": w.original_goal, 
                 "state": w.completion_state, "created_at": w.created_at}
                for w in workflows
            ]
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/meta/learning")
async def meta_learning():
    """Get learning summary with best strategies and agent rankings."""
    try:
        from core.learning_engine import learning_engine
        return learning_engine.get_learning_summary()
    except Exception as e:
        return {"error": str(e)}


@app.get("/meta/insights")
async def meta_insights():
    """Get learned patterns and optimization opportunities."""
    try:
        from core.learning_engine import learning_engine
        return learning_engine.get_insights()
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/learning/export")
async def meta_learning_export():
    """Export all learning data as JSON."""
    try:
        from core.learning_engine import learning_engine
        return learning_engine.export_learning_data()
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/learning/import")
async def meta_learning_import(Request):
    """Import learning data from JSON."""
    try:
        from core.learning_engine import learning_engine
        data = await Request.json()
        success = learning_engine.import_learning_data(data)
        return {"success": success, "message": "Learning data imported" if success else "Import failed"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/learning/reset")
async def meta_learning_reset():
    """Reset all learning data."""
    try:
        from core.learning_engine import learning_engine
        learning_engine.reset_learning_data()
        return {"success": True, "message": "Learning data reset"}
    except Exception as e:
        return {"error": str(e)}


class RoadmapRequest(BaseModel):
    goal: str
    stack: Optional[List[str]] = None


@app.post("/meta/roadmap")
async def meta_roadmap(request: RoadmapRequest):
    """
    Generate a full project roadmap from a high-level goal.
    Returns product breakdown, system components, architecture, and development phases.
    
    This endpoint does NOT execute - it only generates the blueprint.
    """
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        from core.roadmap_generator import roadmap_generator
        roadmap = roadmap_generator.generate(request.goal, request.stack)
        
        return {
            "goal": roadmap.goal,
            "complexity": roadmap.complexity,
            "architecture_type": roadmap.architecture_type,
            "estimated_months": roadmap.estimated_months,
            "recommended_stack": roadmap.recommended_stack,
            "product_breakdown": [vars(f) if hasattr(f, "__dict__") else f for f in roadmap.product_breakdown],
            "system_components": [vars(c) if hasattr(c, "__dict__") else c for c in roadmap.system_components],
            "development_phases": roadmap.development_phases,
            "milestones": [vars(m) if hasattr(m, "__dict__") else m for m in roadmap.milestones],
            "markdown_summary": roadmap.to_markdown()
        }
    except Exception as e:
        return {"error": str(e)}


class BootstrapRequest(BaseModel):
    goal: str
    project_name: Optional[str] = "project"
    stack: Optional[List[str]] = None
    confirm: bool = False
    overwrite: bool = False
    dry_run: bool = True


class ClarifyRequest(BaseModel):
    goal: str
    mode: Optional[str] = "balanced"


class ResolveRequest(BaseModel):
    goal: str
    answers: Optional[Dict[str, str]] = None
    mode: Optional[str] = "balanced"


@app.post("/meta/clarify")
async def meta_clarify(request: ClarifyRequest):
    """
    Analyze a goal and return clarification questions or assumptions.
    
    Modes:
    - strict: Ask all important questions
    - balanced: Ask only critical blockers (max 3)
    - auto_assume: Proceed with safe defaults, no questions
    - blueprint_only: Return roadmap/blueprint without questions
    """
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        mode = ClarificationMode(request.mode) if request.mode else ClarificationMode.BALANCED
        
        # Analyze ambiguities
        clarification = clarification_engine.analyze(request.goal, mode)
        
        # Get scope resolution
        scope = scope_resolver.resolve(request.goal)
        
        # Generate default assumptions
        assumptions = assumption_manager.generate_defaults(request.goal, clarification.ambiguities)
        
        return {
            "needs_clarification": clarification.needs_clarification,
            "mode": mode.value,
            "scope": scope,
            "ambiguities": [
                {"category": a.category, "severity": a.severity, "description": a.description}
                for a in clarification.ambiguities
            ],
            "questions": clarification.questions,
            "proposed_assumptions": assumption_manager.to_dict_list(assumptions),
            "can_proceed_with_assumptions": mode in [ClarificationMode.AUTO_ASSUME, ClarificationMode.BLUEPRINT_ONLY]
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/resolve")
async def meta_resolve(request: ResolveRequest):
    """
    Resolve ambiguities with user answers or auto-assume.
    Returns resolved intent, scope, and execution plan.
    """
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        mode = request.mode or "balanced"
        answers = request.answers or {}
        
        # Get clarification info
        clarification = clarification_engine.analyze(request.goal, ClarificationMode(mode))
        
        # Generate assumptions
        assumptions = assumption_manager.generate_defaults(request.goal, clarification.ambiguities)
        
        # Apply user answers
        for assumption in assumptions:
            if assumption.key in answers:
                assumption.value = answers[assumption.key]
                assumption.confirmed = True
                assumption.source = "user"
        
        # Get scope
        scope = scope_resolver.resolve(request.goal)
        
        # Determine next step
        next_step = "roadmap_generation"
        if scope["direct_execution_allowed"]:
            next_step = "execution"
        elif mode == "blueprint_only":
            next_step = "roadmap_only"
        
        return {
            "goal": request.goal,
            "resolved_scope": scope,
            "mode": mode,
            "assumptions": assumption_manager.to_dict_list(assumptions),
            "next_step": next_step,
            "can_execute": scope["direct_execution_allowed"] or mode in ["auto_assume", "blueprint_only"]
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/re-clarify")
async def meta_reclarify(workflow_id: str):
    """
    Re-run clarification for an existing workflow.
    Useful if user wants to refine answers.
    """
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        from core.memory_manager import memory_manager
        state = memory_manager.get_workflow_state(workflow_id)
        
        if not state:
            return {"error": "Workflow not found"}
        
        # Re-run clarification on original goal
        clarification = clarification_engine.analyze(state.original_goal, ClarificationMode.BALANCED)
        scope = scope_resolver.resolve(state.original_goal)
        
        return {
            "workflow_id": workflow_id,
            "original_goal": state.original_goal,
            "scope": scope,
            "ambiguities": [
                {"category": a.category, "severity": a.severity}
                for a in clarification.ambiguities
            ],
            "questions": clarification.questions,
            "current_assumptions": state.intent.get("assumptions", [])
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/meta/explain/{workflow_id}")
async def meta_explain(workflow_id: str, detail: str = "summary", format: str = "json"):
    """
    Get a human-readable explanation of workflow execution.
    
    Parameters:
    - detail: "summary" (default) or "full" (complete trace)
    - format: "json" (default) or "markdown" (human-readable report)
    """
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        from core.memory_manager import memory_manager
        
        state = memory_manager.get_workflow_state(workflow_id)
        if not state:
            return {"error": "Workflow not found"}
        
        # Build workflow data from state
        workflow_data = {
            "workflow_id": workflow_id,
            "goal": state.original_goal,
            "intent": state.intent,
            "scope": {"size": state.goal_size},
            "assumptions": state.decisions,
            "decisions": state.decisions,
            "agent_assignments": state.agent_assignments,
            "quality_scores": state.retries,
            "errors": [],
            "phases_summary": state.phase_status,
            "success": state.completion_state == "completed",
            "execution_trace": state.decisions
        }
        
        # Generate explanation
        if format == "markdown":
            return {"markdown": explain_engine.to_markdown(workflow_data, detail)}
        
        return explain_engine.explain_workflow(workflow_data, detail)
    except Exception as e:
        return {"error": str(e)}


@app.get("/meta/snapshots/{workflow_id}")
async def meta_list_snapshots(workflow_id: str):
    """List all snapshots for a workflow."""
    try:
        snapshots = rollback_manager.list_snapshots(workflow_id)
        return {"workflow_id": workflow_id, "snapshots": snapshots}
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/rollback/{workflow_id}/{snapshot_id}")
async def meta_rollback(workflow_id: str, snapshot_id: str, target_path: str = "/workspaces"):
    """Rollback to a specific snapshot."""
    try:
        success = rollback_manager.rollback_to_snapshot(workflow_id, snapshot_id, target_path)
        return {"success": success, "workflow_id": workflow_id, "snapshot_id": snapshot_id}
    except Exception as e:
        return {"error": str(e)}


# ── Reuse Endpoints ────────────────────────────────────────────────────────────────


class ReuseSearchRequest(BaseModel):
    goal: str
    stack: Optional[List[str]] = None
    repo_url: Optional[str] = None
    max_results: Optional[int] = 5


class ReuseEvaluateRequest(BaseModel):
    candidate: Dict
    license: Optional[str] = None


class ReuseImportRequest(BaseModel):
    candidate: Dict
    mode: Optional[str] = "partial"
    workspace: Optional[str] = "project"


@app.post("/meta/reuse/search")
async def meta_reuse_search(request: ReuseSearchRequest):
    """
    Search for candidate repositories/templates.
    Returns max 10 candidates, top 5 by default.
    """
    try:
        results = repo_search_engine.search(
            goal=request.goal,
            stack=request.stack,
            repo_url=request.repo_url,
            max_results=request.max_results
        )
        return results
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/reuse/evaluate")
async def meta_reuse_evaluate(request: ReuseEvaluateRequest):
    """
    Evaluate a candidate repository before import.
    Checks license, size, complexity, and feature overlap.
    """
    try:
        candidate = request.candidate
        if request.license:
            candidate["license"] = request.license
        
        result = repo_evaluator.evaluate(candidate)
        
        return {
            "approved": result.approved,
            "score": round(result.score, 2),
            "strengths": result.strengths,
            "risks": result.risks,
            "license": result.license,
            "license_status": result.license_status.value,
            "recommended_import_mode": result.recommended_import_mode
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/reuse/import")
async def meta_reuse_import(request: ReuseImportRequest):
    """
    Import a repository into workspace.
    Supports: scaffold_only, partial, full modes.
    """
    try:
        result = import_manager.import_repo(
            candidate=request.candidate,
            mode=request.mode,
            workspace=request.workspace
        )
        
        return {
            "success": result.success,
            "imported_files": result.imported_files,
            "skipped_files": result.skipped_files,
            "detected_services": result.detected_services,
            "conflict_report": result.conflict_report,
            "error": result.error
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/reuse/adapt")
async def meta_reuse_adapt(request: ReuseSearchRequest):
    """
    Create adaptation plan for imported repository.
    Determines what to reuse, generate, or modify.
    """
    try:
        # First search for candidates
        search_results = repo_search_engine.search(
            goal=request.goal,
            stack=request.stack,
            repo_url=request.repo_url,
            max_results=1
        )
        
        if not search_results.get("candidates"):
            return {"error": "No candidates found"}
        
        best_candidate = search_results["candidates"][0]
        
        plan = adaptation_engine.create_plan(
            imported_repo=best_candidate,
            user_goal=request.goal,
            stack=request.stack
        )
        
        return {
            "candidate": best_candidate,
            "reused_modules": plan.reused_modules,
            "generated_modules": plan.generated_modules,
            "modified_modules": plan.modified_modules,
            "modules_to_remove": plan.modules_to_remove,
            "adaptation_steps": plan.adaptation_steps
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/reuse/rollback")
async def meta_reuse_rollback(workspace: str = "project"):
    """
    Remove all imported files and restore pre-import state.
    """
    try:
        success = import_manager.rollback_import(workspace)
        return {"success": success, "workspace": workspace}
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/reuse/execute")
async def meta_reuse_execute(request: ReuseSearchRequest):
    """
    Full reuse flow: search, evaluate, import, adapt.
    """
    try:
        # 1. Search
        search_results = repo_search_engine.search(
            goal=request.goal,
            stack=request.stack,
            repo_url=request.repo_url,
            max_results=1
        )
        
        if not search_results.get("candidates"):
            return {"step": "search", "status": "no_candidates", "recommendation": "generate_from_scratch"}
        
        candidate = search_results["candidates"][0]
        
        # 2. Evaluate
        evaluation = repo_evaluator.evaluate(candidate)
        
        if not evaluation.approved:
            return {
                "step": "evaluate",
                "status": "rejected",
                "reason": evaluation.risks,
                "recommendation": "generate_from_scratch"
            }
        
        # 3. Import
        import_result = import_manager.import_repo(candidate, mode=evaluation.recommended_import_mode)
        
        # 4. Adapt
        adaptation_plan = adaptation_engine.create_plan(candidate, request.goal, request.stack)
        
        return {
            "step": "complete",
            "reuse_decision": "import_external_repo",
            "reason": f"Repository matches stack and covers {len(adaptation_plan.reused_modules)} modules",
            "candidate_score": round(evaluation.score, 2),
            "license": evaluation.license,
            "license_status": evaluation.license_status.value,
            "import_mode": evaluation.recommended_import_mode,
            "modules_to_reuse": adaptation_plan.reused_modules,
            "modules_to_generate": adaptation_plan.generated_modules,
            "risks": evaluation.risks,
            "import_result": {
                "imported_files": len(import_result.imported_files),
                "success": import_result.success
            }
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/meta/bootstrap")
async def meta_bootstrap(request: BootstrapRequest):
    """
    Generate roadmap AND create repository structure.
    
    SAFETY GATES:
    - dry_run=True by default (preview only)
    - confirm=True required to actually write files
    - overwrite=True required to replace existing project
    """
    if not META_AGENT_AVAILABLE:
        return {"error": "Meta-Agent not available"}
    
    try:
        from core.roadmap_generator import roadmap_generator
        from core.repo_designer import repo_designer
        
        # Generate roadmap
        roadmap = roadmap_generator.generate(request.goal, request.stack)
        
        # Generate repo structure
        repo_structure = repo_designer.create_structure(roadmap, request.project_name)
        
        # Check for conflicts
        conflicts = repo_designer.check_conflicts(request.project_name)
        
        # If dry_run or not confirmed, return preview only
        if request.dry_run or not request.confirm:
            return {
                "dry_run": True,
                "message": "Preview only. Set confirm=True and dry_run=False to write files.",
                "roadmap": {
                    "goal": roadmap.goal,
                    "complexity": roadmap.complexity,
                    "architecture_type": roadmap.architecture_type,
                    "system_components": [vars(c) if hasattr(c, "__dict__") else c for c in roadmap.system_components],
                    "development_phases": roadmap.development_phases
                },
                "repo_structure": {
                    "total_folders": repo_structure.total_folders,
                    "total_files": repo_structure.total_files,
                    "folders_preview": repo_structure.folders[:20],
                    "files_preview": [f["path"] for f in repo_structure.files[:20]]
                },
                "conflicts": conflicts if conflicts["folders"] else None,
                "safety": {
                    "confirm_required": True,
                    "overwrite_required": bool(conflicts["folders"])
                }
            }
        
        # Actually write the structure
        result = repo_designer.write_structure(
            repo_structure,
            dry_run=False,
            overwrite=request.overwrite
        )
        
        return {
            "success": True,
            "message": "Project scaffold created",
            "roadmap": {
                "goal": roadmap.goal,
                "complexity": roadmap.complexity,
                "system_components": len(roadmap.system_components),
                "development_phases": len(roadmap.development_phases)
            },
            "repo_structure": {
                "total_folders": repo_structure.total_folders,
                "total_files": repo_structure.total_files,
                "root": repo_structure.root
            },
            "written": result.get("written", []),
            "workspace_path": f"/workspaces/{request.project_name}"
        }
    except ValueError as e:
        return {"error": str(e), "limit_exceeded": True}
    except Exception as e:
        return {"error": str(e)}


# ── v7.0 Middleware ──────────────────────────────────────────

@app.middleware("http")
async def v7_security_headers(request, call_next):
    """Add security headers to all responses."""
    response = await call_next(request)
    
    if V70_MODULES_LOADED:
        for key, value in SecurityHeaders.get_headers().items():
            response.headers[key] = value
    
    response.headers["X-AIOS-Version"] = "7.0.0"
    return response


# ── Entry point ───────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    port      = int(os.environ.get("PORT", os.environ.get("ORCHESTRATOR_PORT", 8000)))
    log_level = LOG_LEVEL.lower()

    configured_keys = [k for k, v in {
        "OPENAI": OPENAI_API_KEY, "ANTHROPIC": ANTHROPIC_API_KEY,
        "GOOGLE": GOOGLE_API_KEY, "DEEPSEEK": DEEPSEEK_API_KEY,
        "GROQ": GROQ_API_KEY,
    }.items() if v]

    print(f"""
    ██████╗ AI Engineering OS v7.0
    ├── Version:        7.0.0
    ├── Environment:     {APP_ENV}
    ├── Orchestrator:   FastAPI on 0.0.0.0:{port}
    ├── Dispatcher:     Async with file locking + SSE
    ├── Memory:         Permanent JSON + Vector + Forgetting Curve
    ├── Planning:       Pre-execution plan generator
    ├── Verification:   Post-build checker
    ├── Agents:         OpenHands·Aider·Bolt·Replit
    ├── API keys:       {', '.join(configured_keys) if configured_keys else 'none configured (agents run in offline mode)'}
    ├── Database:       {DATABASE_URL}
    ├── Dashboard:      http://0.0.0.0:{port}/dashboard
    ├── Docs:           http://0.0.0.0:{port}/docs
    ├── Metrics:        http://0.0.0.0:{port}/api/v1/metrics
    └── v7.0 Modules:   {'Loaded' if V70_MODULES_LOADED else 'Partially loaded (graceful degradation)'}
    """)

    # Start v7.0 components - will be started by uvicorn's lifespan
    # asyncio tasks are started when the app begins
    
    uvicorn.run(
        "orchestrator.main:app",
        host="0.0.0.0",
        port=port,
        log_level=log_level,
        reload=(APP_ENV == "development"),
    )

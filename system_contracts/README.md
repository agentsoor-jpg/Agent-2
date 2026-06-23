# System Contracts

This directory contains the **formal contracts** that govern the behavior of every component in the AI Engineering OS. Contracts are the source of truth for interfaces, data formats, and operational policies. When code and contract disagree, the contract wins.

## Contract Index

| File | Scope | Status |
|------|-------|--------|
| [`orchestrator_contract.md`](./orchestrator_contract.md) | Orchestrator service: endpoints, workflow lifecycle, routing, recovery | ✅ Active |
| [`agent_contract.md`](./agent_contract.md) | All agents: input/output interface, capabilities, health, error handling | ✅ Active |
| [`task_schema.md`](./task_schema.md) | Task data format: fields, types, validation rules | ✅ Active |
| [`event_schema.md`](./event_schema.md) | SSE/Pub-Sub event types and payloads | ✅ Active |
| [`knowledge_schema.md`](./knowledge_schema.md) | Canonical knowledge categories stored in memory | ✅ Active |
| [`policy_schema.md`](./policy_schema.md) | Execution and routing policy format | ✅ Active |
| [`resource_schema.md`](./resource_schema.md) | Per-agent resource limits (memory, CPU, concurrency) | ✅ Active |
| [`trace_schema.md`](./trace_schema.md) | Execution trace format for observability | ✅ Active |

## How Contracts Are Enforced

Contracts are enforced at three layers:

### 1. Declarative (Data Shapes)

The dataclass definitions in [`shared/contracts/__init__.py`](../shared/contracts/__init__.py) and the Pydantic models in [`shared/models/__init__.py`](../shared/models/__init__.py) are the executable form of these contracts. They are used at runtime to validate all data entering and leaving the system.

### 2. Behavioral (Abstract Classes)

The `BaseAgent` abstract class in [`agents/base_agent.py`](../agents/base_agent.py) enforces the agent contract at the code level: any agent that does not implement `execute()` and `health_check()` will fail to instantiate.

### 3. Policy (Configuration)

Routing rules, fallback chains, resource limits, and retry policies are defined in JSON files under [`policies/`](../policies/) and loaded at startup by the orchestrator's policy engine. These operational contracts can be changed without code modifications.

## Contract Hierarchy

```
orchestrator_contract.md          ← top-level service contract
    ├── agent_contract.md         ← every agent must satisfy this
    │       └── task_schema.md    ← tasks are the unit of work
    ├── event_schema.md          ← events flow through Redis Pub/Sub
    ├── policy_schema.md         ← policies govern routing & execution
    ├── resource_schema.md       ← resources are bounded per agent
    └── trace_schema.md          ← traces are emitted for observability
```

## Versioning

Contracts are versioned implicitly via the `version` field in the health endpoint response. Breaking changes to any contract require a major version bump. Additive changes (new optional fields, new event types, new agent capabilities) are backward-compatible and do not require a version bump.

## Adding a New Agent

When adding a new agent to the system:

1. Implement `BaseAgent` in `agents/{name}/adapter.py` — satisfies [`agent_contract.md`](./agent_contract.md)
2. Add the agent's capabilities to `AGENT_CAPABILITIES` in [`shared/contracts/__init__.py`](../shared/contracts/__init__.py) — satisfies [`resource_schema.md`](./resource_schema.md)
3. Add routing rules to [`policies/routing-policy.json`](../policies/routing-policy.json) — satisfies [`policy_schema.md`](./policy_schema.md)
4. Add resource limits to [`system_contracts/resource_schema.md`](./resource_schema.md)
5. Add the agent to the Docker Compose configuration
6. Set the `AGENT_{NAME}_URL` environment variable in the orchestrator

## Adding a New Workflow Type

1. Define the workflow in [`policies/workflow-policy.json`](../policies/workflow-policy.json) with phases, steps, and validation rules
2. Add the type to the `WorkflowType` enum in [`shared/contracts/__init__.py`](../shared/contracts/__init__.py)
3. Add the type to the `validate_type` validator in [`shared/models/__init__.py`](../shared/models/__init__.py)
4. Add the type to the `workflow_schema` JSON Schema in [`shared/schemas/__init__.py`](../shared/schemas/__init__.py)
5. Document the workflow in [`docs/architecture.md`](../docs/architecture.md) and [`docs/workflow-examples.md`](../docs/workflow-examples.md)

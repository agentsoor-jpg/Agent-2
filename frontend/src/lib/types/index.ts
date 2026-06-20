export interface Workflow {
  id: string;
  goal: string;
  status: 'idle' | 'running' | 'completed' | 'failed';
  mode: string;
  created_at?: string;
}

export interface ClarificationResult {
  needs_clarification: boolean;
  mode: string;
  scope?: any;
  ambiguities: { category: string; severity: string; description: string }[];
  questions: string[];
  proposed_assumptions: { key: string; value: any; reason: string }[];
}

export interface RoadmapResult {
  goal: string;
  complexity: string;
  architecture_type: string;
  estimated_months: number;
  recommended_stack: string[];
  system_components: { name: string; type: string; agent_owner: string }[];
  development_phases: { Name: string; weeks: number }[];
}

export interface ExplainResult {
  workflow_id: string;
  goal: string;
  intent: { task_type: string; complexity: string };
  assumptions: { key: string; value: any; reason: string }[];
  decisions: { step: string; decision: string; reason: string }[];
  agents_used: { agent: string; tasks_assigned: number; role: string }[];
  quality_checks: { task_id: string; quality_score: number; verdict: string }[];
  final_summary: string;
}

export interface ReuseSearchResult {
  candidates: {
    name: string;
    source_type: string;
    url?: string;
    stack: string[];
    purpose: string;
    score_hint: number;
  }[];
  total_found: number;
}

export interface SystemHealth {
  status: string;
  agents: { id: string; status: string; tasks: number }[];
  memory: { workflows: number; records: number };
}

export interface Toast {
  id: string;
  type: 'success' | 'error' | 'warning' | 'info';
  message: string;
}

const API_BASE = import.meta.env.VITE_API_URL || '';

function getHeaders(): HeadersInit {
  const headers: HeadersInit = { 'Content-Type': 'application/json' };
  const apiKey = localStorage.getItem('api_key');
  if (apiKey) {
    headers['Authorization'] = `Bearer ${apiKey}`;
  }
  return headers;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { ...getHeaders(), ...options?.headers }
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export const api = {
  health: () => request<any>('/health'),
  
  meta: {
    clarify: (goal: string, mode: string = 'balanced') =>
      request<any>('/meta/clarify', { method: 'POST', body: JSON.stringify({ goal, mode }) }),
    
    resolve: (goal: string, answers?: Record<string, string>, mode?: string) =>
      request<any>('/meta/resolve', { method: 'POST', body: JSON.stringify({ goal, answers, mode }) }),
    
    roadmap: (goal: string, stack?: string[]) =>
      request<any>('/meta/roadmap', { method: 'POST', body: JSON.stringify({ goal, stack }) }),
    
    bootstrap: (goal: string, projectName: string, confirm: boolean, dryRun: boolean) =>
      request<any>('/meta/bootstrap', { method: 'POST', body: JSON.stringify({ goal, project_name: projectName, confirm, dry_run: dryRun }) }),
    
    execute: (goal: string, mode?: string) =>
      request<any>('/meta/execute', { method: 'POST', body: JSON.stringify({ goal, mode }) }),
    
    explain: (workflowId: string, detail?: string, format?: string) =>
      request<any>(`/meta/explain/${workflowId}?detail=${detail || 'summary'}&format=${format || 'json'}`),
    
    learning: () => request<any>('/meta/learning'),
    insights: () => request<any>('/meta/insights')
  },

  reuse: {
    search: (goal: string, stack?: string[], repoUrl?: string) =>
      request<any>('/meta/reuse/search', { method: 'POST', body: JSON.stringify({ goal, stack, repo_url: repoUrl }) }),
    
    evaluate: (candidate: any, license?: string) =>
      request<any>('/meta/reuse/evaluate', { method: 'POST', body: JSON.stringify({ candidate, license }) }),
    
    execute: (goal: string, stack?: string[], repoUrl?: string) =>
      request<any>('/meta/reuse/execute', { method: 'POST', body: JSON.stringify({ goal, stack, repo_url: repoUrl }) })
  }
};

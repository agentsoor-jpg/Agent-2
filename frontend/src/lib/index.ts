// API Client for Agent Backend
const API_BASE = '/api';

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

    roadmap: (goal: string) =>
      request<any>('/meta/roadmap', { method: 'POST', body: JSON.stringify({ goal }) }),

    execute: (goal: string, mode?: string) =>
      request<any>('/meta/execute', { method: 'POST', body: JSON.stringify({ goal, mode }) }),

    explain: (workflowId: string) =>
      request<any>(`/meta/explain/${workflowId}`),
  }
};

export type { };

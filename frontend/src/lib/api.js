/**
 * API Configuration for AI Engineering OS
 * Connects to the FastAPI/Flask orchestrator backend.
 */
import { writable } from 'svelte/store';

export const serverStatus = writable(false);
export const messages = writable([]);
export const agentStates = writable({});
export const isSending = writable(false);
export const workflowStatus = writable(null);
export const projectList = writable([]);
export const tokenUsage = writable(0);
export const sseConnected = writable(false);

const getApiBaseUrl = () => {
  if (typeof window !== 'undefined') {
    const port = import.meta.env.VITE_API_PORT || '8000';
    return window.location.protocol + '//' + window.location.hostname + ':' + port;
  }
  return 'http://localhost:8000';
};

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || getApiBaseUrl();

async function apiRequest(url, options = {}) {
  try {
    const response = await fetch(API_BASE_URL + url, {
      headers: { 'Content-Type': 'application/json', ...options.headers },
      ...options
    });
    if (!response.ok) throw new Error('API Error: ' + response.status);
    return response.json();
  } catch (error) {
    console.error('API Error:', error);
    throw error;
  }
}

export async function checkServerStatus() {
  try {
    const resp = await fetch(API_BASE_URL + '/health');
    return resp.ok;
  } catch {
    return false;
  }
}

export async function fetchAgentStatus() {
  try {
    const data = await apiRequest('/agents/status');
    agentStates.set(data.agents || data || {});
    return data;
  } catch {
    return null;
  }
}

export async function dispatchWorkflow(prompt, workflowType = 'software') {
  isSending.set(true);
  try {
    const data = await apiRequest('/workflows/' + workflowType, {
      method: 'POST',
      body: JSON.stringify({ prompt, base_model: 'claude-sonnet-4-20250514' })
    });
    workflowStatus.set({ id: data.id || data.workflow_id, status: 'started' });
    return data;
  } finally {
    isSending.set(false);
  }
}

export async function fetchWorkflowStatus(workflowId) {
  try {
    return await apiRequest('/workflows/' + workflowId + '/status');
  } catch {
    return null;
  }
}

let eventSource = null;

export function connectSSE() {
  if (eventSource) eventSource.close();
  eventSource = new EventSource(API_BASE_URL + '/sse');
  sseConnected.set(true);

  eventSource.addEventListener('workflow:started', (e) => {
    const data = JSON.parse(e.data);
    messages.update(msgs => [...msgs, { type: 'system', text: 'Workflow started: ' + (data.goal || ''), timestamp: Date.now() }]);
  });

  eventSource.addEventListener('task:assigned', (e) => {
    const data = JSON.parse(e.data);
    messages.update(msgs => [...msgs, { type: 'task', text: `Task assigned to ${data.agent_id}: ${data.action}`, agent: data.agent_id, timestamp: Date.now() }]);
  });

  eventSource.addEventListener('task:completed', (e) => {
    const data = JSON.parse(e.data);
    messages.update(msgs => [...msgs, { type: 'success', text: `Task completed by ${data.agent_id}`, agent: data.agent_id, summary: data.summary, timestamp: Date.now() }]);
  });

  eventSource.addEventListener('task:failed', (e) => {
    const data = JSON.parse(e.data);
    messages.update(msgs => [...msgs, { type: 'error', text: `Task failed: ${data.error || 'Unknown error'}`, agent: data.agent_id, timestamp: Date.now() }]);
  });

  eventSource.addEventListener('workflow:completed', (e) => {
    const data = JSON.parse(e.data);
    messages.update(msgs => [...msgs, { type: 'system', text: 'Workflow completed', timestamp: Date.now() }]);
    isSending.set(false);
  });

  eventSource.onerror = () => {
    sseConnected.set(false);
  };
}

export function disconnectSSE() {
  if (eventSource) {
    eventSource.close();
    eventSource = null;
  }
  sseConnected.set(false);
}

export async function fetchInitialData() {
  try {
    const [status, agents] = await Promise.all([
      checkServerStatus(),
      fetchAgentStatus().catch(() => null),
    ]);
    serverStatus.set(status);
    if (status) connectSSE();
    return status;
  } catch {
    serverStatus.set(false);
    return false;
  }
}

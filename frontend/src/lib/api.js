/**
 * API Configuration for AI Engineering OS
 */
import { writable } from 'svelte/store';

export const serverStatus = writable(false);
export const internet = writable(true);
export const messages = writable([]);
export const projectFiles = writable(null);
export const selectedProject = writable('');
export const selectedModel = writable('');
export const agentState = writable(null);
export const isSending = writable(false);
export const projectList = writable([]);
export const modelList = writable({});
export const tokenUsage = writable(0);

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
  try { await fetch(API_BASE_URL + '/health'); return true; } catch { return false; }
}

export async function createProject(projectName) {
  const projectId = 'project-' + Date.now();
  await apiRequest('/memory/projects', {
    method: 'POST',
    body: JSON.stringify({ project_id: projectId, name: projectName })
  });
  projectList.update(list => [...list, { id: projectId, name: projectName }]);
  return projectId;
}

export async function deleteProject(projectName) {
  projectList.update(list => list.filter(p => p.name !== projectName));
}

export async function fetchMessages() {
  try {
    const state = await apiRequest('/agents/status');
    agentState.set(state);
    if (state.messages) messages.set(state.messages);
  } catch (e) { console.log('No messages yet'); }
}

export async function fetchAgentState() {
  try {
    const state = await apiRequest('/agents/status');
    agentState.set(state);
    return state;
  } catch { return null; }
}

export async function executeAgent(prompt, workflowType = 'software') {
  isSending.set(true);
  try {
    await apiRequest('/workflows/' + workflowType, {
      method: 'POST',
      body: JSON.stringify({ prompt: prompt, base_model: 'claude-3-5-sonnet' })
    });
    await fetchAgentState();
  } finally {
    isSending.set(false);
  }
}

export async function fetchProjectFiles() {
  try {
    const files = await apiRequest('/files');
    projectFiles.set(files.files || []);
    return files.files || [];
  } catch { return []; }
}

export async function checkInternetStatus() {
  internet.set(navigator.onLine);
}

export async function fetchSettings() {
  try { return await apiRequest('/env'); } catch { return {}; }
}

export async function updateSettings(settings) {
  await apiRequest('/env', { method: 'POST', body: JSON.stringify(settings) });
}

export async function fetchInitialData() {
  try {
    const [status, projects] = await Promise.all([
      checkServerStatus(),
      apiRequest('/memory/projects')
    ]);
    serverStatus.set(status);
    projectList.set(projects.projects || []);
    modelList.set({ 'claude-3-5-sonnet': 'Claude 3.5 Sonnet', 'gpt-4': 'GPT-4' });
    return status;
  } catch {
    serverStatus.set(false);
    return false;
  }
}

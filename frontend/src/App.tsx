import { useState, useEffect, useCallback } from 'react';
import { api } from './lib/api';
import type { Toast, ClarificationResult, RoadmapResult, ExplainResult } from './lib/types';

function App() {
  const [theme, setTheme] = useState<'dark' | 'light'>(() => localStorage.getItem('theme') as 'dark' | 'light' || 'dark');
  const [apiKey, setApiKey] = useState<string>(() => localStorage.getItem('api_key') || '');
  const [showApiKeyModal, setShowApiKeyModal] = useState(false);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [workflowId, setWorkflowId] = useState<string>('');
  const [goal, setGoal] = useState('');
  const [mode, setMode] = useState('balanced');
  const [isExecuting, setIsExecuting] = useState(false);
  const [health, setHealth] = useState<any>(null);
  const [clarification, setClarification] = useState<ClarificationResult | null>(null);
  const [roadmap, setRoadmap] = useState<RoadmapResult | null>(null);
  const [explain, setExplain] = useState<ExplainResult | null>(null);
  const [activePanel, setActivePanel] = useState('goal');
  const [showShortcuts, setShowShortcuts] = useState(false);
  const [activities, setActivities] = useState<{ time: string; event: string; type: string }[]>([]);

  useEffect(() => {
    document.documentElement.classList.toggle('light', theme === 'light');
    localStorage.setItem('theme', theme);
  }, [theme]);

  const addToast = (type: Toast['type'], message: string) => {
    const id = Date.now().toString();
    setToasts(prev => [...prev, { id, type, message }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 5000);
  };

  const logActivity = (event: string, type: string = 'info') => {
    setActivities(prev => [{ time: new Date().toLocaleTimeString(), event, type }, ...prev.slice(0, 49)]);
  };

  const handleClarify = async () => {
    if (!goal) return;
    try {
      const result = await api.meta.clarify(goal, mode);
      setClarification(result);
      setActivePanel('clarification');
      logActivity(`Clarified: ${result.ambiguities?.length || 0} ambiguities found`, 'info');
      addToast('info', result.needs_clarification ? 'Questions generated' : 'Goal is clear');
    } catch (e: any) {
      addToast('error', e.message);
    }
  };

  const handleRoadmap = async () => {
    if (!goal) return;
    try {
      const result = await api.meta.roadmap(goal);
      setRoadmap(result);
      setActivePanel('roadmap');
      logActivity('Roadmap generated', 'success');
      addToast('success', 'Roadmap ready');
    } catch (e: any) {
      addToast('error', e.message);
    }
  };

  const handleExecute = async () => {
    if (!goal) return;
    setIsExecuting(true);
    logActivity('Execution started', 'info');
    addToast('info', 'Workflow executing...');
    try {
      const result = await api.meta.execute(goal, mode);
      setWorkflowId(result.workflow_id || result.id || 'workflow-' + Date.now());
      logActivity('Execution completed', 'success');
      addToast('success', 'Workflow completed');
    } catch (e: any) {
      addToast('error', e.message);
    } finally {
      setIsExecuting(false);
    }
  };

  const handleExplain = async () => {
    if (!workflowId) {
      addToast('warning', 'No workflow to explain');
      return;
    }
    try {
      const result = await api.meta.explain(workflowId);
      setExplain(result);
      setActivePanel('explain');
      logActivity('Explanation generated', 'info');
      addToast('info', 'Explanation ready');
    } catch (e: any) {
      addToast('error', e.message);
    }
  };

  const handleApiKeySave = () => {
    localStorage.setItem('api_key', apiKey);
    setShowApiKeyModal(false);
    addToast('success', 'API key saved');
  };

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ status: 'error' }));
    const interval = setInterval(() => {
      api.health().then(setHealth).catch(() => {});
    }, 30000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    const isDesktop = window.innerWidth >= 1024;
    if (!isDesktop) return;

    const handleKey = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.key === 'Enter') { e.preventDefault(); handleExecute(); }
      if (e.ctrlKey && e.shiftKey && e.key === 'C') { e.preventDefault(); handleClarify(); }
      if (e.ctrlKey && e.shiftKey && e.key === 'R') { e.preventDefault(); handleRoadmap(); }
      if (e.ctrlKey && e.shiftKey && e.key === 'E') { e.preventDefault(); handleExplain(); }
      if (e.ctrlKey && e.shiftKey && e.key === 'T') { e.preventDefault(); setTheme(t => t === 'dark' ? 'light' : 'dark'); }
      if (e.ctrlKey && e.key === 'k') { e.preventDefault(); setShowShortcuts(true); }
      if (e.key === 'Escape') { setShowShortcuts(false); setShowApiKeyModal(false); }
    };

    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [goal, workflowId, mode]);

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 dark">
      {/* Top Command Bar */}
      <header className="h-14 bg-slate-800 border-b border-slate-700 flex items-center justify-between px-4">
        <div className="flex items-center gap-4">
          <h1 className="text-lg font-bold bg-gradient-to-r from-indigo-400 to-purple-400 bg-clip-text text-transparent">
            AI Engineering OS
          </h1>
          <span className="text-xs px-2 py-0.5 bg-slate-700 rounded">v7.0</span>
          {workflowId && (
            <span className="text-xs px-2 py-0.5 bg-indigo-600 rounded">WF: {workflowId.slice(0, 8)}</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}
            className="p-2 hover:bg-slate-700 rounded" title="Toggle theme">
            {theme === 'dark' ? '☀️' : '🌙'}
          </button>
          <button onClick={() => setShowShortcuts(true)} className="p-2 hover:bg-slate-700 rounded text-sm" title="Shortcuts">
            ⌨️
          </button>
          <button onClick={() => setShowApiKeyModal(true)} className="p-2 hover:bg-slate-700 rounded" title="API Key">
            {apiKey ? '🔓' : '🔒'}
          </button>
        </div>
      </header>

      {/* Main Content */}
      <div className="flex h-[calc(100vh-56px)]">
        {/* Sidebar */}
        <aside className="w-48 bg-slate-800 border-r border-slate-700 p-2 hidden lg:block">
          <nav className="space-y-1">
            {[
              { id: 'goal', label: 'Goal', icon: '🎯' },
              { id: 'workflow', label: 'Workflow', icon: '⚙️' },
              { id: 'roadmap', label: 'Roadmap', icon: '📋' },
              { id: 'clarification', label: 'Clarify', icon: '❓' },
              { id: 'explain', label: 'Explain', icon: '💡' },
              { id: 'health', label: 'Health', icon: '📊' },
              { id: 'reuse', label: 'Reuse', icon: '♻️' },
              { id: 'logs', label: 'Logs', icon: '📝' },
            ].map(item => (
              <button key={item.id} onClick={() => setActivePanel(item.id)}
                className={`w-full flex items-center gap-2 px-3 py-2 rounded text-sm ${activePanel === item.id ? 'bg-indigo-600 text-white' : 'hover:bg-slate-700 text-slate-300'}`}>
                <span>{item.icon}</span>
                {item.label}
              </button>
            ))}
          </nav>
        </aside>

        {/* Content Area */}
        <main className="flex-1 p-4 overflow-auto">
          {/* Goal Panel */}
          {activePanel === 'goal' && (
            <div className="space-y-4">
              <div className="panel">
                <div className="panel-header">Mission Input</div>
                <div className="panel-content space-y-4">
                  <textarea value={goal} onChange={e => setGoal(e.target.value)}
                    placeholder="Enter your goal... (e.g., 'build a social media platform')"
                    className="input min-h-[120px] resize-y" />
                  <div className="flex flex-wrap gap-2">
                    <select value={mode} onChange={e => setMode(e.target.value)} className="input w-auto">
                      <option value="strict">Strict - Ask all questions</option>
                      <option value="balanced">Balanced - Critical only</option>
                      <option value="auto_assume">Auto Assume - Use defaults</option>
                      <option value="blueprint_only">Blueprint Only</option>
                    </select>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button onClick={handleClarify} disabled={!goal} className="btn btn-secondary">
                      Clarify
                    </button>
                    <button onClick={handleRoadmap} disabled={!goal} className="btn btn-secondary">
                      Roadmap
                    </button>
                    <button onClick={handleExecute} disabled={!goal || isExecuting} className="btn btn-primary">
                      {isExecuting ? 'Executing...' : 'Execute'}
                    </button>
                    <button onClick={handleExplain} disabled={!workflowId} className="btn btn-ghost">
                      Explain
                    </button>
                  </div>
                </div>
              </div>

              {/* Results */}
              {clarification && (
                <div className="panel">
                  <div className="panel-header">Clarification</div>
                  <div className="panel-content">
                    {clarification.needs_clarification ? (
                      <div className="space-y-2">
                        {clarification.questions?.map((q, i) => (
                          <div key={i} className="p-2 bg-slate-700 rounded text-sm">❓ {q}</div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-success">Goal is clear, ready to execute</p>
                    )}
                  </div>
                </div>
              )}

              {roadmap && (
                <div className="panel">
                  <div className="panel-header">Roadmap</div>
                  <div className="panel-content">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div>
                        <p className="text-sm text-slate-400">Complexity</p>
                        <p className="font-medium">{roadmap.complexity}</p>
                      </div>
                      <div>
                        <p className="text-sm text-slate-400">Est. Duration</p>
                        <p className="font-medium">{roadmap.estimated_months} months</p>
                      </div>
                    </div>
                    <div className="mt-4">
                      <p className="text-sm text-slate-400 mb-2">Development Phases</p>
                      <div className="space-y-2">
                        {roadmap.development_phases?.map((phase, i) => (
                          <div key={i} className="flex items-center gap-2 text-sm">
                            <span className="w-6 h-6 flex items-center justify-center bg-indigo-600 rounded-full text-xs">{i + 1}</span>
                            <span>{phase.Name} ({phase.weeks}w)</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Workflow Panel */}
          {activePanel === 'workflow' && (
            <div className="space-y-4">
              <div className="panel">
                <div className="panel-header">Workflow Status</div>
                <div className="panel-content">
                  {workflowId ? (
                    <div className="space-y-2">
                      <div className="flex items-center gap-2">
                        <span className={`w-3 h-3 rounded-full ${isExecuting ? 'bg-running animate-pulse' : 'bg-success'}`}></span>
                        <span>{isExecuting ? 'Running' : 'Completed'}</span>
                      </div>
                      <p className="text-sm text-slate-400">ID: {workflowId}</p>
                    </div>
                  ) : (
                    <p className="text-slate-400">No active workflow</p>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Explain Panel */}
          {activePanel === 'explain' && explain && (
            <div className="panel">
              <div className="panel-header">Workflow Explanation</div>
              <div className="panel-content space-y-4">
                <div>
                  <p className="text-sm text-slate-400">Goal</p>
                  <p className="font-medium">{explain.goal}</p>
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-sm text-slate-400">Intent</p>
                    <p>{explain.intent?.task_type}</p>
                  </div>
                  <div>
                    <p className="text-sm text-slate-400">Complexity</p>
                    <p>{explain.intent?.complexity}</p>
                  </div>
                </div>
                {explain.assumptions?.length > 0 && (
                  <div>
                    <p className="text-sm text-slate-400 mb-2">Assumptions</p>
                    <div className="space-y-1">
                      {explain.assumptions.map((a: any, i: number) => (
                        <div key={i} className="text-sm p-2 bg-slate-700 rounded">
                          <span className="font-medium">{a.key}:</span> {String(a.value)}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                {explain.decisions?.length > 0 && (
                  <div>
                    <p className="text-sm text-slate-400 mb-2">Decisions</p>
                    <div className="space-y-1">
                      {explain.decisions.map((d: any, i: number) => (
                        <div key={i} className="text-sm p-2 bg-slate-700 rounded">
                          <span className="text-indigo-400">{d.step}:</span> {d.decision}
                          <p className="text-slate-400 text-xs mt-1">{d.reason}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                <div className="p-4 bg-slate-700 rounded">
                  <p className="text-sm text-slate-400">Summary</p>
                  <p>{explain.final_summary}</p>
                </div>
              </div>
            </div>
          )}

          {/* Health Panel */}
          {activePanel === 'health' && (
            <div className="space-y-4">
              <div className="panel">
                <div className="panel-header">System Health</div>
                <div className="panel-content">
                  <div className="flex items-center gap-2 mb-4">
                    <span className={`w-3 h-3 rounded-full ${health?.status === 'ok' ? 'bg-success' : 'bg-danger'}`}></span>
                    <span>{health?.status === 'ok' ? 'Healthy' : 'Error'}</span>
                  </div>
                  <pre className="text-xs bg-slate-800 p-4 rounded overflow-auto max-h-64">
                    {JSON.stringify(health, null, 2)}
                  </pre>
                </div>
              </div>
            </div>
          )}

          {/* Logs Panel */}
          {activePanel === 'logs' && (
            <div className="panel">
              <div className="panel-header">Activity Log</div>
              <div className="panel-content">
                <div className="space-y-1 font-mono text-xs max-h-96 overflow-auto">
                  {activities.length === 0 ? (
                    <p className="text-slate-400">No activity yet</p>
                  ) : (
                    activities.map((a, i) => (
                      <div key={i} className="flex gap-2 py-1 border-b border-slate-700">
                        <span className="text-slate-500">{a.time}</span>
                        <span className={a.type === 'error' ? 'text-danger' : a.type === 'success' ? 'text-success' : 'text-slate-300'}>{a.event}</span>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}
        </main>
      </div>

      {/* Toast Container */}
      <div className="toast-container">
        {toasts.map(t => (
          <div key={t.id} className={`toast toast-${t.type}`}>{t.message}</div>
        ))}
      </div>

      {/* API Key Modal */}
      {showApiKeyModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-slate-800 p-6 rounded-lg w-96 border border-slate-700">
            <h2 className="text-lg font-bold mb-4">API Key</h2>
            <input type="password" value={apiKey} onChange={e => setApiKey(e.target.value)}
              placeholder="Enter API key" className="input mb-4" />
            <div className="flex gap-2">
              <button onClick={handleApiKeySave} className="btn btn-primary flex-1">Save</button>
              <button onClick={() => { localStorage.removeItem('api_key'); setApiKey(''); setShowApiKeyModal(false); }}
                className="btn btn-ghost">Clear</button>
            </div>
          </div>
        </div>
      )}

      {/* Shortcuts Modal */}
      {showShortcuts && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-slate-800 p-6 rounded-lg w-[480px] border border-slate-700 max-h-[80vh] overflow-auto">
            <h2 className="text-lg font-bold mb-4">Keyboard Shortcuts</h2>
            <div className="space-y-2 text-sm">
              {[
                { keys: ['Ctrl', 'Enter'], action: 'Execute workflow' },
                { keys: ['Ctrl', 'Shift', 'C'], action: 'Clarify goal' },
                { keys: ['Ctrl', 'Shift', 'R'], action: 'Generate roadmap' },
                { keys: ['Ctrl', 'Shift', 'E'], action: 'Explain workflow' },
                { keys: ['Ctrl', 'Shift', 'T'], action: 'Toggle theme' },
                { keys: ['Ctrl', 'K'], action: 'Show shortcuts' },
                { keys: ['Esc'], action: 'Close modal' },
              ].map((s, i) => (
                <div key={i} className="flex justify-between py-2 border-b border-slate-700">
                  <span>{s.action}</span>
                  <span className="flex gap-1">{s.keys.map(k => <kbd key={k}>{k}</kbd>)}</span>
                </div>
              ))}
            </div>
            <button onClick={() => setShowShortcuts(false)} className="btn btn-secondary w-full mt-4">Close</button>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;

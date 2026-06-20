import { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import { api } from './lib/api';
import type { Toast, ClarificationResult, RoadmapResult, ExplainResult, SystemHealth } from './lib/types';

// Types for saved views and notifications
interface SavedView { id: string; name: string; activePanel: string; collapsedPanels: string[]; }
interface Notification { id: string; type: Toast['type']; message: string; time: Date; read: boolean; }

const DEFAULT_VIEWS: SavedView[] = [
  { id: 'default', name: 'Default', activePanel: 'goal', collapsedPanels: [] },
  { id: 'monitor', name: 'Monitor', activePanel: 'workflow', collapsedPanels: [] },
  { id: 'debug', name: 'Debug', activePanel: 'logs', collapsedPanels: [] }
];

function App() {
  // Theme
  const [theme, setTheme] = useState<'dark' | 'light'>(() => localStorage.getItem('theme') as 'dark' | 'light' || 'dark');
  
  // Auth
  const [apiKey, setApiKey] = useState<string>(() => localStorage.getItem('api_key') || '');
  const [showApiKeyModal, setShowApiKeyModal] = useState(false);
  
  // Core state
  const [workflowId, setWorkflowId] = useState<string>('');
  const [goal, setGoal] = useState('');
  const [mode, setMode] = useState('balanced');
  const [isExecuting, setIsExecuting] = useState(false);
  
  // Data
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [clarification, setClarification] = useState<ClarificationResult | null>(null);
  const [roadmap, setRoadmap] = useState<RoadmapResult | null>(null);
  const [explain, setExplain] = useState<ExplainResult | null>(null);
  
  // UI State
  const [activePanel, setActivePanel] = useState('goal');
  const [collapsedPanels, setCollapsedPanels] = useState<Set<string>>(new Set());
  const [showShortcuts, setShowShortcuts] = useState(false);
  
  // Live Update
  const [autoUpdate, setAutoUpdate] = useState(true);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);
  const [isConnected, setIsConnected] = useState(true);
  
  // Notifications
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [showNotifications, setShowNotifications] = useState(false);
  
  // Saved Views
  const [savedViews, setSavedViews] = useState<SavedView[]>(() => {
    const saved = localStorage.getItem('saved_views');
    return saved ? JSON.parse(saved) : DEFAULT_VIEWS;
  });
  
  // Breadcrumb
  const [breadcrumbs, setBreadcrumbs] = useState([{ id: 'home', label: 'Home' }]);
  
  // Undo
  const [lastAction, setLastAction] = useState<{ type: string; data: any } | null>(null);
  
  // Fullscreen
  const [isFullscreen, setIsFullscreen] = useState(false);
  
  // Activities
  const [activities, setActivities] = useState<{ time: string; event: string; type: string }[]>([]);
  
  // Toasts
  const [toasts, setToasts] = useState<Toast[]>([]);
  
  // Refs for scroll preservation
  const logsEndRef = useRef<HTMLDivElement>(null);
  const panelRefs = useRef<{ [key: string]: HTMLDivElement | null }>({});

  // Theme effect
  useEffect(() => {
    document.documentElement.classList.toggle('light', theme === 'light');
    localStorage.setItem('theme', theme);
  }, [theme]);

  // Save views effect
  useEffect(() => {
    localStorage.setItem('saved_views', JSON.stringify(savedViews));
  }, [savedViews]);

  // Toast helper
  const addToast = useCallback((type: Toast['type'], message: string) => {
    const id = Date.now().toString();
    setToasts(prev => [...prev, { id, type, message }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 5000);
    
    // Add to notifications
    setNotifications(prev => [{
      id, type, message, time: new Date(), read: false
    }, ...prev.slice(0, 49)]);
  }, []);

  // Activity log
  const logActivity = useCallback((event: string, type: string = 'info') => {
    setActivities(prev => {
      const newActivities = [{ time: new Date().toLocaleTimeString(), event, type }, ...prev.slice(0, 99)];
      return newActivities;
    });
  }, []);

  // Unread count
  const unreadCount = useMemo(() => notifications.filter(n => !n.read).length, [notifications]);

  // Toggle panel collapse
  const togglePanel = useCallback((panel: string) => {
    setCollapsedPanels(prev => {
      const next = new Set(prev);
      if (next.has(panel)) next.delete(panel);
      else next.add(panel);
      return next;
    });
  }, []);

  // Save current view
  const saveCurrentView = useCallback((name: string) => {
    const newView: SavedView = {
      id: 'view-' + Date.now(),
      name,
      activePanel,
      collapsedPanels: Array.from(collapsedPanels)
    };
    setSavedViews(prev => [...prev, newView]);
    addToast('success', `View "${name}" saved`);
  }, [activePanel, collapsedPanels, addToast]);

  // Load view
  const loadView = useCallback((view: SavedView) => {
    setActivePanel(view.activePanel);
    setCollapsedPanels(new Set(view.collapsedPanels));
    setBreadcrumbs([{ id: 'home', label: 'Home' }, { id: view.id, label: view.name }]);
    addToast('info', `Loaded view: ${view.name}`);
  }, [addToast]);

  // Delete view
  const deleteView = useCallback((viewId: string) => {
    setSavedViews(prev => prev.filter(v => v.id !== viewId));
    addToast('info', 'View deleted');
  }, [addToast]);

  // Actions
  const handleClarify = async () => {
    if (!goal) return;
    try {
      const result = await api.meta.clarify(goal, mode);
      setClarification(result);
      setActivePanel('clarification');
      setLastAction({ type: 'clarify', data: result });
      logActivity(`Clarified: ${result.ambiguities?.length || 0} ambiguities found`, 'info');
      addToast('info', result.needs_clarification ? 'Questions generated' : 'Goal is clear');
    } catch (e: any) { addToast('error', e.message); }
  };

  const handleRoadmap = async () => {
    if (!goal) return;
    try {
      const result = await api.meta.roadmap(goal);
      setRoadmap(result);
      setActivePanel('roadmap');
      setLastAction({ type: 'roadmap', data: result });
      logActivity('Roadmap generated', 'success');
      addToast('success', 'Roadmap ready');
    } catch (e: any) { addToast('error', e.message); }
  };

  const handleExecute = async () => {
    if (!goal) return;
    setIsExecuting(true);
    logActivity('Execution started', 'info');
    addToast('info', 'Workflow executing...');
    try {
      const result = await api.meta.execute(goal, mode);
      const newId = result.workflow_id || result.id || 'workflow-' + Date.now();
      setWorkflowId(newId);
      setLastAction({ type: 'execute', data: { workflowId: newId } });
      logActivity('Execution completed', 'success');
      addToast('success', 'Workflow completed');
    } catch (e: any) { addToast('error', e.message); }
    finally { setIsExecuting(false); }
  };

  const handleExplain = async () => {
    if (!workflowId) { addToast('warning', 'No workflow to explain'); return; }
    try {
      const result = await api.meta.explain(workflowId);
      setExplain(result);
      setActivePanel('explain');
      logActivity('Explanation generated', 'info');
      addToast('info', 'Explanation ready');
    } catch (e: any) { addToast('error', e.message); }
  };

  // Undo
  const handleUndo = useCallback(() => {
    if (!lastAction) { addToast('warning', 'Nothing to undo'); return; }
    const { type } = lastAction;
    if (type === 'clarify') setClarification(null);
    else if (type === 'roadmap') setRoadmap(null);
    else if (type === 'execute') { setWorkflowId(''); setExplain(null); }
    setLastAction(null);
    addToast('info', `Undid: ${type}`);
    logActivity(`Undone: ${type}`, 'warning');
  }, [lastAction, addToast, logActivity]);

  // Export
  const handleExport = useCallback((format: 'json' | 'markdown') => {
    const data = { workflowId, goal, explanation: explain, roadmap };
    if (format === 'json') {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `workflow-${workflowId || 'export'}.json`; a.click();
      URL.revokeObjectURL(url);
    } else if (explain) {
      const md = `# Workflow Report\n\n## Goal\n${explain.goal}\n\n## Summary\n${explain.final_summary}\n\n## Decisions\n${explain.decisions?.map((d: any) => `- **${d.step}**: ${d.decision} (${d.reason})`).join('\n') || 'None'}\n`;
      const blob = new Blob([md], { type: 'text/markdown' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `workflow-${workflowId || 'report'}.md`; a.click();
      URL.revokeObjectURL(url);
    }
    addToast('success', `Exported as ${format}`);
  }, [workflowId, goal, explain, roadmap, addToast]);

  // Fullscreen
  const toggleFullscreen = useCallback(() => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen();
      setIsFullscreen(true);
    } else {
      document.exitFullscreen();
      setIsFullscreen(false);
    }
  }, []);

  // Live Update - Polling
  useEffect(() => {
    if (!autoUpdate) return;
    
    const pollInterval = isExecuting ? 2000 : 5000;
    
    const doPoll = async () => {
      try {
        const healthData = await api.health();
        setHealth(healthData);
        setIsConnected(true);
        setLastUpdate(new Date());
      } catch {
        setIsConnected(false);
      }
    };
    
    doPoll();
    const interval = setInterval(doPoll, pollInterval);
    return () => clearInterval(interval);
  }, [autoUpdate, isExecuting]);

  // Keyboard shortcuts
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
      if (e.ctrlKey && e.key === 'z') { e.preventDefault(); handleUndo(); }
      if (e.key === 'F11') { e.preventDefault(); toggleFullscreen(); }
      if (e.key === 'Escape') { setShowShortcuts(false); setShowApiKeyModal(false); setShowNotifications(false); }
    };

    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [goal, workflowId, mode, handleUndo, toggleFullscreen]);

  const unreadNotifications = notifications.filter(n => !n.read);
  const readAll = () => {
    setNotifications(prev => prev.map(n => ({ ...n, read: true })));
  };

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 dark transition-colors duration-300">
      {/* Top Command Bar */}
      <header className="h-14 bg-slate-800/95 backdrop-blur border-b border-slate-700/50 flex items-center justify-between px-4 sticky top-0 z-50">
        <div className="flex items-center gap-4">
          {/* Breadcrumbs */}
          <nav className="hidden md:flex items-center text-xs text-slate-400">
            {breadcrumbs.map((crumb, i) => (
              <span key={crumb.id} className="flex items-center">
                {i > 0 && <span className="mx-2">/</span>}
                <span className={i === breadcrumbs.length - 1 ? 'text-white font-medium' : 'hover:text-white cursor-pointer'} onClick={() => i < breadcrumbs.length - 1 && loadView(savedViews.find(v => v.id === crumb.id) || DEFAULT_VIEWS[0])}>
                  {crumb.label}
                </span>
              </span>
            ))}
          </nav>
        </div>
        
        <div className="flex items-center gap-3">
          {/* Live Status */}
          <div className="hidden sm:flex items-center gap-2 text-xs">
            <span className={`w-2 h-2 rounded-full ${isConnected ? 'bg-emerald-500 animate-pulse' : 'bg-red-500'}`}></span>
            <span className="text-slate-400">{isConnected ? 'Live' : 'Offline'}</span>
            {lastUpdate && <span className="text-slate-500">{Math.round((Date.now() - lastUpdate.getTime()) / 1000)}s ago</span>}
          </div>
          
          {/* Auto-update toggle */}
          <button onClick={() => setAutoUpdate(a => !a)} className={`p-1.5 rounded text-xs ${autoUpdate ? 'bg-emerald-600 text-white' : 'bg-slate-700 text-slate-400'}`} title="Toggle auto-update">
            🔄
          </button>
          
          {/* Notifications */}
          <div className="relative">
            <button onClick={() => setShowNotifications(n => !n)} className="p-2 hover:bg-slate-700 rounded relative">
              🔔
              {unreadCount > 0 && <span className="absolute -top-1 -right-1 w-4 h-4 bg-red-500 rounded-full text-xs flex items-center justify-center">{unreadCount}</span>}
            </button>
            
            {showNotifications && (
              <div className="absolute right-0 top-10 w-80 bg-slate-800 border border-slate-700 rounded-lg shadow-xl max-h-96 overflow-auto">
                <div className="flex justify-between items-center p-3 border-b border-slate-700">
                  <span className="font-medium text-sm">Notifications</span>
                  {unreadNotifications.length > 0 && <button onClick={readAll} className="text-xs text-indigo-400 hover:text-indigo-300">Mark all read</button>}
                </div>
                {notifications.length === 0 ? (
                  <p className="p-4 text-center text-slate-400 text-sm">No notifications</p>
                ) : (
                  notifications.map(n => (
                    <div key={n.id} className={`p-3 border-b border-slate-700/50 text-sm ${n.read ? 'opacity-60' : ''}`}>
                      <div className="flex items-start gap-2">
                        <span className={`w-2 h-2 mt-1.5 rounded-full flex-shrink-0 ${
                          n.type === 'success' ? 'bg-emerald-500' : n.type === 'error' ? 'bg-red-500' : n.type === 'warning' ? 'bg-amber-500' : 'bg-blue-500'
                        }`}></span>
                        <div>
                          <p className="text-slate-200">{n.message}</p>
                          <p className="text-xs text-slate-500 mt-1">{n.time.toLocaleTimeString()}</p>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
          
          {/* Views dropdown */}
          <select onChange={e => { const view = savedViews.find(v => v.id === e.target.value); if (view) loadView(view); }}
            className="bg-slate-700 text-xs rounded px-2 py-1 border-none hidden sm:block" value="">
            {savedViews.map(v => <option key={v.id} value={v.id}>{v.name}</option>)}
          </select>
          
          {/* Export */}
          <div className="relative group">
            <button className="p-2 hover:bg-slate-700 rounded" title="Export">📤</button>
            <div className="absolute right-0 top-10 w-32 bg-slate-800 border border-slate-700 rounded-lg shadow-xl opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all">
              <button onClick={() => handleExport('json')} className="w-full px-3 py-2 text-xs text-left hover:bg-slate-700">JSON</button>
              <button onClick={() => handleExport('markdown')} className="w-full px-3 py-2 text-xs text-left hover:bg-slate-700">Markdown</button>
            </div>
          </div>
          
          {/* Fullscreen */}
          <button onClick={toggleFullscreen} className="p-2 hover:bg-slate-700 rounded" title="Fullscreen (F11)">
            {isFullscreen ? '⛶' : '⛶'}
          </button>
          
          {/* Theme */}
          <button onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')} className="p-2 hover:bg-slate-700 rounded" title="Toggle theme">
            {theme === 'dark' ? '☀️' : '🌙'}
          </button>
          
          {/* Shortcuts */}
          <button onClick={() => setShowShortcuts(true)} className="p-2 hover:bg-slate-700 rounded" title="Shortcuts (Ctrl+K)">⌨️</button>
          
          {/* Auth */}
          <button onClick={() => setShowApiKeyModal(true)} className="p-2 hover:bg-slate-700 rounded" title="API Key">
            {apiKey ? '🔓' : '🔒'}
          </button>
        </div>
      </header>

      {/* Main Content */}
      <div className="flex h-[calc(100vh-56px)]">
        {/* Sidebar - Desktop */}
        <aside className="w-16 lg:w-48 bg-slate-800/50 border-r border-slate-700/50 p-2 hidden md:block">
          <nav className="space-y-1">
            {[
              { id: 'goal', label: 'Goal', icon: '🎯' },
              { id: 'workflow', label: 'Workflow', icon: '⚙️' },
              { id: 'roadmap', label: 'Roadmap', icon: '📋' },
              { id: 'clarification', label: 'Clarify', icon: '❓' },
              { id: 'explain', label: 'Explain', icon: '💡' },
              { id: 'health', label: 'Health', icon: '📊' },
              { id: 'logs', label: 'Logs', icon: '📝' },
            ].map(item => (
              <button key={item.id} onClick={() => setActivePanel(item.id)}
                className={`w-full flex items-center gap-2 px-3 py-2.5 rounded-lg text-sm transition-all ${activePanel === item.id ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-500/20' : 'hover:bg-slate-700/50 text-slate-400 hover:text-white'}`}>
                <span>{item.icon}</span>
                <span className="hidden lg:inline">{item.label}</span>
              </button>
            ))}
          </nav>
        </aside>

        {/* Mobile Tab Bar */}
        <div className="fixed bottom-0 left-0 right-0 bg-slate-800/95 backdrop-blur border-t border-slate-700/50 md:hidden z-50">
          <div className="flex justify-around py-2">
            {[
              { id: 'goal', label: 'Goal', icon: '🎯' },
              { id: 'workflow', label: 'Flow', icon: '⚙️' },
              { id: 'explain', label: 'Explain', icon: '💡' },
              { id: 'health', label: 'Health', icon: '📊' },
            ].map(item => (
              <button key={item.id} onClick={() => setActivePanel(item.id)}
                className={`flex flex-col items-center px-3 py-1 text-xs ${activePanel === item.id ? 'text-indigo-400' : 'text-slate-400'}`}>
                <span className="text-lg">{item.icon}</span>
                {item.label}
              </button>
            ))}
          </div>
        </div>

        {/* Content Area */}
        <main className="flex-1 p-4 pb-20 md:pb-4 overflow-auto">
          {/* Panel Wrapper */}
          <div className={`transition-all duration-300 ${collapsedPanels.has(activePanel) ? 'h-10' : ''}`}>
            
            {/* GOAL PANEL */}
            {activePanel === 'goal' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wide">Mission Input</h2>
                  <button onClick={() => togglePanel('goal')} className="text-slate-500 hover:text-white text-lg">−</button>
                </div>
                
                <div className={`bg-slate-800/80 backdrop-blur rounded-xl border border-slate-700/50 p-5 shadow-xl ${collapsedPanels.has('goal') ? 'hidden' : ''}`}>
                  <textarea value={goal} onChange={e => setGoal(e.target.value)}
                    placeholder="Enter your goal... (e.g., 'build a social media platform')"
                    className="w-full bg-slate-900/50 border border-slate-600/50 rounded-lg px-4 py-3 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-transparent transition-all resize-y min-h-[100px]"
                  />
                  
                  <div className="mt-4 flex flex-wrap gap-3">
                    <select value={mode} onChange={e => setMode(e.target.value)} 
                      className="bg-slate-700/50 border border-slate-600/50 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500/50">
                      <option value="strict">Strict - Ask all</option>
                      <option value="balanced">Balanced - Critical</option>
                      <option value="auto_assume">Auto Assume</option>
                      <option value="blueprint_only">Blueprint Only</option>
                    </select>
                  </div>
                  
                  {/* Action Preview */}
                  <div className="mt-4 p-3 bg-slate-900/50 rounded-lg text-xs text-slate-400">
                    <span className="font-medium text-slate-300">Flow preview:</span> Clarify → Roadmap → Bootstrap → Execute
                  </div>
                  
                  {/* Actions */}
                  <div className="mt-4 flex flex-wrap gap-2">
                    <button onClick={handleClarify} disabled={!goal}
                      className="px-4 py-2 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-all flex items-center gap-2">
                      ❓ Clarify
                    </button>
                    <button onClick={handleRoadmap} disabled={!goal}
                      className="px-4 py-2 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-all flex items-center gap-2">
                      📋 Roadmap
                    </button>
                    <button onClick={handleExecute} disabled={!goal || isExecuting}
                      className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-all flex items-center gap-2 shadow-lg shadow-indigo-500/20">
                      {isExecuting ? (
                        <><span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> Executing...</>
                      ) : (
                        <>▶ Execute</>
                      )}
                    </button>
                    <button onClick={handleExplain} disabled={!workflowId}
                      className="px-4 py-2 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg text-sm font-medium transition-all">
                      💡 Explain
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* WORKFLOW PANEL */}
            {activePanel === 'workflow' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wide">Workflow Timeline</h2>
                  <button onClick={() => togglePanel('workflow')} className="text-slate-500 hover:text-white">−</button>
                </div>
                
                <div className={`bg-slate-800/80 backdrop-blur rounded-xl border border-slate-700/50 p-5 shadow-xl ${collapsedPanels.has('workflow') ? 'hidden' : ''}`}>
                  {/* Timeline */}
                  <div className="space-y-3">
                    {[
                      { step: 1, name: 'Clarify', status: clarification ? 'completed' : workflowId ? 'completed' : 'idle' },
                      { step: 2, name: 'Plan', status: roadmap ? 'completed' : workflowId ? 'completed' : 'idle' },
                      { step: 3, name: 'Execute', status: isExecuting ? 'running' : workflowId ? 'completed' : 'idle' },
                    ].map((item, i) => (
                      <div key={i} className="flex items-center gap-4">
                        <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold ${
                          item.status === 'completed' ? 'bg-emerald-500 text-white' :
                          item.status === 'running' ? 'bg-blue-500 text-white animate-pulse' :
                          'bg-slate-700 text-slate-400'
                        }`}>
                          {item.status === 'completed' ? '✓' : item.step}
                        </div>
                        <div className="flex-1">
                          <p className="font-medium">{item.name}</p>
                          <p className={`text-xs ${
                            item.status === 'completed' ? 'text-emerald-400' :
                            item.status === 'running' ? 'text-blue-400' : 'text-slate-500'
                          }`}>
                            {item.status === 'completed' ? 'Done' : item.status === 'running' ? 'In progress...' : 'Pending'}
                          </p>
                        </div>
                        {i < 2 && <div className="w-8 h-0.5 bg-slate-700"></div>}
                      </div>
                    ))}
                  </div>
                  
                  {workflowId && (
                    <div className="mt-4 p-3 bg-slate-900/50 rounded-lg">
                      <p className="text-xs text-slate-400">Workflow ID</p>
                      <p className="font-mono text-sm">{workflowId}</p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* ROADMAP PANEL */}
            {activePanel === 'roadmap' && roadmap && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wide">Project Roadmap</h2>
                  <button onClick={() => togglePanel('roadmap')} className="text-slate-500 hover:text-white">−</button>
                </div>
                
                <div className={`bg-slate-800/80 backdrop-blur rounded-xl border border-slate-700/50 p-5 shadow-xl ${collapsedPanels.has('roadmap') ? 'hidden' : ''}`}>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                    <div className="p-3 bg-slate-900/50 rounded-lg">
                      <p className="text-xs text-slate-400">Complexity</p>
                      <p className="font-semibold text-amber-400">{roadmap.complexity}</p>
                    </div>
                    <div className="p-3 bg-slate-900/50 rounded-lg">
                      <p className="text-xs text-slate-400">Est. Duration</p>
                      <p className="font-semibold">{roadmap.estimated_months} months</p>
                    </div>
                    <div className="p-3 bg-slate-900/50 rounded-lg">
                      <p className="text-xs text-slate-400">Phases</p>
                      <p className="font-semibold">{roadmap.development_phases?.length || 0}</p>
                    </div>
                    <div className="p-3 bg-slate-900/50 rounded-lg">
                      <p className="text-xs text-slate-400">Architecture</p>
                      <p className="font-semibold">{roadmap.architecture_type}</p>
                    </div>
                  </div>
                  
                  <h3 className="text-sm font-semibold text-slate-400 mb-3">Development Phases</h3>
                  <div className="space-y-2">
                    {roadmap.development_phases?.map((phase, i) => (
                      <div key={i} className="flex items-center gap-3 p-3 bg-slate-900/50 rounded-lg">
                        <span className="w-6 h-6 flex items-center justify-center bg-indigo-600 rounded-full text-xs font-bold">{i + 1}</span>
                        <span className="font-medium">{phase.Name}</span>
                        <span className="text-xs text-slate-500 ml-auto">{phase.weeks} weeks</span>
                      </div>
                    ))}
                  </div>
                  
                  <h3 className="text-sm font-semibold text-slate-400 mb-3 mt-6">Stack</h3>
                  <div className="flex flex-wrap gap-2">
                    {roadmap.recommended_stack?.map((tech, i) => (
                      <span key={i} className="px-2 py-1 bg-indigo-600/20 text-indigo-300 rounded text-xs">{tech}</span>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* EXPLAIN PANEL */}
            {activePanel === 'explain' && explain && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wide">Workflow Explanation</h2>
                  <button onClick={() => togglePanel('explain')} className="text-slate-500 hover:text-white">−</button>
                </div>
                
                <div className={`bg-slate-800/80 backdrop-blur rounded-xl border border-slate-700/50 p-5 shadow-xl ${collapsedPanels.has('explain') ? 'hidden' : ''}`}>
                  {/* Quick Summary */}
                  <div className="p-4 bg-indigo-600/20 border border-indigo-500/30 rounded-lg mb-6">
                    <p className="text-xs text-indigo-400 font-semibold mb-1">SUMMARY</p>
                    <p className="text-sm">{explain.final_summary}</p>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4 mb-6">
                    <div className="p-3 bg-slate-900/50 rounded-lg">
                      <p className="text-xs text-slate-400">Goal</p>
                      <p className="font-medium text-sm">{explain.goal}</p>
                    </div>
                    <div className="p-3 bg-slate-900/50 rounded-lg">
                      <p className="text-xs text-slate-400">Intent</p>
                      <p className="font-medium">{explain.intent?.task_type}</p>
                    </div>
                  </div>
                  
                  {/* Assumptions */}
                  {explain.assumptions?.length > 0 && (
                    <div className="mb-6">
                      <h3 className="text-sm font-semibold text-slate-400 mb-3 flex items-center gap-2">
                        <span className="w-2 h-2 bg-amber-500 rounded-full"></span>
                        Assumptions ({explain.assumptions.length})
                      </h3>
                      <div className="space-y-2">
                        {explain.assumptions.map((a: any, i: number) => (
                          <div key={i} className="p-3 bg-slate-900/50 rounded-lg border-l-2 border-amber-500/50">
                            <div className="flex items-center gap-2">
                              <span className="font-mono text-xs text-indigo-400">{a.key}</span>
                              <span className="text-slate-500">→</span>
                              <span className="text-sm">{String(a.value)}</span>
                            </div>
                            <p className="text-xs text-slate-500 mt-1">{a.reason}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  
                  {/* Decisions */}
                  {explain.decisions?.length > 0 && (
                    <div>
                      <h3 className="text-sm font-semibold text-slate-400 mb-3 flex items-center gap-2">
                        <span className="w-2 h-2 bg-emerald-500 rounded-full"></span>
                        Decisions ({explain.decisions.length})
                      </h3>
                      <div className="space-y-2">
                        {explain.decisions.map((d: any, i: number) => (
                          <details key={i} className="p-3 bg-slate-900/50 rounded-lg group">
                            <summary className="cursor-pointer flex items-center gap-2">
                              <span className="text-indigo-400 text-sm font-medium">{d.step}</span>
                              <span className="text-slate-300">{d.decision}</span>
                            </summary>
                            <p className="text-xs text-slate-500 mt-2 pl-4 border-l-2 border-slate-700">{d.reason}</p>
                          </details>
                        ))}
                      </div>
                    </div>
                  )}
                  
                  {/* Agents */}
                  {explain.agents_used?.length > 0 && (
                    <div className="mt-6">
                      <h3 className="text-sm font-semibold text-slate-400 mb-3">Agents Used</h3>
                      <div className="flex flex-wrap gap-2">
                        {explain.agents_used.map((agent: any, i: number) => (
                          <span key={i} className="px-3 py-1 bg-emerald-600/20 text-emerald-400 rounded-full text-xs">
                            {agent.agent} ({agent.tasks_assigned} tasks)
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* CLARIFICATION PANEL */}
            {activePanel === 'clarification' && clarification && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wide">Clarification</h2>
                  <button onClick={() => togglePanel('clarification')} className="text-slate-500 hover:text-white">−</button>
                </div>
                
                <div className={`bg-slate-800/80 backdrop-blur rounded-xl border border-slate-700/50 p-5 shadow-xl ${collapsedPanels.has('clarification') ? 'hidden' : ''}`}>
                  {clarification.needs_clarification ? (
                    <div className="space-y-3">
                      {clarification.questions?.map((q, i) => (
                        <div key={i} className="p-3 bg-amber-600/20 border border-amber-500/30 rounded-lg flex items-start gap-3">
                          <span className="text-amber-400">❓</span>
                          <p className="text-sm">{q}</p>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="p-4 bg-emerald-600/20 border border-emerald-500/30 rounded-lg text-center">
                      <span className="text-emerald-400 text-lg">✓</span>
                      <p className="text-sm text-emerald-300 mt-2">Goal is clear, ready to execute</p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* HEALTH PANEL */}
            {activePanel === 'health' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wide">System Health</h2>
                  <button onClick={() => togglePanel('health')} className="text-slate-500 hover:text-white">−</button>
                </div>
                
                <div className={`bg-slate-800/80 backdrop-blur rounded-xl border border-slate-700/50 p-5 shadow-xl ${collapsedPanels.has('health') ? 'hidden' : ''}`}>
                  <div className="flex items-center gap-2 mb-4">
                    <span className={`w-3 h-3 rounded-full ${health?.status === 'ok' ? 'bg-emerald-500' : 'bg-red-500'}`}></span>
                    <span className="font-medium">{health?.status === 'ok' ? 'All Systems Operational' : 'System Error'}</span>
                  </div>
                  <pre className="text-xs font-mono bg-slate-900/50 p-4 rounded-lg overflow-auto max-h-64">
                    {JSON.stringify(health, null, 2)}
                  </pre>
                </div>
              </div>
            )}

            {/* LOGS PANEL */}
            {activePanel === 'logs' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wide">Activity Log</h2>
                  <button onClick={() => togglePanel('logs')} className="text-slate-500 hover:text-white">−</button>
                </div>
                
                <div className={`bg-slate-800/80 backdrop-blur rounded-xl border border-slate-700/50 p-5 shadow-xl ${collapsedPanels.has('logs') ? 'hidden' : ''}`}>
                  <div className="font-mono text-xs max-h-96 overflow-auto space-y-1" ref={logsEndRef}>
                    {activities.length === 0 ? (
                      <p className="text-slate-500 text-center py-8">No activity yet</p>
                    ) : (
                      activities.map((a, i) => (
                        <div key={i} className="flex gap-3 py-1.5 border-b border-slate-700/30 hover:bg-slate-800/50 px-2 -mx-2 rounded">
                          <span className="text-slate-500 flex-shrink-0">{a.time}</span>
                          <span className={`flex-shrink-0 w-2 h-2 rounded-full mt-1 ${
                            a.type === 'error' ? 'bg-red-500' : a.type === 'success' ? 'bg-emerald-500' : 'bg-slate-500'
                          }`}></span>
                          <span className={`${a.type === 'error' ? 'text-red-400' : a.type === 'success' ? 'text-emerald-400' : 'text-slate-300'}`}>{a.event}</span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        </main>
      </div>

      {/* Toast Container */}
      <div className="toast-container">
        {toasts.map(t => (
          <div key={t.id} className={`toast toast-${t.type}`}>{t.message}</div>
        ))}
      </div>

      {/* Modals */}
      {showApiKeyModal && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50" onClick={() => setShowApiKeyModal(false)}>
          <div className="bg-slate-800 p-6 rounded-xl w-96 border border-slate-700 shadow-2xl" onClick={e => e.stopPropagation()}>
            <h2 className="text-lg font-bold mb-4">API Key</h2>
            <input type="password" value={apiKey} onChange={e => setApiKey(e.target.value)}
              placeholder="Enter API key" className="w-full bg-slate-900 border border-slate-600 rounded-lg px-4 py-2 mb-4 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              autoFocus />
            <div className="flex gap-2">
              <button onClick={() => { localStorage.setItem('api_key', apiKey); setShowApiKeyModal(false); addToast('success', 'API key saved'); }}
                className="flex-1 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 rounded-lg font-medium transition-colors">Save</button>
              <button onClick={() => { localStorage.removeItem('api_key'); setApiKey(''); setShowApiKeyModal(false); }}
                className="px-4 py-2 bg-slate-700 hover:bg-slate-600 rounded-lg transition-colors">Clear</button>
            </div>
          </div>
        </div>
      )}

      {showShortcuts && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50" onClick={() => setShowShortcuts(false)}>
          <div className="bg-slate-800 p-6 rounded-xl w-[500px] max-h-[80vh] overflow-auto border border-slate-700 shadow-2xl" onClick={e => e.stopPropagation()}>
            <h2 className="text-lg font-bold mb-4">Keyboard Shortcuts</h2>
            <div className="space-y-1">
              {[
                { keys: ['Ctrl', 'Enter'], action: 'Execute workflow' },
                { keys: ['Ctrl', 'Shift', 'C'], action: 'Clarify goal' },
                { keys: ['Ctrl', 'Shift', 'R'], action: 'Generate roadmap' },
                { keys: ['Ctrl', 'Shift', 'E'], action: 'Explain workflow' },
                { keys: ['Ctrl', 'Z'], action: 'Undo last action' },
                { keys: ['Ctrl', 'Shift', 'T'], action: 'Toggle theme' },
                { keys: ['Ctrl', 'K'], action: 'Show shortcuts' },
                { keys: ['F11'], action: 'Toggle fullscreen' },
                { keys: ['Esc'], action: 'Close modal' },
              ].map((s, i) => (
                <div key={i} className="flex justify-between py-2.5 border-b border-slate-700/50">
                  <span className="text-sm text-slate-300">{s.action}</span>
                  <span className="flex gap-1">
                    {s.keys.map(k => <kbd key={k} className="px-2 py-1 bg-slate-700 rounded text-xs">{k}</kbd>)}
                  </span>
                </div>
              ))}
            </div>
            <button onClick={() => setShowShortcuts(false)} className="w-full mt-4 px-4 py-2 bg-slate-700 hover:bg-slate-600 rounded-lg transition-colors">Close</button>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;

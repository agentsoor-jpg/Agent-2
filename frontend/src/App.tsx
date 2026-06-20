import { useState, useEffect, useCallback, useRef } from 'react';
import { 
  Activity, Bot, MessageSquare, Settings, Play, Plus, Trash2, 
  Copy, Download, Upload, Moon, Sun, Globe, 
  ChevronDown, ChevronRight, Layers, Database, Network, 
  Zap, Shield, Clock, CheckCircle, XCircle,
  Send, Mic, FileText, Code, Terminal, GitBranch,
  Users, Key, RefreshCw, ExternalLink, Eye, Maximize2,
  Volume2, VolumeX, Wifi, WifiOff, Cpu, HardDrive, MemoryStick,
  Search, Bell, Menu
} from 'lucide-react';

// Types
type ToastType = 'success' | 'error' | 'warning' | 'info';
type LogLevel = 'info' | 'warning' | 'error' | 'success';
type AgentStatus = 'idle' | 'running' | 'completed' | 'failed';
type AgentType = 'planner' | 'coder' | 'reviewer' | 'tester' | 'orchestrator';

interface Agent {
  id: string;
  name: string;
  type: AgentType;
  status: AgentStatus;
  model: string;
  tasks: number;
  progress?: number;
  createdAt: Date;
}

interface LogEntry {
  id: string;
  timestamp: Date;
  level: LogLevel;
  message: string;
  agentId?: string;
}

interface Workflow {
  id: string;
  name: string;
  goal: string;
  status: 'draft' | 'running' | 'completed' | 'failed';
  agents: string[];
  createdAt: Date;
  updatedAt: Date;
}

interface Message {
  id: string;
  role: 'user' | 'assistant' | 'system' | 'agent';
  content: string;
  agentId?: string;
  timestamp: Date;
}

interface Notification {
  id: string;
  type: ToastType;
  title: string;
  message: string;
  timestamp: Date;
  read: boolean;
}

interface SystemMetrics {
  cpu: number;
  memory: number;
  disk: number;
  network: number;
  uptime: number;
}

// Main Dashboard Component
export default function Dashboard() {
  // Theme
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');

  // Language
  const [language, setLanguage] = useState<'en' | 'ar'>('ar');
  const isRTL = language === 'ar';

  // Core State
  const [agents, setAgents] = useState<Agent[]>([]);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [systemMetrics, setSystemMetrics] = useState<SystemMetrics>({ cpu: 0, memory: 0, disk: 0, network: 0, uptime: 0 });
  const [activityLog, setActivityLog] = useState<LogEntry[]>([]);

  // UI State
  const [activeView, setActiveView] = useState<'workflow' | 'agents' | 'chat' | 'knowledge' | 'monitor'>('workflow');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [selectedAgent, setSelectedAgent] = useState<string | null>(null);
  const [showSettings, setShowSettings] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isMuted, setIsMuted] = useState(false);

  // Chat State
  const [inputMessage, setInputMessage] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Workflow State
  const [workflowGoal, setWorkflowGoal] = useState('');
  const [executionMode, setExecutionMode] = useState<'balanced' | 'fast' | 'thorough'>('balanced');

  // Initialize Theme
  useEffect(() => {
    const savedTheme = localStorage.getItem('theme') as 'dark' | 'light' | null;
    if (savedTheme) setTheme(savedTheme);
  }, []);

  // Apply Theme
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
    document.documentElement.classList.toggle('light', theme === 'light');
    document.documentElement.dir = isRTL ? 'rtl' : 'ltr';
    document.documentElement.lang = language;
    localStorage.setItem('theme', theme);
  }, [theme, isRTL, language]);

  // Simulate System Metrics
  useEffect(() => {
    const interval = setInterval(() => {
      setSystemMetrics({
        cpu: Math.random() * 100,
        memory: 40 + Math.random() * 30,
        disk: 60 + Math.random() * 20,
        network: Math.random() * 100,
        uptime: Date.now() / 1000
      });
    }, 2000);
    return () => clearInterval(interval);
  }, []);

  // Auto-scroll messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Initialize Demo Data
  useEffect(() => {
    setAgents([
      { id: '1', name: 'المخطط الرئيسي', type: 'orchestrator', status: 'idle', model: 'Claude-3.5', tasks: 0, createdAt: new Date() },
      { id: '2', name: 'مطور الويب', type: 'coder', status: 'idle', model: 'GPT-4', tasks: 0, createdAt: new Date() },
      { id: '3', name: 'مراجع الكود', type: 'reviewer', status: 'idle', model: 'Claude-3.5', tasks: 0, createdAt: new Date() },
      { id: '4', name: 'مختبر الجودة', type: 'tester', status: 'idle', model: 'GPT-4', tasks: 0, createdAt: new Date() },
    ]);
  }, []);

  // Add Notification
  const addNotification = useCallback((type: ToastType, title: string, message: string) => {
    const id = Date.now().toString();
    setNotifications(prev => [{ id, type, title, message, timestamp: new Date(), read: false }, ...prev.slice(0, 49)]);
  }, []);

  // Log Activity
  const logActivity = useCallback((level: LogLevel, message: string, agentId?: string) => {
    const entry: LogEntry = { id: Date.now().toString(), timestamp: new Date(), level, message, agentId };
    setActivityLog(prev => [entry, ...prev.slice(0, 499)]);
  }, []);

  // Execute Workflow
  const executeWorkflow = useCallback(async () => {
    if (!workflowGoal.trim()) return;
    
    logActivity('info', `بدء تنفيذ الهدف: ${workflowGoal.slice(0, 50)}...`);
    addNotification('info', 'جاري التنفيذ', 'تم بدء سير العمل');
    
    const newWorkflow: Workflow = {
      id: Date.now().toString(),
      name: workflowGoal.slice(0, 30),
      goal: workflowGoal,
      status: 'running',
      agents: agents.map(a => a.id),
      createdAt: new Date(),
      updatedAt: new Date()
    };
    setWorkflows(prev => [...prev, newWorkflow]);

    // Simulate agent activity
    for (const agent of agents) {
      setTimeout(() => {
        setAgents(prev => prev.map(a => a.id === agent.id ? { ...a, status: 'running', tasks: a.tasks + 1, progress: 0 } : a));
        logActivity('info', `الوكيل ${agent.name} بدأ العمل`, agent.id);
        
        const progressInterval = setInterval(() => {
          setAgents(prev => {
            const current = prev.find(a => a.id === agent.id);
            if (current && current.progress !== undefined && current.progress < 100) {
              const newProgress = current.progress + Math.random() * 20;
              if (newProgress >= 100) {
                clearInterval(progressInterval);
                return prev.map(a => a.id === agent.id ? { ...a, status: 'completed', progress: 100 } : a);
              }
              return prev.map(a => a.id === agent.id ? { ...a, progress: newProgress } : a);
            }
            return prev;
          });
        }, 1000);
      }, agents.indexOf(agent) * 2000);
    }

    // Complete workflow after all agents
    setTimeout(() => {
      setWorkflows(prev => prev.map(w => w.id === newWorkflow.id ? { ...w, status: 'completed', updatedAt: new Date() } : w));
      setAgents(prev => prev.map(a => ({ ...a, status: 'idle', progress: undefined })));
      addNotification('success', 'اكتمل', 'تم إكمال سير العمل بنجاح');
      logActivity('success', 'اكتمل سير العمل');
    }, 10000);
  }, [workflowGoal, agents, logActivity, addNotification]);

  // Send Message
  const sendMessage = useCallback(async () => {
    if (!inputMessage.trim() || isStreaming) return;
    
    const userMsg: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: inputMessage,
      timestamp: new Date()
    };
    setMessages(prev => [...prev, userMsg]);
    setInputMessage('');
    setIsStreaming(true);
    logActivity('info', 'رسالة مرسلة');

    const assistantMsg: Message = {
      id: (Date.now() + 1).toString(),
      role: 'assistant',
      content: '',
      timestamp: new Date(),
      agentId: agents[0]?.id
    };
    setMessages(prev => [...prev, assistantMsg]);

    const response = "مرحباً! أنا مساعدك الذكي. كيف يمكنني مساعدتك اليوم؟";
    
    for (let i = 0; i < response.length; i++) {
      await new Promise(resolve => setTimeout(resolve, 30));
      setMessages(prev => prev.map(m => m.id === assistantMsg.id ? { ...m, content: response.slice(0, i + 1) } : m));
    }
    
    setIsStreaming(false);
    logActivity('success', 'تم استلام الرد');
  }, [inputMessage, isStreaming, agents, logActivity]);

  // Get Status Icon
  const getStatusIcon = (status: AgentStatus) => {
    switch (status) {
      case 'running': return <div className="w-3 h-3 bg-emerald-500 rounded-full animate-pulse" />;
      case 'completed': return <CheckCircle className="w-4 h-4 text-emerald-500" />;
      case 'failed': return <XCircle className="w-4 h-4 text-red-500" />;
      default: return <div className="w-3 h-3 bg-slate-500 rounded-full" />;
    }
  };

  // Get Agent Type Icon
  const getAgentTypeIcon = (type: AgentType) => {
    switch (type) {
      case 'orchestrator': return <Network className="w-4 h-4" />;
      case 'planner': return <Layers className="w-4 h-4" />;
      case 'coder': return <Code className="w-4 h-4" />;
      case 'reviewer': return <Eye className="w-4 h-4" />;
      case 'tester': return <Zap className="w-4 h-4" />;
      default: return <Bot className="w-4 h-4" />;
    }
  };

  const unreadCount = notifications.filter(n => !n.read).length;

  return (
    <div className={`min-h-screen ${theme === 'dark' ? 'bg-slate-950 text-slate-100' : 'bg-slate-50 text-slate-900'} transition-colors duration-300`}>
      {/* Top Bar */}
      <header className={`h-16 ${theme === 'dark' ? 'bg-slate-900/95 border-slate-800' : 'bg-white border-slate-200'} border-b backdrop-blur-xl sticky top-0 z-50`}>
        <div className="h-full flex items-center justify-between px-4">
          {/* Logo & Title */}
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center">
                <Bot className="w-6 h-6 text-white" />
              </div>
              <span className="font-bold text-lg">Agent Dashboard</span>
            </div>
          </div>

          {/* Center - Quick Actions */}
          <div className="hidden md:flex items-center gap-2">
            <button onClick={() => setActiveView('workflow')} className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${activeView === 'workflow' ? 'bg-indigo-600 text-white' : theme === 'dark' ? 'hover:bg-slate-800' : 'hover:bg-slate-100'}`}>
              {isRTL ? 'سير العمل' : 'Workflow'}
            </button>
            <button onClick={() => setActiveView('agents')} className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${activeView === 'agents' ? 'bg-indigo-600 text-white' : theme === 'dark' ? 'hover:bg-slate-800' : 'hover:bg-slate-100'}`}>
              {isRTL ? 'الوكلاء' : 'Agents'}
            </button>
            <button onClick={() => setActiveView('chat')} className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${activeView === 'chat' ? 'bg-indigo-600 text-white' : theme === 'dark' ? 'hover:bg-slate-800' : 'hover:bg-slate-100'}`}>
              {isRTL ? 'المحادثة' : 'Chat'}
            </button>
            <button onClick={() => setActiveView('monitor')} className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${activeView === 'monitor' ? 'bg-indigo-600 text-white' : theme === 'dark' ? 'hover:bg-slate-800' : 'hover:bg-slate-100'}`}>
              {isRTL ? 'المراقبة' : 'Monitor'}
            </button>
          </div>

          {/* Right Actions */}
          <div className="flex items-center gap-2">
            {/* Status */}
            <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-500/20 text-emerald-400 text-xs">
              <div className="w-2 h-2 bg-emerald-500 rounded-full animate-pulse" />
              <span>متصل</span>
            </div>

            {/* Notifications */}
            <div className="relative">
              <button onClick={() => setShowNotifications(n => !n)} className={`p-2 rounded-lg relative ${theme === 'dark' ? 'hover:bg-slate-800' : 'hover:bg-slate-100'}`}>
                <Bell className="w-5 h-5" />
                {unreadCount > 0 && <span className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 rounded-full text-xs flex items-center justify-center">{unreadCount}</span>}
              </button>

              {showNotifications && (
                <div className={`absolute right-0 top-12 w-80 ${theme === 'dark' ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'} border rounded-xl shadow-2xl max-h-96 overflow-auto`}>
                  <div className={`flex justify-between items-center p-4 border-b ${theme === 'dark' ? 'border-slate-700' : 'border-slate-200'}`}>
                    <span className="font-semibold">الإشعارات</span>
                    <button onClick={() => setNotifications(prev => prev.map(n => ({ ...n, read: true })))} className="text-xs text-indigo-400">قراءة الكل</button>
                  </div>
                  {notifications.length === 0 ? (
                    <p className="p-8 text-center text-slate-500">لا توجد إشعارات</p>
                  ) : (
                    notifications.map(n => (
                      <div key={n.id} className={`p-4 border-b ${theme === 'dark' ? 'border-slate-700/50' : 'border-slate-100'} ${!n.read ? (theme === 'dark' ? 'bg-slate-700/50' : 'bg-indigo-50') : ''}`}>
                        <div className="flex items-start gap-3">
                          <div className={`w-2 h-2 mt-2 rounded-full flex-shrink-0 ${n.type === 'success' ? 'bg-emerald-500' : n.type === 'error' ? 'bg-red-500' : n.type === 'warning' ? 'bg-amber-500' : 'bg-blue-500'}`} />
                          <div>
                            <p className="font-medium text-sm">{n.title}</p>
                            <p className="text-xs text-slate-500 mt-1">{n.message}</p>
                          </div>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>

            {/* Language */}
            <button onClick={() => setLanguage(l => l === 'en' ? 'ar' : 'en')} className={`px-3 py-1.5 rounded-lg text-sm font-medium ${theme === 'dark' ? 'bg-slate-800 hover:bg-slate-700' : 'bg-slate-100 hover:bg-slate-200'}`}>
              {language === 'en' ? 'عربي' : 'EN'}
            </button>

            {/* Theme */}
            <button onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')} className={`p-2 rounded-lg ${theme === 'dark' ? 'hover:bg-slate-800' : 'hover:bg-slate-100'}`}>
              {theme === 'dark' ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
            </button>

            {/* Settings */}
            <button onClick={() => setShowSettings(s => !s)} className={`p-2 rounded-lg ${theme === 'dark' ? 'hover:bg-slate-800' : 'hover:bg-slate-100'}`}>
              <Settings className="w-5 h-5" />
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex h-[calc(100vh-4rem)]">
        {/* Sidebar */}
        <aside className={`${sidebarCollapsed ? 'w-16' : 'w-64'} ${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} border-e transition-all duration-300 overflow-hidden`}>
          <div className="flex flex-col h-full p-2">
            <button onClick={() => setSidebarCollapsed(c => !c)} className={`p-2 rounded-lg ${theme === 'dark' ? 'hover:bg-slate-800' : 'hover:bg-slate-100'}`}>
              {sidebarCollapsed ? <ChevronRight className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>

            {!sidebarCollapsed && (
              <>
                <div className="mt-4 space-y-2">
                  <div className={`p-3 rounded-lg ${theme === 'dark' ? 'bg-slate-800' : 'bg-slate-50'}`}>
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-slate-500">الوكلاء النشطون</span>
                      <span className="text-lg font-bold text-emerald-400">{agents.filter(a => a.status === 'running').length}</span>
                    </div>
                  </div>
                  <div className={`p-3 rounded-lg ${theme === 'dark' ? 'bg-slate-800' : 'bg-slate-50'}`}>
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-slate-500">المهام المكتملة</span>
                      <span className="text-lg font-bold text-blue-400">{workflows.filter(w => w.status === 'completed').length}</span>
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>
        </aside>

        {/* Content Area */}
        <div className="flex-1 overflow-auto p-6">
          {/* Workflow View */}
          {activeView === 'workflow' && (
            <div className="max-w-4xl mx-auto space-y-6">
              <div className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-2xl border p-6 shadow-xl`}>
                <h2 className="text-xl font-bold mb-4">{isRTL ? '🚀 ابدأ سير عمل جديد' : '🚀 Start New Workflow'}</h2>
                
                <textarea
                  value={workflowGoal}
                  onChange={e => setWorkflowGoal(e.target.value)}
                  placeholder={isRTL ? 'صف هدفك هنا...' : 'Describe your goal here...'}
                  className={`w-full h-32 p-4 rounded-xl ${theme === 'dark' ? 'bg-slate-800 border-slate-700' : 'bg-slate-50 border-slate-200'} border resize-none focus:outline-none focus:ring-2 focus:ring-indigo-500/50`}
                />

                <div className="flex items-center justify-between mt-4">
                  <select value={executionMode} onChange={e => setExecutionMode(e.target.value as any)} className={`px-3 py-1.5 rounded-lg ${theme === 'dark' ? 'bg-slate-800 border-slate-700' : 'bg-slate-100 border-slate-200'} border text-sm`}>
                    <option value="fast">{isRTL ? '🚀 سريع' : '🚀 Fast'}</option>
                    <option value="balanced">{isRTL ? '⚖️ متوازن' : '⚖️ Balanced'}</option>
                    <option value="thorough">{isRTL ? '🔍 شامل' : '🔍 Thorough'}</option>
                  </select>

                  <button
                    onClick={executeWorkflow}
                    disabled={!workflowGoal.trim() || agents.some(a => a.status === 'running')}
                    className="px-6 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 disabled:from-slate-600 disabled:to-slate-600 text-white font-medium rounded-xl transition-all flex items-center gap-2"
                  >
                    <Play className="w-5 h-5" />
                    {isRTL ? 'ابدأ التنفيذ' : 'Start Execution'}
                  </button>
                </div>
              </div>

              {/* Agent Grid */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                {agents.map(agent => (
                  <div key={agent.id} className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-xl border p-4 ${agent.status === 'running' ? 'ring-2 ring-emerald-500/50' : ''}`}>
                    <div className="flex items-start justify-between mb-3">
                      <div className="flex items-center gap-3">
                        <div className={`w-10 h-10 rounded-xl ${agent.status === 'running' ? 'bg-emerald-500' : theme === 'dark' ? 'bg-slate-700' : 'bg-slate-100'} flex items-center justify-center`}>
                          {getAgentTypeIcon(agent.type)}
                        </div>
                        <div>
                          <h3 className="font-semibold">{agent.name}</h3>
                          <p className="text-xs text-slate-500">{agent.model}</p>
                        </div>
                      </div>
                      {getStatusIcon(agent.status)}
                    </div>

                    {agent.progress !== undefined && (
                      <div className="mt-3">
                        <div className={`h-2 rounded-full ${theme === 'dark' ? 'bg-slate-800' : 'bg-slate-100'}`}>
                          <div className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-teal-500" style={{ width: `${agent.progress}%` }} />
                        </div>
                        <p className="text-xs text-slate-500 mt-1">{Math.round(agent.progress)}%</p>
                      </div>
                    )}

                    <div className="flex items-center justify-between mt-3 pt-3 border-t border-slate-700/50">
                      <span className="text-xs text-slate-500">{agent.tasks} {isRTL ? 'مهمة' : 'tasks'}</span>
                      <span className="text-xs px-2 py-0.5 rounded-full bg-slate-700/50">{agent.type}</span>
                    </div>
                  </div>
                ))}
              </div>

              {/* Recent Workflows */}
              <div className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-2xl border p-6 shadow-xl`}>
                <h3 className="text-lg font-bold mb-4">{isRTL ? 'سير العمل الأخير' : 'Recent Workflows'}</h3>
                <div className="space-y-3">
                  {workflows.slice(0, 5).map(w => (
                    <div key={w.id} className={`flex items-center justify-between p-4 rounded-xl ${theme === 'dark' ? 'bg-slate-800/50' : 'bg-slate-50'}`}>
                      <div className="flex items-center gap-3">
                        {w.status === 'running' ? <div className="w-3 h-3 bg-emerald-500 rounded-full animate-pulse" /> : 
                         w.status === 'completed' ? <CheckCircle className="w-4 h-4 text-emerald-500" /> : 
                         <XCircle className="w-4 h-4 text-red-500" />}
                        <div>
                          <p className="font-medium">{w.name}</p>
                          <p className="text-xs text-slate-500">{w.goal.slice(0, 50)}...</p>
                        </div>
                      </div>
                      <span className="text-xs text-slate-500">{w.updatedAt.toLocaleTimeString()}</span>
                    </div>
                  ))}
                  {workflows.length === 0 && (
                    <p className="text-center text-slate-500 py-8">{isRTL ? 'لا يوجد سير عمل بعد' : 'No workflows yet'}</p>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Agents View */}
          {activeView === 'agents' && (
            <div className="max-w-6xl mx-auto">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-2xl font-bold">{isRTL ? '👥 إدارة الوكلاء' : '👥 Agent Management'}</h2>
                <button className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg flex items-center gap-2">
                  <Plus className="w-4 h-4" />
                  {isRTL ? 'إضافة وكيل' : 'Add Agent'}
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {agents.map(agent => (
                  <div key={agent.id} className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-2xl border p-6 shadow-xl`}>
                    <div className="flex items-start gap-4">
                      <div className={`w-16 h-16 rounded-2xl ${agent.status === 'running' ? 'bg-emerald-500/20' : theme === 'dark' ? 'bg-slate-800' : 'bg-slate-100'} flex items-center justify-center`}>
                        <Bot className={`w-8 h-8 ${agent.status === 'running' ? 'text-emerald-500' : 'text-indigo-500'}`} />
                      </div>
                      <div className="flex-1">
                        <div className="flex items-center justify-between">
                          <h3 className="text-lg font-bold">{agent.name}</h3>
                          {getStatusIcon(agent.status)}
                        </div>
                        <p className="text-sm text-slate-500 mt-1">{agent.type} • {agent.model}</p>
                        
                        <div className="flex items-center gap-4 mt-4">
                          <div className="flex-1">
                            <span className="text-xs text-slate-500">{isRTL ? 'المهام' : 'Tasks'}</span>
                            <p className="text-lg font-bold">{agent.tasks}</p>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Chat View */}
          {activeView === 'chat' && (
            <div className={`max-w-4xl mx-auto ${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-2xl border shadow-xl h-[calc(100vh-12rem)] flex flex-col`}>
              <div className="flex-1 overflow-auto p-6 space-y-4">
                {messages.length === 0 && (
                  <div className="h-full flex items-center justify-center">
                    <div className="text-center">
                      <div className={`w-20 h-20 rounded-2xl ${theme === 'dark' ? 'bg-slate-800' : 'bg-slate-100'} flex items-center justify-center mx-auto mb-4`}>
                        <MessageSquare className="w-10 h-10 text-indigo-500" />
                      </div>
                      <h3 className="text-lg font-bold">{isRTL ? 'مرحباً!' : 'Hello!'}</h3>
                      <p className="text-slate-500 mt-2">{isRTL ? 'كيف يمكنني مساعدتك اليوم؟' : 'How can I help you today?'}</p>
                    </div>
                  </div>
                )}
                
                {messages.map(msg => (
                  <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div className={`max-w-[80%] ${msg.role === 'user' ? 'order-2' : ''}`}>
                      <div className={`px-4 py-3 rounded-2xl ${msg.role === 'user' ? 'bg-indigo-600 text-white' : theme === 'dark' ? 'bg-slate-800' : 'bg-slate-100'}`}>
                        <p className="whitespace-pre-wrap">{msg.content}</p>
                      </div>
                      <p className={`text-xs text-slate-500 mt-1 ${msg.role === 'user' ? 'text-right' : ''}`}>{msg.timestamp.toLocaleTimeString()}</p>
                    </div>
                  </div>
                ))}
                <div ref={messagesEndRef} />
              </div>

              <div className={`p-4 border-t ${theme === 'dark' ? 'border-slate-800' : 'border-slate-200'}`}>
                <div className="flex items-center gap-3">
                  <input
                    type="text"
                    value={inputMessage}
                    onChange={e => setInputMessage(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), sendMessage())}
                    placeholder={isRTL ? 'اكتب رسالتك...' : 'Type your message...'}
                    className={`flex-1 px-4 py-3 rounded-xl ${theme === 'dark' ? 'bg-slate-800 border-slate-700' : 'bg-slate-100 border-slate-200'} border focus:outline-none focus:ring-2 focus:ring-indigo-500/50`}
                  />
                  <button onClick={sendMessage} disabled={!inputMessage.trim() || isStreaming} className="p-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-600 text-white">
                    <Send className="w-5 h-5" />
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Monitor View */}
          {activeView === 'monitor' && (
            <div className="max-w-6xl mx-auto space-y-6">
              <h2 className="text-2xl font-bold">{isRTL ? '📊 مراقبة النظام' : '📊 System Monitor'}</h2>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-xl border p-4 shadow-xl`}>
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-xs text-slate-500">{isRTL ? 'المعالج' : 'CPU'}</p>
                      <p className="text-2xl font-bold">{systemMetrics.cpu.toFixed(0)}%</p>
                    </div>
                    <Cpu className="w-8 h-8 text-indigo-500" />
                  </div>
                  <div className="mt-3 h-2 rounded-full bg-slate-700">
                    <div className="h-full rounded-full bg-indigo-500" style={{ width: `${systemMetrics.cpu}%` }} />
                  </div>
                </div>

                <div className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-xl border p-4 shadow-xl`}>
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-xs text-slate-500">{isRTL ? 'الذاكرة' : 'Memory'}</p>
                      <p className="text-2xl font-bold">{systemMetrics.memory.toFixed(0)}%</p>
                    </div>
                    <MemoryStick className="w-8 h-8 text-emerald-500" />
                  </div>
                  <div className="mt-3 h-2 rounded-full bg-slate-700">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${systemMetrics.memory}%` }} />
                  </div>
                </div>

                <div className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-xl border p-4 shadow-xl`}>
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-xs text-slate-500">{isRTL ? 'القرص' : 'Disk'}</p>
                      <p className="text-2xl font-bold">{systemMetrics.disk.toFixed(0)}%</p>
                    </div>
                    <HardDrive className="w-8 h-8 text-amber-500" />
                  </div>
                  <div className="mt-3 h-2 rounded-full bg-slate-700">
                    <div className="h-full rounded-full bg-amber-500" style={{ width: `${systemMetrics.disk}%` }} />
                  </div>
                </div>

                <div className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-xl border p-4 shadow-xl`}>
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-xs text-slate-500">{isRTL ? 'الشبكة' : 'Network'}</p>
                      <p className="text-2xl font-bold">{systemMetrics.network.toFixed(0)}%</p>
                    </div>
                    <Globe className="w-8 h-8 text-blue-500" />
                  </div>
                  <div className="mt-3 h-2 rounded-full bg-slate-700">
                    <div className="h-full rounded-full bg-blue-500" style={{ width: `${systemMetrics.network}%` }} />
                  </div>
                </div>
              </div>

              {/* Activity Log */}
              <div className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-2xl border p-6 shadow-xl`}>
                <h3 className="text-lg font-bold mb-4">{isRTL ? '📝 سجل النشاط' : '📝 Activity Log'}</h3>
                <div className="space-y-2 max-h-96 overflow-auto font-mono text-sm">
                  {activityLog.map(log => (
                    <div key={log.id} className="flex items-start gap-3 p-2 rounded hover:bg-slate-800/50">
                      <span className="text-slate-500 text-xs">{log.timestamp.toLocaleTimeString()}</span>
                      <div className={`w-2 h-2 mt-1.5 rounded-full ${log.level === 'error' ? 'bg-red-500' : log.level === 'success' ? 'bg-emerald-500' : log.level === 'warning' ? 'bg-amber-500' : 'bg-blue-500'}`} />
                      <span className={log.level === 'error' ? 'text-red-400' : log.level === 'success' ? 'text-emerald-400' : 'text-slate-300'}>{log.message}</span>
                    </div>
                  ))}
                  {activityLog.length === 0 && (
                    <p className="text-center text-slate-500 py-8">{isRTL ? 'لا يوجد نشاط بعد' : 'No activity yet'}</p>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </main>

      {/* Settings Modal */}
      {showSettings && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50" onClick={() => setShowSettings(false)}>
          <div className={`${theme === 'dark' ? 'bg-slate-900 border-slate-800' : 'bg-white border-slate-200'} rounded-2xl w-[500px] max-h-[80vh] overflow-auto border shadow-2xl p-6`} onClick={e => e.stopPropagation()}>
            <h2 className="text-xl font-bold mb-4">{isRTL ? '⚙️ الإعدادات' : '⚙️ Settings'}</h2>
            <button onClick={() => setShowSettings(false)} className="absolute top-4 right-4 p-2 hover:bg-slate-800 rounded-lg">
              <XCircle className="w-5 h-5" />
            </button>
            
            <div className="space-y-4">
              <div>
                <label className="text-sm text-slate-500 block mb-1">{isRTL ? 'مفتاح API' : 'API Key'}</label>
                <input type="password" placeholder="sk-..." className={`w-full px-4 py-2 rounded-lg ${theme === 'dark' ? 'bg-slate-800 border-slate-700' : 'bg-slate-100 border-slate-200'} border`} />
              </div>
              
              <div className="flex gap-3 mt-6">
                <button onClick={() => setTheme('dark')} className={`flex-1 p-4 rounded-xl border ${theme === 'dark' ? 'border-indigo-500 bg-indigo-600/20' : 'border-slate-700'}`}>
                  <Moon className="w-5 h-5 mx-auto mb-2" />
                  <span className="text-sm">{isRTL ? 'داكن' : 'Dark'}</span>
                </button>
                <button onClick={() => setTheme('light')} className={`flex-1 p-4 rounded-xl border ${theme === 'light' ? 'border-indigo-500 bg-indigo-600/20' : 'border-slate-200'}`}>
                  <Sun className="w-5 h-5 mx-auto mb-2" />
                  <span className="text-sm">{isRTL ? 'فاتح' : 'Light'}</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

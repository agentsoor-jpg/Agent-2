<script>
  import { onMount, onDestroy } from 'svelte';
  import {
    serverStatus, messages, agentStates, isSending, sseConnected,
    fetchInitialData, dispatchWorkflow, fetchAgentStatus, checkServerStatus
  } from '$lib/api';

  let prompt = '';
  let activeView = 'chat';
  let isLoading = true;
  let scrollContainer;

  const views = [
    { id: 'chat', label: 'Conversation', icon: 'M8 12h8M8 8h8M8 16h5' },
    { id: 'agents', label: 'Agents', icon: 'M12 2a10 10 0 100 20 10 10 0 000-20z' },
    { id: 'monitor', label: 'Monitor', icon: 'M3 12h4l3-9 4 18 3-9h4' },
  ];

  onMount(async () => {
    isLoading = false;
    await fetchInitialData();
    // Poll agent status every 10s
    const statusInterval = setInterval(async () => {
      serverStatus.set(await checkServerStatus());
      if ($serverStatus) await fetchAgentStatus();
    }, 10000);
    return () => clearInterval(statusInterval);
  });

  onDestroy(() => {
    import('$lib/api').then(({ disconnectSSE }) => disconnectSSE());
  });

  async function handleSubmit() {
    if (!prompt.trim() || $isSending) return;
    const userPrompt = prompt.trim();
    messages.update(m => [...m, { type: 'user', text: userPrompt, timestamp: Date.now() }]);
    prompt = '';
    try {
      await dispatchWorkflow(userPrompt);
    } catch (e) {
      messages.update(m => [...m, { type: 'error', text: 'Failed to dispatch: ' + e.message, timestamp: Date.now() }]);
    }
  }

  function handleKeydown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  }

  $: if ($messages.length > 0 && scrollContainer) {
    setTimeout(() => scrollContainer.scrollTop = scrollContainer.scrollHeight, 50);
  }

  const agentColors = {
    openhands: '#3b82f6',
    aider: '#10b981',
    bolt: '#f59e0b',
    replit: '#ef4444',
  };

  const agentLabels = {
    openhands: 'OpenHands',
    aider: 'Aider',
    bolt: 'Bolt',
    replit: 'Replit',
  };
</script>

<div class="flex h-screen bg-slate-950 text-slate-100 overflow-hidden">
  <!-- Sidebar -->
  <aside class="w-64 flex-shrink-0 bg-slate-900 border-r border-slate-800 flex flex-col">
    <div class="px-5 py-4 border-b border-slate-800">
      <div class="flex items-center gap-3">
        <div class="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center font-bold text-white text-lg">A</div>
        <div>
          <div class="font-semibold text-sm">AI Engineering OS</div>
          <div class="text-xs text-slate-500">v7.1.0</div>
        </div>
      </div>
    </div>

    <nav class="flex-1 p-3 space-y-1">
      {#each views as view}
        <button
          class="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors {activeView === view.id ? 'bg-blue-600/20 text-blue-400' : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'}"
          on:click={() => activeView = view.id}
        >
          <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d={view.icon} />
          </svg>
          {view.label}
        </button>
      {/each}
    </nav>

    <!-- Server status -->
    <div class="p-3 border-t border-slate-800">
      <div class="flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-800/50">
        <div class="w-2 h-2 rounded-full {$serverStatus ? 'bg-green-500' : 'bg-red-500'} transition-colors"></div>
        <span class="text-xs text-slate-400">{$serverStatus ? 'Server Online' : 'Server Offline'}</span>
      </div>
      <div class="flex items-center gap-2 px-3 py-2 mt-1">
        <div class="w-2 h-2 rounded-full {$sseConnected ? 'bg-green-500' : 'bg-slate-600'} transition-colors"></div>
        <span class="text-xs text-slate-500">{$sseConnected ? 'SSE Connected' : 'SSE Disconnected'}</span>
      </div>
    </div>
  </aside>

  <!-- Main content -->
  <main class="flex-1 flex flex-col overflow-hidden">
    {#if activeView === 'chat'}
      <!-- Chat view -->
      <div class="flex-1 flex flex-col overflow-hidden">
        <!-- Messages -->
        <div bind:this={scrollContainer} class="flex-1 overflow-y-auto px-6 py-4 space-y-4">
          {#if $messages.length === 0}
            <div class="flex flex-col items-center justify-center h-full text-center">
              <div class="w-16 h-16 rounded-2xl bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center mb-4">
                <svg class="w-8 h-8 text-white" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M9.75 3.104v4.5m4.5 0v-4.5M4.5 10.5h15M5.25 14.25h13.5M5.25 18h13.5M3 7.5h18M3 21h18" />
                </svg>
              </div>
              <h2 class="text-xl font-semibold text-slate-300 mb-2">AI Engineering OS</h2>
              <p class="text-sm text-slate-500 max-w-md">Multi-agent orchestration for software engineering. Describe what you want to build and the system will coordinate OpenHands, Aider, Bolt, and Replit agents.</p>
            </div>
          {:else}
            {#each $messages as msg}
              <div class="flex gap-3 {msg.type === 'user' ? 'justify-end' : ''}">
                {#if msg.type !== 'user'}
                  <div class="w-8 h-8 rounded-lg flex-shrink-0 flex items-center justify-center text-xs font-bold text-white" style="background: {agentColors[msg.agent] || '#6366f1'}">
                    {msg.agent ? agentLabels[msg.agent]?.[0] || 'S' : 'S'}
                  </div>
                {/if}
                <div class="max-w-[70%] rounded-xl px-4 py-3 {msg.type === 'user' ? 'bg-blue-600 text-white' : msg.type === 'error' ? 'bg-red-900/40 border border-red-800 text-red-200' : msg.type === 'success' ? 'bg-green-900/30 border border-green-800 text-green-200' : 'bg-slate-800 text-slate-200'}">
                  <div class="text-sm">{msg.text}</div>
                  {#if msg.summary}
                    <div class="text-xs mt-1 opacity-70">{msg.summary}</div>
                  {/if}
                </div>
                {#if msg.type === 'user'}
                  <div class="w-8 h-8 rounded-lg flex-shrink-0 flex items-center justify-center bg-slate-700 text-xs font-bold text-white">U</div>
                {/if}
              </div>
            {/each}
          {/if}
        </div>

        <!-- Input -->
        <div class="px-6 py-4 border-t border-slate-800 bg-slate-900/50">
          <div class="flex gap-3 items-end">
            <textarea
              bind:value={prompt}
              on:keydown={handleKeydown}
              placeholder="Describe what you want to build..."
              rows="1"
              class="flex-1 px-4 py-3 rounded-xl bg-slate-800 border border-slate-700 text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500 resize-none transition-colors"
              style="min-height: 48px; max-height: 200px;"
            ></textarea>
            <button
              on:click={handleSubmit}
              disabled={!prompt.trim() || $isSending}
              class="px-5 py-3 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-40 disabled:cursor-not-allowed text-white font-medium transition-colors flex items-center gap-2"
            >
              {#if $isSending}
                <svg class="animate-spin w-5 h-5" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
                </svg>
              {:else}
                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                </svg>
              {/if}
            </button>
          </div>
        </div>
      </div>
    {:else if activeView === 'agents'}
      <!-- Agents view -->
      <div class="flex-1 overflow-y-auto p-6">
        <h2 class="text-lg font-semibold mb-4">Agent Status</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          {#each Object.entries(agentLabels) as [id, label]}
            <div class="p-5 rounded-xl bg-slate-900 border border-slate-800">
              <div class="flex items-center justify-between mb-3">
                <div class="flex items-center gap-3">
                  <div class="w-10 h-10 rounded-lg flex items-center justify-center font-bold text-white" style="background: {agentColors[id]}">
                    {label[0]}
                  </div>
                  <div>
                    <div class="font-medium">{label}</div>
                    <div class="text-xs text-slate-500">{$agentStates[id]?.status || 'unknown'}</div>
                  </div>
                </div>
                <div class="w-2.5 h-2.5 rounded-full {$agentStates[id]?.offline ? 'bg-slate-600' : 'bg-green-500'}"></div>
              </div>
              <div class="text-xs text-slate-500 space-y-1">
                <div>Endpoint: {$agentStates[id]?.endpoint || 'Not configured'}</div>
                <div>Capabilities: {$agentStates[id]?.capabilities?.join(', ') || 'N/A'}</div>
              </div>
            </div>
          {/each}
        </div>
      </div>
    {:else if activeView === 'monitor'}
      <!-- Monitor view -->
      <div class="flex-1 overflow-y-auto p-6">
        <h2 class="text-lg font-semibold mb-4">System Monitor</h2>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div class="p-5 rounded-xl bg-slate-900 border border-slate-800">
            <div class="text-sm text-slate-500 mb-1">Server Status</div>
            <div class="text-2xl font-bold {$serverStatus ? 'text-green-400' : 'text-red-400'}">
              {$serverStatus ? 'Online' : 'Offline'}
            </div>
          </div>
          <div class="p-5 rounded-xl bg-slate-900 border border-slate-800">
            <div class="text-sm text-slate-500 mb-1">SSE Connection</div>
            <div class="text-2xl font-bold {$sseConnected ? 'text-green-400' : 'text-slate-500'}">
              {$sseConnected ? 'Active' : 'Inactive'}
            </div>
          </div>
          <div class="p-5 rounded-xl bg-slate-900 border border-slate-800">
            <div class="text-sm text-slate-500 mb-1">Messages</div>
            <div class="text-2xl font-bold text-blue-400">{$messages.length}</div>
          </div>
        </div>

        <h3 class="text-md font-semibold mt-6 mb-3 text-slate-400">Recent Events</h3>
        <div class="space-y-2">
          {#each $messages.slice(-20).reverse() as msg}
            <div class="flex items-center gap-3 px-4 py-2 rounded-lg bg-slate-900 border border-slate-800 text-sm">
              <div class="w-2 h-2 rounded-full flex-shrink-0 {msg.type === 'error' ? 'bg-red-500' : msg.type === 'success' ? 'bg-green-500' : msg.type === 'user' ? 'bg-blue-500' : 'bg-slate-500'}"></div>
              <span class="text-slate-300 flex-1">{msg.text}</span>
              {#if msg.agent}
                <span class="text-xs text-slate-500">{agentLabels[msg.agent] || msg.agent}</span>
              {/if}
            </div>
          {/each}
        </div>
      </div>
    {/if}
  </main>
</div>

<script>
  import { onMount } from 'svelte';
  import { serverStatus, fetchInitialData } from '$lib/api';

  let activeTab = 'chat';
  let isLoading = true;
  let chatMessage = '';

  onMount(async () => {
    await fetchInitialData();
    isLoading = false;
  });

  const tabs = [
    { id: 'chat', icon: '1', label: 'Dمحادثة' },
    { id: 'files', icon: '2', label: 'الملفات' },
    { id: 'editor', icon: '3', label: 'المحرر' },
    { id: 'terminal', icon: '4', label: 'الطرفية' },
    { id: 'monitor', icon: '5', label: 'المراقبة' }
  ];
</script>

<div class="flex flex-col h-screen bg-slate-900 text-white">
  <header class="flex items-center justify-between px-4 py-3 bg-slate-800 border-b border-slate-700">
    <div class="flex items-center gap-2">
      <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center">R</div>
      <span class="font-bold">Agent OS</span>
    </div>
    <div class="flex items-center gap-2">
      <div class="w-2 h-2 rounded-full {$serverStatus ? 'bg-green-500' : 'bg-red-500'}"></div>
    </div>
  </header>

  <main class="flex-1 overflow-hidden">
    {#if isLoading}
      <div class="flex items-center justify-center h-full">
        <div class="animate-spin w-8 h-8 border-2 border-indigo-500 border-t-transparent rounded-full"></div>
      </div>
    {:else if activeTab === 'chat'}
      <div class="h-full flex flex-col p-4">
        <div class="flex-1 text-center text-slate-500 py-8">Dمرحباً! كيف يمكنني مساعدتك؟</div>
        <div class="flex gap-2 mt-4">
          <input type="text" bind:value={chatMessage} placeholder="اكتب رسالتك..." class="flex-1 px-4 py-3 rounded-xl bg-slate-800 border border-slate-600" />
          <button class="px-6 py-3 rounded-xl bg-indigo-600">Dارسال</button>
        </div>
      </div>
    {:else if activeTab === 'monitor'}
      <div class="p-4">
        <h2 class="text-lg font-bold mb-4">Dالمراقبة</h2>
        <div class="grid grid-cols-2 gap-4">
          <div class="p-4 rounded-xl bg-slate-800">
            <div class="text-sm text-slate-400">Dالمعالج</div>
            <div class="text-2xl font-bold">45%</div>
          </div>
          <div class="p-4 rounded-xl bg-slate-800">
            <div class="text-sm text-slate-400">Dالذاكرة</div>
            <div class="text-2xl font-bold">62%</div>
          </div>
        </div>
      </div>
    {:else}
      <div class="p-4 text-center text-slate-500">Dقريباً...</div>
    {/if}
  </main>

  <nav class="flex justify-around py-3 bg-slate-800 border-t border-slate-700">
    {#each tabs as tab}
      <button class="flex flex-col items-center gap-1 px-3 py-1 {activeTab === tab.id ? 'text-indigo-400' : 'text-slate-400'}" on:click={() => activeTab = tab.id}>
        <span>{tab.label}</span>
      </button>
    {/each}
  </nav>
</div>

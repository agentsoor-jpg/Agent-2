/**
 * Socket handlers - simplified for polling-based backend
 */
import { agentState, isSending, tokenUsage, messages } from './api';
import { get } from 'svelte/store';

let pollInterval = null;

export function initializeSockets() {
  // Start polling for agent state
  pollInterval = setInterval(async () => {
    try {
      const { fetchAgentState } = await import('./api');
      const state = await fetchAgentState();
      if (state) {
        agentState.set(state);
        if (state.messages) {
          messages.set(state.messages);
        }
        if (state.completed) {
          isSending.set(false);
        }
        if (state.token_usage) {
          tokenUsage.set(state.token_usage);
        }
      }
    } catch (e) {
      console.log('Polling error:', e);
    }
  }, 3000);
}

export function destroySockets() {
  if (pollInterval) {
    clearInterval(pollInterval);
    pollInterval = null;
  }
}

export function emitMessage(channel, message) {
  console.log('Emit:', channel, message);
}

export function socketListener(channel, callback) {
  console.log('Listen:', channel);
}

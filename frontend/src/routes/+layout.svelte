<script>
  import { Toaster } from 'svelte-sonner';
</script>
<Toaster />
<slot />
<style>
  :global(body) { margin: 0; padding: 0; background: #0f172a; color: white; }
</style>
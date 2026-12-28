<script lang="ts">
  import { onMount } from 'svelte'
  import { app, api, loadResearch, message, type Screen } from './lib.svelte'
  import Seg from './Seg.svelte'
  import Scan from './Scan.svelte'
  import Lab from './Lab.svelte'
  import Results from './Results.svelte'
  import Labels from './Labels.svelte'
  import Present from './Present.svelte'
  import Presentation from '@lucide/svelte/icons/presentation'
  import MessageCircleQuestion from '@lucide/svelte/icons/message-circle-question-mark'
  const screens: [Screen, string][] = [['scan', 'Map'], ['train', 'Lab'], ['results', 'Results'], ['labels', 'Labels']]
  onMount(async () => {
    try { app.presets = (await api<{ presets: typeof app.presets }>('start')).presets; await loadResearch() }
    catch (e) { app.error = message(e) }
  })
</script>
<div class="shell">
  <main>
    <div class={['screen', { off: app.screen !== 'scan' }]}><Scan /></div>
    {#if app.screen !== 'scan'}<div class="screen page">{#if app.screen === 'train'}<Lab />{:else if app.screen === 'results'}<Results />{:else}<Labels />{/if}</div>{/if}
    <header>
      <span class="brand panel"><svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">{#each [0, 1, 2, 3, 4, 5, 6, 7, 8] as i}<rect x={1 + (i % 3) * 7} y={1 + Math.floor(i / 3) * 7} width="6" height="6" rx="1.4" fill={i === 4 || i === 5 || i === 8 ? '#ffb21a' : '#24486a'} />{/each}</svg>SolarScope</span>
      <nav class="panel"><Seg bare label="Screens" items={screens} bind:value={app.screen} /></nav>
      <span class="tools panel"><button class="btn bare" onclick={() => app.qa = !app.qa} aria-expanded={app.qa}><MessageCircleQuestion size={17} />Q&A</button><button class={['btn', app.tour < 0 ? 'go' : '']} onclick={() => app.tour = app.tour < 0 ? 0 : -1}><Presentation size={17} />{app.tour < 0 ? 'Present' : 'End'}</button></span>
    </header>
  </main>
  <Present />
</div>
<style>
  .shell { height: 100%; display: grid; grid-template-rows: minmax(0, 1fr) auto } main { position: relative; min-height: 0; overflow: hidden }
  .screen { position: absolute; inset: 0 } .off { visibility: hidden } .page { background: var(--paper); animation: page .35s var(--ease) } @keyframes page { from { opacity: 0; transform: translateY(8px) } }
  header { position: absolute; z-index: 4; top: 16px; left: 16px; right: 16px; display: grid; grid-template-columns: 1fr auto 1fr; align-items: start; pointer-events: none } header > * { pointer-events: auto }
  .panel { border-radius: 13px } .brand { justify-self: start; height: 42px; display: flex; align-items: center; gap: 10px; padding: 0 16px 0 11px; font-size: 16px; font-weight: 650; letter-spacing: -.02em } .tools { justify-self: end; display: flex; gap: 3px; padding: 3px }
</style>

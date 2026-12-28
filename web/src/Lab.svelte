<script lang="ts">
  import { app } from './lib.svelte'
  import Seg from './Seg.svelte'
  import Train from './Train.svelte'
  import Cluster from './Cluster.svelte'
  import Climb from './Climb.svelte'
</script>
<div class="lab"><div class="pick"><Seg label="Experiment" bind:value={app.lesson} items={[['classify', 'Classify'], ['cluster', 'Cluster'], ['search', 'Search']]} /></div>
  {#key app.lesson}{#if app.lesson === 'classify'}<Train />{:else if app.lesson === 'cluster'}<Cluster />{:else}<Climb />{/if}{/key}</div>
<style>
  .lab { height: 100%; padding: 74px 16px 16px } .pick { position: absolute; z-index: 2; right: 28px; top: 86px; width: 324px }
  .lab :global(.work) { height: 100%; display: grid; grid-template-columns: minmax(0, 1fr) 348px; gap: 16px } .lab :global(.stage) { padding: 26px 30px; overflow-y: auto; display: flex; flex-direction: column; gap: 24px } .lab :global(.ctl) { padding: 70px 20px 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 20px }
  .lab :global(.opts) { display: grid; grid-template-columns: 1fr 1fr; gap: 5px } .lab :global(.opts.one) { grid-template-columns: 1fr } .lab :global(.opts button) { padding: 8px 11px; border-radius: 9px; background: var(--hover); font-weight: 550; font-size: 13px; transition: background .2s, color .2s } .lab :global(.opts button:hover) { background: #e5ecf1 } .lab :global(.opts .on) { background: var(--ink) !important; color: #fff }
</style>

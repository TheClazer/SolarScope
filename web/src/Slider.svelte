<script lang="ts">
  let { label, value = $bindable(), min, max, step = 1, show = String, onchange, bins }: { label: string; value: number; min: number; max: number; step?: number; show?: (v: number) => string; onchange?: (v: number) => void; bins?: number[] } = $props()
  const f = $derived((value - min) / (max - min)), top = $derived(bins ? Math.max(...bins, 1) : 1)
</script>
<label><span class="row"><span>{label}</span><b class="push">{show(value)}</b></span>
  {#if bins}<span class="bins" aria-hidden="true">{#each bins as b, i}<i class={{ on: (i + .5) / bins.length >= f }} style:height={`${b ? 6 + Math.sqrt(b / top) * 94 : 0}%`}></i>{/each}</span>{/if}
  <input type="range" {min} {max} {step} bind:value style:--f={f} aria-label={label} onchange={() => onchange?.(value)} /></label>
<style>
  label { display: grid; gap: 4px } b { font-weight: 600 }
  .bins { display: flex; align-items: flex-end; gap: 2px; height: 52px; margin: 6px 8px -8px } .bins i { flex: 1; background: #d8c6c1; border-radius: 2px 2px 0 0; transition: background .2s } .bins .on { background: var(--sun) }
  input { appearance: none; width: 100%; height: 22px; margin: 0; background: none; cursor: pointer; --x: calc(8px + var(--f) * (100% - 16px)) }
  input::-webkit-slider-runnable-track { height: 4px; border-radius: 2px; background: linear-gradient(90deg, var(--ink) var(--x), #d6dfe6 var(--x)) }
  input::-webkit-slider-thumb { appearance: none; width: 16px; height: 16px; margin-top: -6px; border-radius: 50%; background: #fff; border: 4.5px solid var(--ink); transition: transform .15s var(--ease) } input:hover::-webkit-slider-thumb { transform: scale(1.18) } input:active::-webkit-slider-thumb { transform: scale(1.3) }
</style>

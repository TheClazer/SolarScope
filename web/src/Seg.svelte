<!-- Switch with a thumb that slides to the chosen option. -->
<script lang="ts" generics="T extends string">
  let { items, value = $bindable(), label, onchange, bare = false }: { items: readonly (readonly [T, string])[]; value: T; label: string; onchange?: (v: T) => void; bare?: boolean } = $props()
  let els = $state<HTMLButtonElement[]>([]), box = $state(0)
  const i = $derived(items.findIndex(t => t[0] === value))
  const at = $derived.by(() => { void box; const e = els[i]; return e ? [e.offsetLeft, e.offsetWidth] : [0, 0] })
</script>
<div class={['seg', { bare }]} role="group" aria-label={label} bind:clientWidth={box}>
  <i style:transform={`translateX(${at[0]}px)`} style:width={`${at[1]}px`}></i>
  {#each items as [id, name], k (id)}<button bind:this={els[k]} aria-pressed={id === value} onclick={() => { value = id; onchange?.(id) }}>{name}</button>{/each}
</div>
<style>
  .seg { position: relative; display: flex; padding: 3px; border-radius: 11px; background: var(--hover) } .bare { background: none; padding: 4px }
  i { position: absolute; left: 0; top: 3px; bottom: 3px; border-radius: 8px; background: #fff; box-shadow: 0 1px 3px #0f223326; transition: transform .32s var(--ease), width .32s var(--ease) } .bare i { top: 4px; bottom: 4px; background: var(--ink); box-shadow: none }
  button { position: relative; flex: 1 0 auto; height: 32px; padding: 0 13px; text-align: center; font-weight: 550; color: var(--mute); border-radius: 8px; transition: color .2s; white-space: nowrap } button:hover { color: var(--ink) } button[aria-pressed=true] { color: var(--ink) } .bare button[aria-pressed=true] { color: #fff } .bare button { height: 34px; padding: 0 15px }
</style>

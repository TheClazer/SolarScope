<!-- The top levels of the trained tree. Line width = pixels passing through, colour = share that is panel. -->
<script lang="ts">
  import { type TNode, fmt, n0, pct } from './lib.svelte'
  let { root }: { root: TNode } = $props()
  let w = $state(700)
  type P = { id: string; x: number; y: number; n: TNode; px: number; py: number; yes: boolean; d: number; k: number }
  const H = 92
  const flat = $derived.by(() => {
    const out: P[] = []; let leaf = 0
    const count = (n: TNode): number => n.yes ? count(n.yes) + count(n.no!) : 1
    const slot = w / count(root)
    const walk = (n: TNode, d: number, id: string, yes: boolean): P => {
      const me: P = { id, n, d, yes, k: count(n), x: 0, y: 24 + d * H, px: 0, py: 0 }; out.push(me)
      if (n.yes) { const a = walk(n.yes, d + 1, id + 'y', true), b = walk(n.no!, d + 1, id + 'n', false); me.x = (a.x + b.x) / 2; for (const c of [a, b]) { c.px = me.x; c.py = me.y } }
      else me.x = (leaf++ + .5) * slot
      return me
    }
    walk(root, 0, 'r', true); return out
  })
  const slot = $derived(w / flat.filter(p => !p.n.yes).length), deep = $derived(Math.max(...flat.map(p => p.d)))
  const col = (p: number) => `color-mix(in oklab, #ffb21a ${Math.round(p * 100)}%, #24486a)`
</script>
<div bind:clientWidth={w} style:height={`${deep * H + 62}px`}>
  <svg width={w} height={deep * H + 62}>{#each flat.filter(p => p.d) as p (p.id)}<path d={`M${p.px} ${p.py + 14} C ${p.px} ${p.py + 56}, ${p.x} ${p.y - 56}, ${p.x} ${p.y - 12}`} fill="none" stroke={col(p.n.p)} stroke-opacity=".55" stroke-width={1.5 + 15 * Math.sqrt(p.n.n / root.n)} />{/each}</svg>
  {#each flat as p (p.id)}<span class={{ leaf: !p.n.test }} style:left={`${p.x}px`} style:top={`${p.y}px`} style:--d={`${p.d * 90}ms`} title={`${p.n.test ? `${p.n.test} ≤ ${fmt(p.n.cut!)}. ` : ''}${n0(p.n.n)} pixels, ${pct(p.n.p)} panel`}>{#if p.n.test}{#if p.k * slot > p.n.test.length * 6.7 + 22}{p.n.test}{#if p.k * slot > p.n.test.length * 6.7 + 66}<small>≤ {fmt(p.n.cut!)}</small>{/if}{:else}<i style:background={col(p.n.p)}></i>{/if}{:else}<i style:background={col(p.n.p)}></i>{#if slot > 38}<small>{pct(p.n.p)}</small>{/if}{/if}</span>{/each}
</div>
<style>
  div { position: relative } span { position: absolute; translate: -50% -50%; white-space: nowrap; background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 4px 9px; font-weight: 550; font-size: 12.5px; box-shadow: 0 2px 6px #0f223314; animation: grow .4s var(--d) var(--ease) backwards; transition: left .45s var(--ease) }
  small { color: var(--mute); font-weight: 450; font-size: 11.5px; margin-left: 5px } .leaf, span:has(> i) { background: none; border: 0; box-shadow: none; padding: 0; display: grid; justify-items: center } .leaf small { margin: 2px 0 0 } i { width: 18px; height: 18px; border-radius: 5px }
  @keyframes grow { from { opacity: 0; transform: translateY(-14px) } }
</style>

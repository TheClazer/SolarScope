<script lang="ts">
  import { Tween } from 'svelte/motion'
  import { cubicOut } from 'svelte/easing'
  type S = { name: string; color: string; y: number[]; dash?: boolean }
  let { x, series, xLabel, mark = null, onpick, h = 300, max = 1, min = 0 }: { x: number[]; series: S[]; xLabel: string; mark?: number | null; onpick?: (x: number) => void; h?: number; max?: number; min?: number } = $props()
  let w = $state(600), hover = $state<number | null>(null)
  const L = 38, T = 12, B = 44, R = 116
  // svelte-ignore state_referenced_locally
  const t = new Tween(series.map(s => s.y), { duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 500, easing: cubicOut })
  $effect(() => { const y = series.map(s => s.y); const same = t.current.length === y.length && t.current[0]?.length === y[0]?.length; void t.set(y, same ? {} : { duration: 0 }) })
  const Y = $derived(t.current.length === series.length ? t.current : series.map(s => s.y))
  const px = (v: number) => L + (v - x[0]) / (x[x.length - 1] - x[0]) * (w - L - R), py = (v: number) => T + (1 - (v - min) / (max - min)) * (h - T - B)
  const ticks = $derived([0, .25, .5, .75, 1].map(g => min + g * (max - min)))
  const near = (e: MouseEvent) => { const m = e.clientX - (e.currentTarget as Element).getBoundingClientRect().left; return x.reduce((a, _, i) => Math.abs(px(x[i]) - m) < Math.abs(px(x[a]) - m) ? i : a, 0) }
  const at = $derived(hover ?? (mark === null ? null : Math.max(0, x.indexOf(mark))))
  const ends = $derived.by(() => { const e = Y.map((y, i) => ({ i, y: py(y[y.length - 1]) })).sort((a, b) => a.y - b.y); for (let k = 1; k < e.length; k++) e[k].y = Math.max(e[k].y, e[k - 1].y + 32); return e.sort((a, b) => a.i - b.i) })
</script>
<div bind:clientWidth={w}>
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
  <svg width={w} height={h} role="img" aria-label={`${series.map(s => s.name).join(', ')} against ${xLabel}`} onmousemove={e => hover = near(e)} onmouseleave={() => hover = null} onclick={e => onpick?.(x[near(e)])} style:cursor={onpick ? 'pointer' : 'default'}>
    {#each ticks as g}<line x1={L} x2={w - R} y1={py(g)} y2={py(g)} stroke="#e2e8ed" /><text x={L - 9} y={py(g) + 4} text-anchor="end">{+g.toFixed(2)}</text>{/each}
    {#each x as v, i}{#if x.length < 12 || v % 5 === 0 || i === 0}<text x={px(v)} y={h - B + 20} text-anchor="middle">{v}</text>{/if}{/each}
    <text x={(L + w - R) / 2} y={h - 3} text-anchor="middle">{xLabel}</text>
    {#if at !== null}<line x1={px(x[at])} x2={px(x[at])} y1={T} y2={h - B} stroke="#0f2233" stroke-opacity=".35" />{/if}
    {#each series as s, i}
      <polyline points={Y[i].map((v, j) => `${px(x[j])},${py(v)}`).join(' ')} fill="none" stroke={s.color} stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray={s.dash ? '2 6' : undefined} />
      {#if at !== null}<circle cx={px(x[at])} cy={py(Y[i][at])} r="5" fill="#fff" stroke={s.color} stroke-width="2.5" />{/if}
      <text class="n" x={w - R + 14} y={ends[i].y}>{s.name}</text><text class="v" x={w - R + 14} y={ends[i].y + 15} style:fill={s.color}>{(at === null ? Y[i][Y[i].length - 1] : Y[i][at]).toFixed(2)}</text>
    {/each}
  </svg>
</div>
<style>text { font-size: 12px; fill: var(--mute) } .n { fill: var(--ink); font-weight: 550 } .v { font-weight: 600 } svg { display: block }</style>

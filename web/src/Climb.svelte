<script lang="ts">
  import { app, api, message, still, type Searched } from './lib.svelte'
  import Seg from './Seg.svelte'
  import Slider from './Slider.svelte'
  import Num from './Num.svelte'
  import Shuffle from '@lucide/svelte/icons/shuffle'
  let r = $state.raw<Searched | null>(null), shown = $state(0), error = $state(''), w = $state(800), h = $state(440), run = 0
  const L = 40, T = 16, B = 46
  $effect(() => {
    const q = { ...app.hc }, mine = ++run
    let t = 0
    api<Searched>('search', q).then(d => {
      if (mine !== run) return
      r = d; error = ''; const n = Math.max(...d.paths.map(p => p.length)); shown = still ? n : 1
      t = window.setInterval(() => { if (shown >= n) clearInterval(t); else shown++ }, q.method === 'anneal' ? 40 : 90)
    }, e => { if (mine === run) error = message(e) })
    return () => { run++; clearInterval(t) }
  })
  const top = $derived(r ? Math.ceil(Math.max(...r.f) * 5) / 5 : 1), over = $derived(!!r && shown >= Math.max(...r.paths.map(p => p.length))), won = $derived(!!r && r.f[r.found] >= r.f[r.best] - 1e-9)
  const px = (i: number) => L + i / (r!.x.length - 1) * (w - L - 16), py = (v: number) => T + (1 - v / top) * (h - T - B)
  const pick = (e: MouseEvent) => { const b = (e.currentTarget as Element).getBoundingClientRect(); app.hc.start = Math.round(Math.min(.98, Math.max(.02, .02 + (e.clientX - b.left - L) / (w - L - 16) * .96)) * 100) / 100 }
  const rule = { hill: 'Move to the higher neighbour. Stop when neither is higher.', restart: 'Climb from six random points. Keep the highest peak.', anneal: 'Try random moves. Accept a worse one with probability e^(Δf/T), and let T cool.' }
</script>
<div class="work">
  <section class="panel stage">{#if error}<p class="err" role="alert">{error}</p>{/if}
    {#if r}
      <div class="head"><div><h1>{!over ? 'Searching' : won ? 'Global maximum' : 'Stuck on a local maximum'}</h1><p class="mute">x is the vote a pixel needs to count as panel. f(x) is the detector’s validation score.</p></div>
        <div class="fig push"><span class="mute">Found f(x)</span><b class={{ bad: over && !won }}><Num v={over ? r.f[r.found] : r.f[r.paths[0][Math.min(shown, r.paths[0].length) - 1]]} show={x => x.toFixed(3)} /></b></div><div class="fig"><span class="mute">Highest</span><b>{r.f[r.best].toFixed(3)}</b></div></div>
      <div class="plot" bind:clientWidth={w} bind:clientHeight={h}>
        <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
        <svg width={w} height={h} role="img" aria-label="Score against threshold, with the search path" onclick={pick}>
          <defs><linearGradient id="hill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#bcd3e6" /><stop offset="1" stop-color="#edf3f8" /></linearGradient></defs>
          {#each [0, .25, .5, .75, 1] as g}<line x1={L} x2={w - 16} y1={py(g * top)} y2={py(g * top)} stroke="#e2e8ed" /><text x={L - 9} y={py(g * top) + 4} text-anchor="end">{+(g * top).toFixed(2)}</text>{/each}
          {#each r.x as x, i}{#if Math.round(x * 100) % 10 === 0}<text x={px(i)} y={h - B + 21} text-anchor="middle">{x.toFixed(1)}</text>{/if}{/each}<text x={(w + L) / 2} y={h - 4} text-anchor="middle">x</text>
          <polygon points={`${px(0)},${py(0)} ${r.f.map((v, i) => `${px(i)},${py(v)}`).join(' ')} ${px(r.f.length - 1)},${py(0)}`} fill="url(#hill)" /><polyline points={r.f.map((v, i) => `${px(i)},${py(v)}`).join(' ')} fill="none" stroke="#1d5c94" stroke-width="2.5" stroke-linejoin="round" />
          <line x1={px(r.best)} x2={px(r.best)} y1={py(r.f[r.best]) - 12} y2={py(0)} stroke="#0f2233" stroke-dasharray="2 5" />
          {#each r.paths as p}{#each p.slice(0, shown) as i, k}{const end = $derived(k === Math.min(shown, p.length) - 1)}<circle cx={px(i)} cy={py(r.f[i])} r={end ? 10 : 4} fill={end ? '#ffb21a' : '#fff'} stroke="#0f2233" stroke-width={end ? 3 : 1.8} />{/each}{/each}
        </svg></div>
      <p class="small mute">Click the chart to start somewhere else. Scores come from {r.photos} Bengaluru validation photos.</p>
    {/if}</section>
  <aside class="panel ctl">
    <div class="opts one">{#each [['hill', 'Hill climbing'], ['restart', 'Random restarts'], ['anneal', 'Simulated annealing']] as [k, n]}<button class={{ on: app.hc.method === k }} aria-pressed={app.hc.method === k} onclick={() => app.hc.method = k as typeof app.hc.method}>{n}</button>{/each}</div>
    <p class="mute">{rule[app.hc.method]}</p>
    {#if app.hc.method !== 'restart'}<Slider label="Start at x" min={.02} max={.98} step={.01} bind:value={app.hc.start} show={v => v.toFixed(2)} />{/if}
    <Slider label="Step" min={1} max={10} bind:value={app.hc.step} show={v => (v / 100).toFixed(2)} />
    {#if r && over}<dl><dt>Stopped at x</dt><dd>{r.x[r.found].toFixed(2)}</dd><dt>Points visited</dt><dd>{r.looked} of {r.x.length}</dd></dl>{/if}
    {#if app.hc.method !== 'hill'}<button class="btn" onclick={() => app.hc.seed++}><Shuffle size={16} />Run again</button>{/if}
  </aside>
</div>
<style>
  .head { display: flex; gap: 30px; align-items: flex-end } .fig { display: grid; text-align: right; white-space: nowrap } .fig b { font-size: 34px; line-height: 1.1; font-weight: 600; letter-spacing: -.015em } .bad { color: var(--clay) }
  .plot { flex: 1; min-height: 260px; overflow: hidden } svg { display: block; cursor: pointer } text { font-size: 12px; fill: var(--mute) } circle { transition: r .15s }
  dl { margin: 0; display: grid; grid-template-columns: 1fr auto; row-gap: 5px } dt { color: var(--mute) } dd { margin: 0; font-weight: 600; text-align: right }
</style>

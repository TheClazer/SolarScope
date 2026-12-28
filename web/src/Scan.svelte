<script lang="ts">
  import { fade, fly } from 'svelte/transition'
  import { cubicOut } from 'svelte/easing'
  import { app, scanPlace, change, loadYears, pct, n0, fmt, when, still, type Why } from './lib.svelte'
  import Map from './Map.svelte'
  import Module from './Module.svelte'
  import Slider from './Slider.svelte'
  import Num from './Num.svelte'
  import Search from '@lucide/svelte/icons/search'
  import ArrowLeft from '@lucide/svelte/icons/arrow-left'
  import Plus from '@lucide/svelte/icons/plus'
  import Minus from '@lucide/svelte/icons/minus'
  import Maximize from '@lucide/svelte/icons/maximize'
  import Layers from '@lucide/svelte/icons/layers'
  import History from '@lucide/svelte/icons/history'
  import Play from '@lucide/svelte/icons/play'
  import Pause from '@lucide/svelte/icons/pause'
  import X from '@lucide/svelte/icons/x'
  import Download from '@lucide/svelte/icons/download'
  import MapPin from '@lucide/svelte/icons/map-pin'
  let text = $state(''), open = $state(false), layers = $state(false), map = $state<ReturnType<typeof Map>>(), playing = $state(false), cut = $state(.3), field = $state<HTMLInputElement>()
  const s = $derived(app.scan), p = $derived(app.pixel), a = $derived(s?.arrays.find(a => a.id === app.picked) ?? null)
  const sum = (k: 'area' | 'kw' | 'units') => s?.arrays.reduce((t, a) => t + a[k], 0) ?? 0
  const right = $derived(app.research?.shape.rvce?.test_whole)
  const bins = $derived.by(() => { const b = Array(18).fill(0); s?.votes.forEach(v => b[Math.min(17, Math.floor((v - .05) / .85 * 18))]++); return b as number[] })
  $effect(() => { if (s) { cut = s.cut; text = s.name } })
  const stages = $derived(s ? [['Photo', `${(s.pixels / 1e6).toFixed(1)}M pixels`], ['Votes', '30 trees'], ['Shapes', `${s.proposed} blobs`], ['Arrays', `${s.arrays.length} kept`]] : [])
  const go = (q: Parameters<typeof scanPlace>[0]) => { open = false; field?.blur(); playing = false; scanPlace(q) }
  const slide = { y: 10, duration: still ? 0 : 260, easing: cubicOut }
  async function play() {
    if (playing) { playing = false; return }
    playing = true
    if (app.frames && app.frame === app.frames.length - 1) app.frame = 0
    while (playing && app.frames) { await new Promise(r => setTimeout(r, 1000)); if (!playing || !app.frames || app.frame >= app.frames.length - 1) break; app.frame++ }
    playing = false
  }
  const thumb = (i: number) => { const [x0, y0, x1, y1] = a!.bbox, w = Math.max(x1 - x0, y1 - y0) * 1.6 + 30; return `/api/scan/${s!.key}/thumb/${i}?x=${Math.round((x0 + x1 - w) / 2)}&y=${Math.round((y0 + y1 - w) / 2)}&w=${Math.round(w)}` }
  function save(name: string, type: string, body: string) { const l = document.createElement('a'); l.href = URL.createObjectURL(new Blob([body], { type })); l.download = name; l.click(); setTimeout(() => URL.revokeObjectURL(l.href), 5000) }
  const csv = () => save('solarscope_arrays.csv', 'text/csv', ['array,area_m2,estimated_kw,estimated_units_per_year,facing,shape_vote', ...s!.arrays.map((a, i) => [i + 1, a.area.toFixed(1), a.kw.toFixed(1), Math.round(a.units), a.facing?.name ?? '', a.vote.toFixed(2)].join(','))].join('\n'))
  function geojson() {
    const [tl, , br] = s!.corners, g = ([x, y]: number[]) => [tl[0] + x / s!.size * (br[0] - tl[0]), tl[1] + y / s!.size * (br[1] - tl[1])]
    save('solarscope_arrays.geojson', 'application/geo+json', JSON.stringify({ type: 'FeatureCollection', features: s!.arrays.map(a => ({ type: 'Feature', properties: { area_m2: a.area, estimated_kw: a.kw, facing: a.facing?.name ?? null, shape_vote: a.vote }, geometry: { type: 'MultiPolygon', coordinates: a.rings.map(r => [r.map(g)]) } })) }))
  }
  function key(e: KeyboardEvent) {
    if (app.screen !== 'scan' || e.target instanceof HTMLInputElement) return
    if (e.key === '/') { e.preventDefault(); field?.focus() } else if (e.key === 'Escape') { app.pixel = null; app.picked = null; layers = false }
    else if (s && !app.busy && '1234'.includes(e.key)) { app.stage = +e.key - 1; app.years = false }
  }
</script>
<svelte:window onkeydown={key} />

{#snippet searchbox()}
  <form class="search" onsubmit={e => { e.preventDefault(); if (text.trim()) go({ text }) }}>
    <Search size={17} /><input bind:this={field} bind:value={text} placeholder="Place or coordinates" aria-label="Place to scan" onfocus={e => { open = true; e.currentTarget.select() }} onblur={() => setTimeout(() => open = false, 150)} />{#if !open}<kbd>/</kbd>{/if}
  </form>
{/snippet}
{#snippet why(rows: Why[])}
  <div class="why">{#each rows as w}{const lo = $derived(Math.min(w.value, w.panels, w.others))}{const r = $derived(Math.max(w.value, w.panels, w.others) - lo || 1)}
    <span>{w.name}</span><b>{fmt(w.value)}</b><span class="track"><i class="no" style:left={pct((w.others - lo) / r)} title={`Typical false alarm: ${fmt(w.others)}`}></i><i class="yes" style:left={pct((w.panels - lo) / r)} title={`Typical panel: ${fmt(w.panels)}`}></i><i class="me" style:left={pct((w.value - lo) / r)}></i></span>{/each}</div>
  <p class="key small mute"><i class="me"></i>this shape<i class="yes"></i>typical panel<i class="no"></i>typical false alarm</p>
{/snippet}

<Map bind:this={map} />
{#if !s}
  <div class="home" out:fade={{ duration: 200 }}>
    <section class="panel">
      {#if app.busy}<div class="wait"><Module trees={Array(30).fill(1)} /><h2>{app.busy}</h2></div>
      {:else}
        <h1>Find solar panels from above</h1>
        {@render searchbox()}
        <div class="places">{#each app.presets as q, i}<button onclick={() => go(q)}><img src={`/api/place/${i}`} alt="" onerror={e => (e.currentTarget as HTMLElement).style.visibility = 'hidden'} /><span>{q.name}</span></button>{/each}</div>
      {/if}
      {#if app.error}<p class="err" role="alert">{app.error}</p>{/if}
    </section>
  </div>
{:else}
  <aside class="panel" in:fly={{ x: 40, duration: still ? 0 : 450, easing: cubicOut }}>
    <div class="top">{@render searchbox()}
      {#if open}<div class="menu panel" transition:fly={{ y: -6, duration: 140 }}>{#each app.presets as q}<button onclick={() => go(q)}><MapPin size={15} />{q.name}</button>{/each}<button onclick={() => { const c = map?.centre(); if (c) go({ ...c, name: 'Map centre' }) }}><Maximize size={15} />Centre of the map</button></div>{/if}
    </div>
    <div class="body">
      {#if app.error}<p class="err small" role="alert">{app.error}</p>{/if}
      {#if app.busy}<div class="wait" in:fade><Module trees={Array(30).fill(1)} /><h2>{app.busy}</h2></div>
      {:else if p}<div class="col" in:fly={slide}>
        <div class="row"><button class="btn sq" aria-label="Back" onclick={() => app.pixel = null}><ArrowLeft size={17} /></button><h2>{p.trees.filter(t => t >= .5).length} of 30 trees say panel</h2></div>
        <Module trees={p.trees} mark={p.tree} />
        <h3>Path through tree {p.tree + 1}</h3>
        <ol>{#each p.path as q}<li style:--p={q.panel}><span>{q.clue} {q.yes ? '≤' : '>'} {fmt(q.cut)}</span><span class="mute">{fmt(q.value)}</span></li>{/each}</ol>
        <p class="small mute">The bar behind each test is the share of training pixels there that were panel.</p>
        {#if p.blob}<div class="verdict"><h3>{p.blob.neighbour ? 'Kept because of its neighbour' : p.blob.kept ? 'Shape check kept it' : 'Shape check rejected it'}<span class="push">{pct(p.blob.vote)}<small class="mute"> of {pct(p.blob.cut)} needed</small></span></h3><Module trees={p.blob.trees} cols={20} />{@render why(p.blob.why)}
          {#if p.blob.neighbour}<p class="small mute">Its own vote is low, but it is within 6 m of a detected panel with the same colour and direction.</p>{/if}
          {#if p.vote < p.threshold}<p class="small mute">This pixel’s own vote is low. K-means filled it in with the region around it.</p>{/if}
          <button class="btn" onclick={() => { const b = p.blob!; change('fix', { blobs: [b.id], keep: !b.kept }); app.pixel = null; app.stage = 3 }}>{p.blob.kept ? 'Mark as not a panel' : 'Mark as a panel'}</button></div>
        {:else if p.added}<p class="small mute">Added to complete the array: same colour, and inside the rectangle around the detected part.</p>
        {:else}<p class="small mute">Too few votes here, so no shape was checked.</p>{/if}
      </div>
      {:else if a}<div class="col" in:fly={slide}>
        <div class="row"><button class="btn sq" aria-label="Back to all arrays" onclick={() => { app.picked = null; map?.whole() }}><ArrowLeft size={17} /></button><h2>{n0(a.area)} m² array</h2>
          {#if a.facing}<svg class="push" width="44" height="44" viewBox="-22 -22 44 44" role="img" aria-label={`Faces ${a.facing.name}`}><circle r="20" fill="#f2f6f9" /><text y="-11" text-anchor="middle">N</text><path d="M0 -13 L5 6 L0 2 L-5 6 Z" fill="#ffb21a" transform={`rotate(${a.facing.bearing})`} /></svg>{/if}</div>
        <dl><dt>Power</dt><dd><Num v={a.kw} /> kW</dd><dt>In a year</dt><dd><Num v={a.units} /> units</dd><dt>Faces</dt><dd>{a.facing?.name ?? 'unclear'}</dd></dl>
        <h3>Why it was kept</h3>{@render why(a.why)}
        {#if app.frames}<div class="thumbs">{#each app.frames as f}<button class={{ on: f.i === app.frame }} onclick={() => { app.years = true; app.frame = f.i }}><img src={thumb(f.i)} alt="" />{f.date.slice(0, 4)}</button>{/each}</div>{/if}
        <button class="btn" onclick={() => change('fix', { blobs: a!.blobs, keep: false })}>Mark as not a panel</button>
      </div>
      {:else}<div class="col" in:fly={slide}>
        <div class="total"><strong><Num v={s.arrays.length} /></strong><span><h2>solar array{s.arrays.length === 1 ? '' : 's'}</h2><span class="mute">{s.name}, {when(s.captured)}</span></span></div>
        {#if s.arrays.length}<dl><dt>Panel area</dt><dd><Num v={sum('area')} /> m²</dd><dt>Power</dt><dd><Num v={sum('kw')} /> kW</dd><dt>In a year</dt><dd><Num v={sum('units')} /> units</dd></dl>
          <ul>{#each s.arrays as r (r.id)}<li><button class={{ on: app.hover === r.id }} onmouseenter={() => app.hover = r.id} onmouseleave={() => app.hover = null} onclick={() => { app.stage = 3; app.years = false; app.picked = r.id }}><b>{n0(r.area)} m²</b><span class="mute">{r.facing?.name ?? ''}</span><span class="bar" title={`Shape vote ${pct(r.vote)}`}><i style:width={pct(r.vote)}></i></span></button></li>{/each}</ul>{/if}
        <Slider label="Votes a shape needs" min={.05} max={.9} step={.05} bind:value={cut} show={pct} {bins} onchange={v => { app.stage = 3; change('cut', { cut: v }) }} />
        <p class="small mute">Power is estimated from area.{#if right}{' '}On the RVCE test photo {pct(right.correct)} of detections were right, and {pct(right.found)} of arrays were found.{/if}</p>
        {#if s.arrays.length}<div class="row"><button class="btn" onclick={csv}><Download size={16} />Table</button><button class="btn" onclick={geojson}><Download size={16} />Map file</button></div>{/if}
      </div>{/if}
    </div>
  </aside>
  {#if !app.busy}<div class="dock" in:fly={{ y: 30, duration: still ? 0 : 450, easing: cubicOut }}>
    {#if app.years}<div class="panel years">
      {#if app.frames}<button class="btn go sq" aria-label={playing ? 'Pause' : 'Play'} onclick={play}>{#if playing}<Pause size={17} />{:else}<Play size={17} />{/if}</button>
        <div class="line">{#each app.frames as f}<button class={{ on: f.i === app.frame, past: f.i < app.frame }} onclick={() => { playing = false; app.frame = f.i }} aria-label={when(f.date)}><i></i><span>{f.date.slice(0, 4)}</span></button>{/each}</div>
      {:else}<span class="load">Loading older photos</span>{/if}
      <button class="btn bare sq" aria-label="Close years" onclick={() => { playing = false; app.years = false }}><X size={17} /></button></div>
    {:else}<div class="panel steps">{#each stages as [n, d], i}<button class={{ on: app.stage === i, past: app.stage > i }} aria-pressed={app.stage === i} onclick={() => app.stage = i}><b>{n}</b><span>{d}</span></button>{/each}</div>
      <button class="panel btn tall" onclick={loadYears}><History size={17} />Years</button>{/if}
  </div>{/if}
  <div class="tools">
    {#if layers}<div class="panel attrs" transition:fly={{ y: 8, duration: 160 }}><h3>Attributes</h3><div>{#each ['none', ...(app.research?.clues.names ?? [])] as c}<button class={{ on: app.layer === c }} onclick={() => { app.layer = c; app.stage = 0; app.years = false }}>{c === 'none' ? 'Plain photo' : c}</button>{/each}</div></div>{/if}
    <div class="panel stackb"><button class="btn bare sq" aria-label="Attribute layers" title="Attribute layers" aria-expanded={layers} onclick={() => layers = !layers}><Layers size={17} /></button><button class="btn bare sq" aria-label="Zoom in" onclick={() => map?.zoom(1)}><Plus size={17} /></button><button class="btn bare sq" aria-label="Zoom out" onclick={() => map?.zoom(-1)}><Minus size={17} /></button><button class="btn bare sq" aria-label="Whole scan" onclick={() => map?.whole()}><Maximize size={16} /></button></div>
  </div>
{/if}
<style>
  .home { position: absolute; inset: 0; display: grid; place-items: center; background: #f2f5f747 } .home section { width: 600px; padding: 34px; border-radius: 22px; display: grid; gap: 22px } .home h1 { font-size: 36px }
  .places { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px } .places button { display: grid; gap: 8px; font-weight: 550 } .places img { width: 100%; aspect-ratio: 1.45; object-fit: cover; border-radius: 11px; background: var(--line); transition: transform .35s var(--ease) } .places button:hover img { transform: scale(1.03) }
  .search { display: flex; align-items: center; gap: 10px; height: 42px; padding: 0 12px; border-radius: 11px; background: var(--hover); color: var(--mute); transition: box-shadow .15s, background .15s } .search:focus-within { background: #fff; box-shadow: inset 0 0 0 1.5px var(--cell) } .search input { flex: 1; min-width: 0; border: 0; outline: 0; background: none; color: var(--ink); font-weight: 550 } .home .search { height: 54px; font-size: 17px; padding: 0 18px }
  aside { position: absolute; z-index: 3; top: 74px; right: 16px; max-height: calc(100% - 100px); width: 372px; display: flex; flex-direction: column } .top { position: relative; padding: 12px 12px 0 } .body { flex: 1; overflow-y: auto; padding: 18px 20px 22px }
  .menu { position: absolute; z-index: 2; left: 12px; right: 12px; top: 60px; padding: 5px; border-radius: 12px } .menu button { display: flex; gap: 10px; align-items: center; width: 100%; padding: 8px 10px; border-radius: 8px; font-weight: 550 } .menu button:hover { background: var(--hover) }
  .wait { display: grid; gap: 18px } .wait :global(i) { animation: pulse 1.5s var(--d) ease-in-out infinite alternate !important } @keyframes -global-pulse { from { opacity: .18 } to { opacity: 1 } }
  .total { display: flex; align-items: center; gap: 16px } .total strong { font-size: 64px; line-height: .95; font-weight: 600; letter-spacing: -.05em } .total > span { display: grid }
  dl { margin: 0; display: grid; grid-template-columns: 1fr auto; row-gap: 6px } dt { color: var(--mute) } dd { margin: 0; font-weight: 600; text-align: right }
  ul, ol { list-style: none; margin: 0 -8px; padding: 0 } ul button { width: 100%; display: grid; grid-template-columns: 84px 1fr 70px; align-items: center; padding: 8px; border-radius: 9px; transition: background .15s } ul b { font-weight: 600 } ul button:hover, ul .on { background: var(--hover) } .bar { height: 5px; border-radius: 3px; background: var(--line); overflow: hidden } .bar i { display: block; height: 100%; background: var(--sun); border-radius: 3px; transition: width .5s var(--ease) }
  ol { margin: 0; display: grid; gap: 3px } li[style] { display: flex; justify-content: space-between; padding: 5px 10px; border-radius: 6px; background: linear-gradient(90deg, #ffdf9b calc(var(--p) * 100%), var(--hover) calc(var(--p) * 100%)); font-size: 13px }
  .verdict { display: grid; gap: 14px; padding-top: 16px; border-top: 1px solid var(--line) } .verdict h3 { display: flex } small { font-weight: 450; font-size: 13px } .verdict .btn, .col > .btn { justify-self: start }
  .why { display: grid; grid-template-columns: 1fr 44px 104px; gap: 9px 12px; align-items: center; font-size: 13px } .why b { text-align: right; font-weight: 600 } .track { position: relative; height: 2px; background: #d6dfe6; margin: 0 6px } .track i { position: absolute; margin-left: -5px; top: -4px } i.me, i.yes, i.no { width: 10px; height: 10px; border-radius: 50%; background: var(--ink) } i.yes { background: var(--sun) } i.no { background: #dba99c } .key { display: flex; align-items: center; gap: 5px } .key i + i, .key i:not(:first-child) { margin-left: 9px }
  .thumbs { display: grid; grid-template-columns: repeat(5, 1fr); gap: 5px } .thumbs button { text-align: center; font-size: 11.5px; color: var(--mute) } .thumbs img { width: 100%; aspect-ratio: 1; border-radius: 7px; display: block } .thumbs .on { color: var(--ink); font-weight: 650 } .thumbs .on img { box-shadow: 0 0 0 2px #fff, 0 0 0 4px var(--sun) }
  svg text { font-size: 8px; font-weight: 600; fill: var(--mute) }
  .dock { position: absolute; z-index: 2; left: 72px; right: 404px; bottom: 28px; display: flex; justify-content: center; gap: 10px; pointer-events: none } .dock > * { pointer-events: auto }
  .steps { display: flex; padding: 5px } .steps button { position: relative; min-width: 104px; padding: 7px 14px 8px; border-radius: 11px; display: grid; transition: background .25s, color .25s } .steps b { font-weight: 600 } .steps span { font-size: 12px; color: var(--mute) } .steps button:hover { background: var(--hover) } .steps .on { background: var(--ink) !important; color: #fff } .steps .on span { color: #b9c8d4 } .steps button + button::before { content: ''; position: absolute; left: -4px; top: 50%; width: 8px; height: 2px; border-radius: 1px; background: #c9d4dc } .steps .past + button::before { background: var(--sun) }
  .tall { height: auto; background: #fff; padding: 0 18px; border-radius: 16px }
  .years { display: flex; align-items: center; gap: 14px; padding: 10px 12px; min-width: min(620px, 100%) } .load { flex: 1; font-weight: 550; padding-left: 6px } .line { flex: 1; display: flex } .line button { position: relative; flex: 1; display: grid; justify-items: center; gap: 5px; font-size: 12px; color: var(--mute) } .line i { position: relative; z-index: 1; width: 12px; height: 12px; border-radius: 50%; background: #cfd9e0; transition: background .2s, transform .25s var(--ease) } .line button::before { content: ''; position: absolute; top: 5px; left: -50%; width: 100%; height: 2px; background: #cfd9e0 } .line button:first-child::before { display: none } .line .past i, .line .on i, .line .past::before, .line .on::before { background: var(--sun) !important } .line .on i { transform: scale(1.5) } .line .on { color: var(--ink); font-weight: 650 }
  .tools { position: absolute; z-index: 3; left: 16px; bottom: 28px; display: flex; gap: 10px; align-items: flex-end; flex-direction: row-reverse } .stackb { display: grid; padding: 3px; border-radius: 12px } .attrs { padding: 14px; width: 268px; margin-bottom: 72px } .attrs div { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 10px } .attrs button { padding: 4px 9px; border-radius: 7px; background: var(--hover); font-size: 13px; font-weight: 520 } .attrs .on { background: var(--ink); color: #fff }
</style>

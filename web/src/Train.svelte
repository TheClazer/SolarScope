<script lang="ts">
  import { app, api, message, pct, n0, type Trained } from './lib.svelte'
  import Line from './Line.svelte'
  import Tree from './Tree.svelte'
  import Seg from './Seg.svelte'
  import Slider from './Slider.svelte'
  import Num from './Num.svelte'
  let r = $state.raw<Trained | null>(null), busy = $state(false), error = $state(''), cv = $state<HTMLCanvasElement>(), turn = 0
  const L = $derived(app.lab), names = $derived(app.research?.clues.names ?? []), groups = $derived(app.research?.clues.groups ?? [])
  const trees = $derived(['Decision Tree', 'Random Forest', 'AdaBoost'].includes(L.model))
  $effect(() => {
    const body = JSON.parse(JSON.stringify(app.lab)), mine = ++turn
    if (!body.clues.length) delete body.clues
    const t = setTimeout(async () => { busy = true; error = ''; try { const d = await api<Trained>('train', body); if (mine === turn) r = d } catch (e) { if (mine === turn) error = message(e) } if (mine === turn) busy = false }, 160)
    return () => clearTimeout(t)
  })
  const gap = $derived(r ? r.train.f1 - r.check.f1 : 0), low = $derived(r?.curve ? Math.min(...r.curve.map(c => Math.min(c.train, c.check, c.test))) : 0), floor = $derived(Math.max(0, Math.floor(low * 5 - .2) / 5))
  const verdict = $derived(!r ? '' : !r.curve ? r.model : gap > .08 ? 'Overfitting' : r.train.f1 < .9 ? 'Underfitting' : 'A good fit')
  $effect(() => {
    const m = r?.map
    if (!cv || !m) return
    const c = cv.getContext('2d')!, W = cv.width, k = W / m.n
    c.clearRect(0, 0, W, W)
    m.p.forEach((p, i) => { c.fillStyle = `rgb(${36 + p * 219},${72 + p * 106},${106 - p * 80})`; c.globalAlpha = .25 + Math.abs(p - .5) * 1.1; const x = i % m.n, y = Math.floor(i / m.n), a = Math.round(x * k), b = Math.round(y * k); c.fillRect(a, b, Math.round((x + 1) * k) - a, Math.round((y + 1) * k) - b) })
    c.globalAlpha = 1
    for (const [x, y, l] of m.points) { if (x < 0 || y < 0 || x > 1 || y > 1) continue; c.beginPath(); c.arc(x * W, (1 - y) * W, 6, 0, 7); c.fillStyle = l ? '#ffb21a' : '#24486a'; c.strokeStyle = '#fff'; c.lineWidth = 2.5; c.fill(); c.stroke() }
  })
  const toggle = (c: string) => app.lab.clues = L.clues.includes(c) ? L.clues.filter(x => x !== c) : [...L.clues, c]
</script>
<div class="work">
  <section class="panel stage" style:--o={busy ? .5 : 1}>
    {#if error}<p class="err" role="alert">{error}</p>{/if}
    {#if r}
      <div class="head"><div><h1>{verdict}</h1><p class="mute">Trained from zero in {r.seconds < .1 ? 'under 0.1' : r.seconds.toFixed(1)} s on {n0(r.examples)} pixels</p></div>
        <div class="fig push"><span class="mute">Training F1</span><b><Num v={r.train.f1} show={x => x.toFixed(2)} /></b></div><div class="fig"><span class="mute">Test F1</span><b class={{ bad: gap > .08 }}><Num v={r.check.f1} show={x => x.toFixed(2)} /></b></div></div>
      {#if r.tree}<div class="tree"><Tree root={r.tree} /><p class="small mute">{r.model === 'Random Forest' ? 'The first of the trees. ' : ''}Left means the test is true. Amber means panel. {L.depth > 4 ? 'Only the top 4 levels are drawn.' : ''}</p></div>{/if}
      <div class="two">
        {#if r.curve}<div class="col"><h2>Depth against score</h2><Line x={r.curve.map(c => c.depth)} xLabel="Tree depth" mark={L.depth} onpick={d => app.lab.depth = d} h={270} min={floor} series={[{ name: 'Training', color: '#8ba1b3', y: r.curve.map(c => c.train), dash: true }, { name: 'Validation', color: '#1d5c94', y: r.curve.map(c => c.check) }, { name: 'Test', color: '#cf4a2e', y: r.curve.map(c => c.test) }]} /></div>{/if}
        <div class="col">{#if r.map}<h2>The decision, drawn</h2><canvas bind:this={cv} width="720" height="720"></canvas><p class="small mute">{L.clues[0]} runs right, {L.clues[1]} runs up.</p>
          {:else}<h2>Confusion matrix</h2><div class="cm"><span></span><span class="mute">Said panel</span><span class="mute">Said other</span><span class="mute">Is panel</span><b class="ok"><Num v={r.check.tp} /></b><b class="no"><Num v={r.check.fn} /></b><span class="mute">Is other</span><b class="no"><Num v={r.check.fp} /></b><b class="ok"><Num v={r.check.tn} /></b></div>
          <p class="small mute">Precision {pct(r.check.precision)}, recall {pct(r.check.recall)}. A quarter of these test pixels are panel. In whole photos it is far less, so scores there are lower.</p>{/if}</div>
      </div>
      {#if r.selection && r.root}<div class="two">
        <div class="col"><h2>Which depth to trust</h2><table><thead><tr><th>Chosen by</th><th>Depth</th><th>Leaves</th><th>Test error</th></tr></thead><tbody>{#each r.selection as s}<tr class={{ win: s.test === Math.min(...r.selection.map(q => q.test)) }} onclick={() => app.lab.depth = s.depth}><td>{s.name}</td><td>{s.depth}</td><td>{s.leaves}</td><td>{(s.test * 100).toFixed(1)}%</td></tr>{/each}</tbody></table></div>
        <div class="col"><h2>Best first test</h2><div class="gain">{#each r.root as g, i}<span>{g.name}</span><span class="bar"><i class={{ top: !i }} style:width={pct(g.gain / (r.root[0].gain || 1))}></i></span><b>{g.gain.toFixed(2)}</b>{/each}</div><p class="small mute">Drop in impurity at the root.</p></div></div>{/if}
    {/if}
  </section>
  <aside class="panel ctl">
    <div class="opts">{#each app.research?.live_models ?? [] as m}<button class={{ on: L.model === m }} aria-pressed={L.model === m} onclick={() => app.lab.model = m}>{m}</button>{/each}</div>
    {#if trees}<Slider label="Depth" min={1} max={20} bind:value={app.lab.depth} />{/if}
    {#if trees && L.model !== 'Decision Tree'}<Slider label="Trees" min={1} max={60} bind:value={app.lab.trees} />{/if}
    <Slider label="Training pixels" min={200} max={16000} step={200} bind:value={app.lab.examples} show={n0} />
    {#if L.model === 'Decision Tree'}<div class="col g"><span>Impurity</span><Seg label="Impurity measure" bind:value={app.lab.criterion} items={[['gini', 'Gini'], ['entropy', 'Entropy'], ['error', 'Error']]} /></div>{/if}
    <div class="col g"><div class="row"><span>Attributes</span><button class="lk push" onclick={() => app.lab.clues = []}>All 20</button><button class="lk" onclick={() => app.lab.clues = ['Brightness', 'Blueness']}>Just 2</button></div>
      {#each ['colour', 'texture', 'geometry', 'context'] as g}<div class="chips">{#each names.filter((_, i) => groups[i] === g) as c}<button class={{ on: !L.clues.length || L.clues.includes(c) }} aria-pressed={!L.clues.length || L.clues.includes(c)} onclick={() => toggle(c)}>{c}</button>{/each}</div>{/each}</div>
  </aside>
</div>
<style>
  .stage > * { transition: opacity .2s; opacity: var(--o) } .head { display: flex; gap: 30px; align-items: flex-end } .fig { display: grid; text-align: right } .fig b { font-size: 34px; line-height: 1.1; font-weight: 600; letter-spacing: -.015em } .bad { color: var(--clay) }
  .tree { background: var(--paper); margin: 0 -8px; padding: 18px 16px 14px; border-radius: 14px; display: grid; gap: 10px } .two { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr); gap: 40px } canvas { width: 100%; max-width: 330px; border-radius: 12px }
  .cm { display: grid; grid-template-columns: 62px 1fr 1fr; gap: 5px; align-items: center; font-size: 13px } .cm b { height: 82px; display: grid; place-items: center; font-size: 24px; font-weight: 600; letter-spacing: -.02em; border-radius: 11px } .ok { background: var(--cell-soft); color: var(--cell) } .no { background: var(--clay-soft); color: var(--clay) }
  table { border-collapse: collapse; width: 100% } th { font-weight: 450; color: var(--mute); font-size: 13px } th, td { text-align: right; padding: 8px 10px; border-bottom: 1px solid var(--line) } th:first-child, td:first-child { text-align: left } tbody tr { cursor: pointer } tbody tr:hover { background: var(--hover) } .win td { background: var(--sun-soft); font-weight: 600 }
  .gain { display: grid; grid-template-columns: auto 1fr auto; gap: 9px 12px; align-items: center; font-size: 13px } .bar { height: 10px; border-radius: 5px; background: var(--hover) } .bar i { display: block; height: 100%; border-radius: 5px; background: #a9bfd1; transition: width .5s var(--ease) } .bar .top { background: var(--sun) }
  .g { gap: 9px } .lk { font-size: 13px; font-weight: 550; color: var(--cell) } .lk:hover { text-decoration: underline } .chips { display: flex; flex-wrap: wrap; gap: 4px } .chips button { padding: 3px 9px; border-radius: 7px; font-size: 12.5px; font-weight: 520; color: var(--mute); box-shadow: inset 0 0 0 1px var(--line); transition: background .15s, color .15s } .chips .on { background: var(--cell-soft); color: var(--cell); box-shadow: none }
</style>

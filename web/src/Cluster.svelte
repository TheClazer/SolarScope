<script lang="ts">
  import { app, api, message, pct, wait, still, type Clustered } from './lib.svelte'
  import Line from './Line.svelte'
  import Seg from './Seg.svelte'
  import Slider from './Slider.svelte'
  import Num from './Num.svelte'
  import Shuffle from '@lucide/svelte/icons/shuffle'
  let r = $state.raw<Clustered | null>(null), step = $state(0), split = $state(50), error = $state(''), run = 0, pts = $state<HTMLCanvasElement>(), prox = $state<HTMLCanvasElement>()
  $effect(() => {
    const q = { ...app.km }, mine = ++run
    error = ''
    api<Clustered>('cluster', q).then(async d => { if (mine !== run) return; r = d; step = still ? d.steps.length - 1 : 0; while (!still && step < d.steps.length - 1) { await wait(step > 5 ? 120 : 420); if (mine !== run) return; step++ } }, e => { if (mine === run) error = message(e) })
    return () => { run++ }
  })
  const rgb = (c: number[]) => `rgb(${c.join(',')})`, best = $derived(r ? r.clusters.reduce((a, b) => b.f1 > a.f1 ? b : a) : null)
  const S = $derived(r ? Math.min(step, r.steps.length - 1) : 0), mean = (k: 'purity' | 'entropy') => r!.clusters.reduce((t, c) => t + c.share * c[k], 0)
  $effect(() => {
    if (!pts || !r) return
    const c = pts.getContext('2d')!, W = pts.width, X = (v: number) => v / 255 * W, A = r.labels[S]
    c.clearRect(0, 0, W, W)
    r.points.forEach((p, i) => { c.fillStyle = rgb(r!.colours[A[i]]); c.globalAlpha = .8; c.beginPath(); c.arc(X(p[0]), W - X(p[2]), 6, 0, 7); c.fill() })
    c.globalAlpha = 1
    r.steps[S].centroids.forEach((p, i) => { c.beginPath(); c.arc(X(p[0]), W - X(p[2]), 17, 0, 7); c.fillStyle = rgb(r!.colours[i]); c.fill(); c.lineWidth = 7; c.strokeStyle = '#fff'; c.stroke(); c.lineWidth = 3; c.strokeStyle = '#0f2233'; c.beginPath(); c.arc(X(p[0]), W - X(p[2]), 21, 0, 7); c.stroke() })
  })
  $effect(() => {
    if (!prox || !r) return
    const n = r.proximity.n; prox.width = n; prox.height = n
    const c = prox.getContext('2d')!, im = c.createImageData(n, n)
    r.proximity.s.forEach((s, i) => im.data.set([242 - s * 206, 246 - s * 174, 249 - s * 143, 255], i * 4)); c.putImageData(im, 0, 0)
  })
</script>
<div class="work">
  <section class="panel stage">
    {#if error}<p class="err" role="alert">{error}</p>{/if}
    {#if r && best}
      <div class="head"><div><h1>Colours, not panels</h1><p class="mute">The best cluster catches {pct(best.recall)} of the panels, but only {pct(best.precision)} of it is panel.</p></div><div class="fig push"><span class="mute">SSE</span><b><Num v={r.steps[S].sse / 1e6} show={x => x.toFixed(1) + 'M'} /></b></div><div class="fig"><span class="mute">Best F1</span><b><Num v={best.f1} show={x => x.toFixed(2)} /></b></div></div>
      <div class="swipe" style:--s={`${split}%`}><img src={`/api/cluster/${r.method}/${r.k}/${r.seed}/${S}`} alt="RVCE campus coloured by cluster" /><img class="top" src="/api/cluster/photo" alt="RVCE campus from above" /><i></i><input type="range" min="0" max="100" bind:value={split} aria-label="Compare photo and clusters" /></div>
      <div class="three">
        <div class="col"><h2>Choosing K</h2><Line x={r.choose.map(c => c.k)} xLabel="Clusters" h={230} mark={r.k} onpick={k => app.km.k = k} series={[{ name: 'SSE share', color: '#1d5c94', y: r.choose.map(c => c.sse / r!.choose[0].sse) }, { name: 'Silhouette', color: '#cf4a2e', y: r.choose.map(c => c.silhouette) }]} /></div>
        <div class="col"><h2>Proximity matrix</h2><canvas class="prox" bind:this={prox}></canvas><p class="small mute">Dark squares are tight clusters.</p></div></div>
      <div class="col"><h2>Checked against the labels</h2><table><thead><tr><th>Cluster</th><th>Share</th><th>Precision</th><th>Recall</th><th>F1</th><th>Entropy</th><th>Purity</th></tr></thead><tbody>{#each r.clusters as c}<tr class={{ win: c === best }}><td><i style:background={rgb(r.colours[c.cluster])}></i></td><td>{pct(c.share)}</td><td>{pct(c.precision)}</td><td>{pct(c.recall)}</td><td>{c.f1.toFixed(2)}</td><td>{c.entropy.toFixed(2)}</td><td>{pct(c.purity)}</td></tr>{/each}</tbody></table>
        <p class="small mute">Overall purity {pct(mean('purity'))}, entropy {mean('entropy').toFixed(2)}. Purity looks high only because {pct(1 - r.panel_share)} of the photo is not panel.{#if app.research?.labels.some(l => l.area === 'rvce' && !l.checked)}{' '}These labels are AI-drafted and not checked yet.{/if}</p></div>
    {/if}
  </section>
  <aside class="panel ctl">
    <Seg label="Method" bind:value={app.km.method} items={[['kmeans', 'K-means'], ['bisecting', 'Bisecting']]} />
    <Slider label="Clusters" min={2} max={8} bind:value={app.km.k} />
    {#if r}<Slider label={r.method === 'bisecting' ? 'Split' : 'Iteration'} min={0} max={Math.max(1, r.steps.length - 1)} bind:value={() => S, v => { run++; step = v }} show={v => `${v + 1} of ${r!.steps.length}`} />
      <canvas bind:this={pts} width="616" height="616"></canvas><p class="small mute">Red runs right, blue runs up. Rings are centroids.</p>
      <dl><dt>Cohesion</dt><dd>{(r.validity.cohesion / 1e6).toFixed(1)}M</dd><dt>Separation</dt><dd>{(r.validity.separation / 1e6).toFixed(1)}M</dd></dl>{/if}
    <button class="btn" onclick={() => app.km.seed++}><Shuffle size={16} />New starting centroids</button>
  </aside>
</div>
<style>
  .head { display: flex; gap: 30px; align-items: flex-end } .fig { display: grid; text-align: right } .fig b { font-size: 34px; line-height: 1.1; font-weight: 600; letter-spacing: -.015em }
  .swipe { position: relative; aspect-ratio: 2.1; flex: none; border-radius: 14px; overflow: hidden; background: var(--line) } .swipe img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover } .top { clip-path: inset(0 calc(100% - var(--s)) 0 0) } .swipe i { position: absolute; top: 0; bottom: 0; left: var(--s); width: 3px; margin-left: -1.5px; background: #fff; box-shadow: 0 0 8px #0f223380 } .swipe i::after { content: ''; position: absolute; top: 50%; left: 50%; width: 30px; height: 30px; margin: -15px; border-radius: 50%; background: #fff; box-shadow: 0 2px 8px #0f223366 } .swipe input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: ew-resize }
  .three { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr); gap: 40px } .prox { width: 100%; max-width: 210px; aspect-ratio: 1; border-radius: 10px; image-rendering: pixelated } .ctl canvas { width: 100%; background: var(--paper); border-radius: 12px }
  table { border-collapse: collapse; width: 100% } th { font-weight: 450; color: var(--mute); font-size: 13px } th, td { text-align: right; padding: 8px 10px; border-bottom: 1px solid var(--line) } th:first-child, td:first-child { text-align: left } td i { display: block; width: 18px; height: 18px; border-radius: 5px } .win td { background: var(--sun-soft); font-weight: 600 }
  dl { margin: 0; display: grid; grid-template-columns: 1fr auto; row-gap: 5px } dt { color: var(--mute) } dd { margin: 0; font-weight: 600; text-align: right }
</style>

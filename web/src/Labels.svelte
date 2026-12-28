<!-- A person confirms, deletes or redraws each outline that AI drafted. -->
<script lang="ts">
  import { onMount } from 'svelte'
  import { api, job, loadResearch, message, pct, type LabelStat, type Pt, type ShapeRes } from './lib.svelte'
  import Check from '@lucide/svelte/icons/check'
  import Trash2 from '@lucide/svelte/icons/trash-2'
  import PenTool from '@lucide/svelte/icons/pen-tool'
  import Undo2 from '@lucide/svelte/icons/undo-2'
  import Maximize from '@lucide/svelte/icons/maximize'
  import RefreshCw from '@lucide/svelte/icons/refresh-cw'
  type Shape = { points: Pt[]; state: 'draft' | 'accepted' | 'drawn' }
  type Photo = { area: string; name: string; split: string; width: number; height: number; checked: boolean; by: string; shapes: Shape[] }
  let list = $state<LabelStat[]>([]), d = $state<Photo | null>(null), sel = $state(-1), draw = $state<Pt[] | null>(null), undo = $state<string[]>([])
  let msg = $state(''), error = $state(''), svg = $state<SVGSVGElement>(), v = $state({ x: 0, y: 0, w: 1000, h: 700 }), box = $state({ w: 1000, h: 700 }), training = $state('')
  let timer = 0, held: { kind: 'pan' | 'corner'; i: number; sx: number; sy: number; vx: number; vy: number; moved: boolean } | null = null
  const left = $derived(d?.shapes.filter(s => s.state === 'draft').length ?? 0)
  const px = $derived(v.w / box.w), all = $derived(list.length > 0 && list.every(l => l.checked))
  const colour = { draft: '#cf4a2e', accepted: '#ffb21a', drawn: '#ffb21a' }
  onMount(() => { void begin(); return () => { if (timer) { clearTimeout(timer); void store() } } })
  async function begin() { try { list = await api('labels'); if (list.length) await open(list.find(l => !l.checked)?.area ?? list[0].area) } catch (e) { error = message(e) } }
  async function open(a: string) {
    if (timer) { clearTimeout(timer); await store() }
    try { d = await api<Photo>('labels/' + a); undo = []; draw = null; error = ''; sel = -1; fit(); next() } catch (e) { error = message(e) }
  }
  function fit() { if (!d) return; const k = Math.max(d.width / box.w, d.height / box.h); v = { w: box.w * k, h: box.h * k, x: (d.width - box.w * k) / 2, y: (d.height - box.h * k) / 2 } }
  function look(i: number) {
    sel = i; const p = d!.shapes[i].points, xs = p.map(q => q[0]), ys = p.map(q => q[1])
    const k = Math.max((Math.max(...xs) - Math.min(...xs)) * 3 / box.w, (Math.max(...ys) - Math.min(...ys)) * 3 / box.h, .22)
    v = { w: box.w * k, h: box.h * k, x: (Math.max(...xs) + Math.min(...xs) - box.w * k) / 2, y: (Math.max(...ys) + Math.min(...ys) - box.h * k) / 2 }
  }
  function next() { if (!d) return; const n = d.shapes.length; for (let k = 1; k <= n; k++) { const i = (sel + k + n) % n; if (d.shapes[i].state === 'draft') return look(i) } sel = -1 }
  function keep() { undo.push(JSON.stringify(d!.shapes)); if (undo.length > 60) undo.shift() }
  function changed() { d!.checked = false; msg = 'Saving'; clearTimeout(timer); timer = window.setTimeout(store, 500) }
  async function store(checked = false) {
    timer = 0
    if (!d) return false
    try { const r = await api<Photo>('labels/' + d.area, { shapes: d.shapes, by: d.by, checked }); if (d?.area === r.area) d.checked = r.checked; list = await api('labels'); msg = 'Saved'; error = ''; return true }
    catch (e) { error = message(e); msg = ''; return false }
  }
  function accept() { if (sel < 0 || !d) return; keep(); d.shapes[sel].state = 'accepted'; changed(); next() }
  function remove() { if (sel < 0 || !d) return; keep(); d.shapes.splice(sel, 1); sel--; changed(); next() }
  function back() { const u = undo.pop(); if (u && d) { d.shapes = JSON.parse(u); sel = -1; changed() } }
  function finish() { if (draw && draw.length > 2 && d) { keep(); d.shapes.push({ points: draw, state: 'drawn' }); sel = d.shapes.length - 1; changed() } draw = null }
  const at = (e: MouseEvent): Pt => { const r = svg!.getBoundingClientRect(); return [v.x + (e.clientX - r.left) * px, v.y + (e.clientY - r.top) * px] }
  function wheel(e: WheelEvent) { e.preventDefault(); const [x, y] = at(e), k = Math.min(Math.max(Math.exp(e.deltaY * .0015), .5), 2); if (v.w * k < 60 || v.w * k > 9000) return; v = { w: v.w * k, h: v.h * k, x: x - (x - v.x) * k, y: y - (y - v.y) * k } }
  function down(e: PointerEvent, corner = -1) { if (e.button) return; e.stopPropagation(); svg!.setPointerCapture(e.pointerId); if (corner >= 0) keep(); held = { kind: corner >= 0 ? 'corner' : 'pan', i: corner, sx: e.clientX, sy: e.clientY, vx: v.x, vy: v.y, moved: false } }
  function move(e: PointerEvent) {
    if (!held || !d) return
    if (Math.hypot(e.clientX - held.sx, e.clientY - held.sy) > 4) held.moved = true
    if (!held.moved) return
    if (held.kind === 'corner') d.shapes[sel].points[held.i] = at(e)
    else { v.x = held.vx - (e.clientX - held.sx) * px; v.y = held.vy - (e.clientY - held.sy) * px }
  }
  function inside([x, y]: Pt, p: Pt[]) { let c = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) if (p[i][1] > y !== p[j][1] > y && x < (p[j][0] - p[i][0]) * (y - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) c = !c; return c }
  function up(e: PointerEvent) {
    if (!held || !d) return
    const h = held; held = null
    if (h.kind === 'corner') { if (h.moved) { d.shapes[sel].state = 'drawn'; changed() } else undo.pop() }
    else if (!h.moved) { const q = at(e); if (draw) { if (draw.length > 2 && Math.hypot(q[0] - draw[0][0], q[1] - draw[0][1]) < 12 * px) finish(); else draw = [...draw, q] } else sel = d.shapes.findIndex(s => inside(q, s.points)) }
  }
  function key(e: KeyboardEvent) {
    if (e.target instanceof HTMLInputElement || !d) return
    const k = e.key.toLowerCase()
    if ((e.ctrlKey || e.metaKey) && k === 'z') { e.preventDefault(); return back() }
    if (e.ctrlKey || e.altKey || e.metaKey) return
    if (k === 'a') accept(); else if (k === 'd' || k === 'delete') remove(); else if (k === 'n') draw = []; else if (k === 's') next(); else if (k === 'enter' && draw) { e.preventDefault(); finish() } else if (k === 'escape') { draw = null; sel = -1 }
  }
  async function retrain() { training = 'Starting'; error = ''; try { const r = await job<ShapeRes>('retrain', {}, t => training = t); await loadResearch(); msg = `Retrained. On RVCE, ${pct(r.test_whole.found)} of installations found and ${pct(r.test_whole.correct)} of detections right.` } catch (e) { error = message(e) } training = '' }
  $effect(() => { const r = box.h / box.w; if (Math.abs(v.h - v.w * r) > .5) v.h = v.w * r })
</script>
<svelte:window onkeydown={key} />
<div class="lb">
  <div class="photo" bind:clientWidth={box.w} bind:clientHeight={box.h}>{#if d}
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <svg bind:this={svg} viewBox={`${v.x} ${v.y} ${v.w} ${v.h}`} onwheel={wheel} onpointerdown={e => down(e)} onpointermove={move} onpointerup={up} class={{ drawing: !!draw }}>
      <image href={`/api/labels/${d.area}/photo`} width={d.width} height={d.height} />
      {#each d.shapes as s, i}<polygon points={s.points.join(' ')} fill={colour[s.state]} fill-opacity={i === sel ? .1 : .24} stroke={i === sel ? '#fff' : colour[s.state]} stroke-width={(i === sel ? 3 : 2) * px} stroke-linejoin="round" />{/each}
      {#if sel >= 0 && d.shapes[sel] && !draw}{#each d.shapes[sel].points as q, i}<circle cx={q[0]} cy={q[1]} r={6.5 * px} fill="#fff" stroke="#0f2233" stroke-width={2 * px} onpointerdown={e => down(e, i)} />{/each}{/if}
      {#if draw}<polyline points={draw.join(' ')} fill="#ffb21a" fill-opacity=".3" stroke="#ffb21a" stroke-width={3 * px} />{#each draw as q}<circle cx={q[0]} cy={q[1]} r={5 * px} fill="#fff" stroke="#0f2233" stroke-width={2 * px} />{/each}{/if}
    </svg>{/if}</div>
  <aside class="panel">
    <h2>Check the outlines</h2><p class="small mute">AI drew these. Training needs your yes or no on each one.</p>
    <div class="list">{#each list as l}{const f = $derived(l.shapes ? 1 - l.left / l.shapes : 1)}<button class={{ on: d?.area === l.area }} onclick={() => open(l.area)}><svg width="30" height="30" viewBox="-15 -15 30 30" aria-hidden="true"><circle r="11" fill="none" stroke="#dfe6eb" stroke-width="4" /><circle r="11" fill="none" stroke="#ffb21a" stroke-width="4" stroke-linecap="round" stroke-dasharray={`${f * 69.1} 70`} transform="rotate(-90)" opacity={f ? 1 : 0} /></svg><span><b>{l.name}</b><span class="small mute">{l.checked ? `Checked by ${l.by}` : l.left ? `${l.left} left` : 'Ready to sign off'}{l.split === 'test' ? ', test photo' : ''}</span></span></button>{/each}</div>
    {#if d}<div class="sign"><input bind:value={d.by} placeholder="Your name" aria-label="Checked by" /><button class="btn go" disabled={!!left || !d.by.trim() || d.checked} onclick={async () => { clearTimeout(timer); if (await store(true)) msg = `${d!.name} is checked` }}>{d.checked ? 'Checked' : 'Sign off'}</button></div>{/if}
    <button class="btn" disabled={!all || !!training} onclick={retrain}><RefreshCw size={16} />{training || 'Retrain the detector'}</button>
    {#if !all}<p class="small mute">Opens when all {list.length} photos are signed off.</p>{/if}
    {#if error}<p class="err small" role="alert">{error}</p>{:else if msg}<p class="small mute" role="status">{msg}</p>{/if}
  </aside>
  {#if d}<div class="bar panel">
    {#if draw}<span class="tip">{draw.length < 3 ? 'Click each corner' : 'Click the first corner to close'}</span><button class="btn go" disabled={draw.length < 3} onclick={finish}>Done <kbd>Enter</kbd></button><button class="btn bare" onclick={() => draw = null}>Cancel</button>
    {:else}<button class="btn go" disabled={sel < 0} onclick={accept}><Check size={16} />Accept <kbd>A</kbd></button><button class="btn bare" disabled={sel < 0} onclick={remove}><Trash2 size={16} />Delete <kbd>D</kbd></button><button class="btn bare" onclick={() => draw = []}><PenTool size={16} />Draw <kbd>N</kbd></button><i></i><button class="btn bare" disabled={!left} onclick={next}>Skip <kbd>S</kbd></button><button class="btn bare sq" aria-label="Undo" title="Undo (Ctrl Z)" disabled={!undo.length} onclick={back}><Undo2 size={16} /></button><button class="btn bare sq" aria-label="Whole photo" title="Whole photo" onclick={fit}><Maximize size={16} /></button>{/if}</div>{/if}
</div>
<style>
  .lb, .photo { position: absolute; inset: 0; overflow: hidden } .photo { background: #cfd9dd } .photo svg { width: 100%; height: 100%; display: block; touch-action: none; cursor: grab } .photo .drawing { cursor: crosshair } .photo circle { cursor: move }
  aside { position: absolute; top: 74px; left: 16px; width: 280px; padding: 20px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px } .list { display: grid; gap: 2px; margin: 2px -8px } .list button { display: flex; gap: 11px; align-items: center; padding: 8px; border-radius: 10px } .list button:hover { background: var(--hover) } .list .on { background: var(--cell-soft) !important } .list span { display: grid } .list b { font-weight: 600 }
  .sign { display: flex; gap: 6px } .sign input { flex: 1; min-width: 0; height: 36px; border: 0; border-radius: 9px; background: var(--hover); padding: 0 12px; outline: 0 } .sign input:focus { background: #fff; box-shadow: inset 0 0 0 1.5px var(--cell) }
  .bar { position: absolute; bottom: 28px; left: 50%; translate: -50% 0; display: flex; align-items: center; gap: 3px; padding: 6px } .bar i { width: 1px; height: 22px; background: var(--line); margin: 0 5px } .tip { padding: 0 14px; font-weight: 550; white-space: nowrap }
</style>

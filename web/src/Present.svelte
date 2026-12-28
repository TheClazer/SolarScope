<!-- A guided demo that drives the real app, and answers to likely questions. -->
<script lang="ts">
  import { fly, slide } from 'svelte/transition'
  import { app, scanPlace, inspect, hold, pct, n0, wait, still } from './lib.svelte'
  import ArrowLeft from '@lucide/svelte/icons/arrow-left'
  import ArrowRight from '@lucide/svelte/icons/arrow-right'
  import ChevronDown from '@lucide/svelte/icons/chevron-down'
  import NotebookText from '@lucide/svelte/icons/notebook-text'
  import X from '@lucide/svelte/icons/x'
  const R = $derived(app.research), rv = $derived(R?.shape.rvce), ct = $derived(R?.shape.connecticut)
  async function ready() {
    app.screen = 'scan'; app.pixel = null; app.picked = null; app.years = false; app.layer = 'none'
    const p = app.presets[0]
    while (app.busy) await wait(100)
    if (!app.scan || Math.abs(app.scan.lat - p.lat) > 1e-6) await scanPlace(p)
    hold(); app.view++
  }
  type Step = { t: string; s: number; say: string; go: () => Promise<void> | void; more?: () => { name: string; go: () => void } }
  const steps: Step[] = $derived([
    { t: 'The problem', s: 45, say: 'Nobody has a full list of rooftop solar. We find it from satellite photos. This is our campus, scanned live: photo, votes, shapes, arrays.', go: async () => { app.screen = 'scan'; app.years = false; await scanPlace(app.presets[0]) } },
    { t: 'One pixel, 30 trees', s: 60, say: 'We measure 20 attributes at every pixel: colour, texture, lines and surroundings. Each cell is one decision tree, and amber means it voted panel. The list is the path through one tree.', go: async () => { await ready(); const a = app.scan?.arrays[0]; if (a) await inspect(...a.peak) } },
    { t: 'Why a second forest', s: 45, say: `The first forest also marks roof edges, shadows and tanks. A second forest looks at each shape and rejects the red ones.${rv ? ` On our test photo, correct detections rose from ${pct(rv.test_one_stage.correct)} to ${pct(rv.test_whole.correct)}.` : ''} It is strict: the red roof near the top has real panels that it missed.`, go: async () => { await ready(); app.stage = 2 } },
    { t: 'Training and overfitting', s: 60, say: 'This tree trained just now on 400 pixels. At depth 20 it memorised them: perfect in training, lower on test photos. Now average 30 different trees.', go: () => { app.screen = 'train'; app.lesson = 'classify'; app.lab = { model: 'Decision Tree', depth: 20, trees: 30, examples: 400, clues: [], criterion: 'gini' } },
      more: () => app.lab.model === 'Random Forest' ? { name: 'Back to one tree', go: () => app.lab.model = 'Decision Tree' } : { name: 'Grow 30 trees', go: () => app.lab.model = 'Random Forest' } },
    { t: 'Clustering and search', s: 60, say: 'K-means groups colours, not panels, so we need labels. We still use it to fill in whole panels. Then hill climbing looks for the best vote threshold and gets stuck. Simulated annealing can escape.', go: () => { app.screen = 'train'; app.lesson = 'cluster'; app.km = { k: 4, method: 'kmeans', seed: 0 } },
      more: () => app.lesson !== 'search' ? { name: 'Climb', go: () => { app.hc = { method: 'hill', start: .1, step: 1, seed: 0 }; app.lesson = 'search' } } : { name: 'Anneal', go: () => app.hc.method = 'anneal' } },
    { t: 'Results and limits', s: 45, say: `Random forest is best at finding whole installations among the ${R ? Object.keys(R.models).length : 7} classifiers. A model must be retrained for each country. Our campus test is one photo, so treat its score with care.`, go: () => { app.screen = 'results'; app.result = 0 },
      more: () => app.result === 6 ? { name: 'Classifiers', go: () => app.result = 0 } : { name: 'Limits', go: () => app.result = 6 } },
  ])
  const qa = $derived(R ? [
    ['Which algorithms did you write yourselves?', 'Decision tree, random forest, bagging, AdaBoost, KNN, logistic regression, naive Bayes, K-means, bisecting K-means, hill climbing and simulated annealing. All are NumPy code in the project’s ml folder. We do not use scikit-learn.'],
    ['Why random forest?', `Its installation F1 of ${R.models['Random Forest'].obj_f1.toFixed(2)} is the best of the ${Object.keys(R.models).length} we compared, it trains on a laptop, and we can show every vote.`],
    ['Why not deep learning?', 'A neural network would probably score higher. We kept to the methods in our syllabus, so we could write each one and explain each decision.'],
    ['How does a tree choose a test?', 'At each node it tries attributes and cut-offs, and keeps the one that lowers impurity most. We use the Gini index. Entropy and classification error can be tried in the Lab.'],
    ['How do you handle overfitting?', 'Limited depth, many trees on random samples, and thresholds chosen on validation photos. Test photos only measure the result.'],
    ['How did you split the data?', 'By whole photo. Neighbouring pixels are nearly identical, so splitting by pixel would leak the answer.'],
    ['How is the second forest trained?', `On ${rv ? n0(rv.training_blobs) : 'about 1,200'} shapes from training photos. Each came from a pixel forest that had not seen that photo, so it learns from realistic mistakes.`],
    ...(ct && rv ? [['Does the second forest always help?', `No. On RVCE installation F1 rises from ${rv.test_one_stage.installation_f1.toFixed(2)} to ${rv.test_whole.installation_f1.toFixed(2)}. In Connecticut it falls from ${ct.test_one_stage.installation_f1.toFixed(2)} to ${ct.test_whole.installation_f1.toFixed(2)}, because more arrays are missed.`]] : []),
    ['What if only part of an array is found?', 'A weaker shape is kept if it lies within 6 m of a detected panel and shares its colour and direction. Then each array grows to matching pixels inside its rectangle.'],
    ['Why does hill climbing get stuck?', 'It only moves to a higher neighbour, so any small bump traps it. Annealing sometimes accepts a worse step, which lets it cross the dip.'],
    ['Why not use K-means alone?', `It groups by colour, and roofs, roads and shadows share colours with panels. Its best pixel F1 on our data was ${R.kmeans.toFixed(2)}.`],
    ['What are precision, recall and F1?', 'Precision: how many detections are real. Recall: how many real panels were found. F1 is their harmonic mean, high only when both are.'],
    ['Why not accuracy?', 'Panels cover a tiny part of the ground. A model that never says panel would look accurate and be useless.'],
    ['Where is the data from?', `Public labelled sets from the USA, China and Germany, plus Esri photos of Bengaluru. AI drafted the Bengaluru outlines${R.labels.some(l => !l.checked) ? ', and we have not finished checking them' : ', and we checked them'}.`],
    ['What is the biggest weakness?', 'Small systems and new places. The Bengaluru detector learned from only three photos.'],
  ] : [])
  const st = $derived(steps[Math.max(app.tour, 0)]), running = $derived(app.tour >= 0), more = $derived(st.more?.())
  let secs = $state(0), total = $state(0), last = -1, asked = $state(-1)
  $effect(() => { if (app.tour < 0) { last = -1; return } const i = app.tour; if (i !== last) { last = i; void steps[i].go() } })
  $effect(() => { if (app.tour < 0) return; secs = 0; const t = setInterval(() => secs++, 1000); return () => clearInterval(t) })
  $effect(() => { if (!running) return; total = 0; const t = setInterval(() => total++, 1000); return () => clearInterval(t) })
  const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
  const step = (d: number) => { const n = app.tour + d; if (n >= steps.length) { app.tour = -1; app.qa = true } else if (n >= 0) app.tour = n }
  function key(e: KeyboardEvent) { if (e.key === 'Escape' && app.qa) app.qa = false; else if (running && (e.key === 'PageDown' || e.key === 'PageUp')) { e.preventDefault(); step(e.key === 'PageDown' ? 1 : -1) } }
</script>
<svelte:window onkeydown={key} />
{#if running}
  <footer transition:slide={{ duration: still ? 0 : 280 }}>
    <div class="segs">{#each steps as s, i}<button aria-label={s.t} aria-current={i === app.tour ? 'step' : undefined} title={s.t} onclick={() => app.tour = i} style:flex={s.s}><i style:width={i < app.tour ? '100%' : i > app.tour ? '0' : `${Math.min(100, secs / s.s * 100)}%`}></i></button>{/each}</div>
    <div class="line"><h2>{st.t}</h2><span class="mute"><span class={{ err: secs > st.s }}>{clock(secs)}</span> / {clock(st.s)}</span><span class="mute">Total {clock(total)}</span>
      <span class="row push"><button class={['btn bare sq', { held: app.notes }]} aria-label="Speaker notes" title="Speaker notes" aria-pressed={app.notes} onclick={() => app.notes = !app.notes}><NotebookText size={17} /></button>{#if more}<button class="btn" onclick={more.go}>{more.name}</button>{/if}<button class="btn sq" aria-label="Previous step" disabled={!app.tour} onclick={() => step(-1)}><ArrowLeft size={17} /></button><button class="btn go" onclick={() => step(1)}>{app.tour < steps.length - 1 ? 'Next' : 'Take questions'}<ArrowRight size={17} /></button></span></div>
    {#if app.notes}<p transition:slide={{ duration: 200 }}>{st.say}</p>{/if}
  </footer>
{/if}
{#if app.qa}<div class="qa panel" role="dialog" aria-label="Questions and answers" transition:fly={{ x: 60, duration: still ? 0 : 300 }}>
  <div class="row"><h2>Questions and answers</h2><button class="btn bare sq push" aria-label="Close" onclick={() => app.qa = false}><X size={17} /></button></div>
  <div class="list">{#each qa as [q, a], i}<div class={{ open: asked === i }}><button aria-expanded={asked === i} onclick={() => asked = asked === i ? -1 : i}>{q}<ChevronDown size={16} /></button>{#if asked === i}<p transition:slide={{ duration: 200 }}>{a}</p>{/if}</div>{/each}</div></div>{/if}
<style>
  footer { position: relative; z-index: 5; background: var(--sheet); box-shadow: 0 -1px 0 var(--line); padding: 0 20px 14px } .segs { display: flex; gap: 4px; margin: 0 -20px } .segs button { height: 14px; padding: 0 0 8px } .segs i, .segs button { display: block } .segs button { background: linear-gradient(var(--line) 5px, transparent 5px) } .segs i { height: 5px; background: var(--sun); transition: width .4s linear }
  .line { display: flex; align-items: center; gap: 18px } footer p { padding-top: 10px; max-width: 110ch; font-size: 15px } .held { background: var(--cell-soft); color: var(--cell) }
  .qa { position: fixed; z-index: 6; right: 16px; top: 74px; bottom: 16px; width: 430px; padding: 18px 12px 12px 20px; display: flex; flex-direction: column; gap: 8px } .list { overflow-y: auto; margin-left: -10px } .list > div { border-radius: 11px; transition: background .2s } .open { background: var(--hover) } .list button { width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 10px; font-weight: 550; border-radius: 11px } .list button:hover { background: var(--hover) } .list :global(svg) { flex: none; color: var(--mute); transition: transform .25s } .open :global(svg) { transform: rotate(180deg) } .list p { padding: 0 34px 14px 10px; color: var(--mute) }
</style>

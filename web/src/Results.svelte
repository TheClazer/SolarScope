<!-- One question per view. The answer is the headline, the chart is the proof. -->
<script lang="ts">
  import { fly } from 'svelte/transition'
  import { app, pct, n0, still, type Stage } from './lib.svelte'
  import Line from './Line.svelte'
  import Seg from './Seg.svelte'
  const R = $derived(app.research)
  const tabs = ['Best classifier', 'Two forests', 'Image sharpness', 'Attributes', 'New places', 'Syllabus', 'Limits']
  let by = $state<'obj_f1' | 'f1' | 'precision' | 'recall'>('obj_f1'), set = $state<'rvce' | 'connecticut'>('rvce'), hot = $state<[number, number] | null>(null)
  const models = $derived(R ? Object.entries(R.models).sort((a, b) => b[1][by] - a[1][by]) : [])
  const site: Record<string, string> = { connecticut: 'Connecticut', bradbury: 'California', jiang_pv08: 'Jiangsu', clark: 'Germany' }, keys = Object.keys(site)
  const cell = (a: string, b: string) => (a === b ? R!.within[a] : R!.transfer[`${a} → ${b}`]) ?? 0
  const sh = $derived(R?.shape[set]), rows = $derived(sh ? ([['Detections that are right', 'correct'], ['Arrays found', 'found'], ['Installation F1', 'installation_f1'], ['Pixel F1', 'pixel_f1']] as [string, keyof Stage][]) : [])
  const group: Record<string, string> = { texture: 'texture', context: 'surroundings', colour: 'colour', geometry: 'lines' }, left = $derived(R?.labels.filter(l => !l.checked).length ?? 0)
  const topics = [['II', 'Hill climbing, simulated annealing', 'Lab, on our own threshold problem'], ['III', 'Decision trees, Gini index, entropy', 'Every tree in both forests'], ['III', 'Overfitting and model selection', 'Lab; detector thresholds chosen on validation photos'], ['IV', 'Random forest', 'The detector itself'], ['IV', 'Bagging, boosting, KNN, naive Bayes, logistic regression', 'Compared on the same photos'], ['V', 'K-means', 'Fills in whole panels after the first forest'], ['V', 'Bisecting K-means, SSE, silhouette, purity, entropy', 'Lab, on the RVCE photo']]
</script>
<div class="res">
  <nav class="panel" aria-label="Results">{#each tabs as t, i}<button class={{ on: app.result === i }} aria-pressed={app.result === i} onclick={() => app.result = i}>{t}</button>{/each}</nav>
  {#if R}<section class="panel">{#key app.result}<div class="in" in:fly={{ y: 14, duration: still ? 0 : 320 }}>
    {#if app.result === 0}
      <h1>Random forest is best at finding installations</h1><p class="mute">Seven classifiers, {R.tiles} unseen photos</p>
      <div class="w"><Seg label="Measure" bind:value={by} items={[['obj_f1', 'Installation F1'], ['f1', 'Pixel F1'], ['precision', 'Pixel precision'], ['recall', 'Pixel recall']]} /></div>
      <div class="bars">{#each Object.keys(R.models) as n (n)}{const i = $derived(models.findIndex(m => m[0] === n))}<div style:top={`${i * 50}px`}><span>{n}</span><span class="bar"><i class={{ top: n === 'Random Forest' }} style:width={pct(R.models[n][by])}></i></span><b>{R.models[n][by].toFixed(2)}</b></div>{/each}</div>
    {:else if app.result === 1}
      <h1>{set === 'rvce' ? 'A second forest removes most false alarms' : 'Here it trades finds for certainty'}</h1><p class="mute">{set === 'rvce' ? `One test photo with ${sh?.test_whole.n_true} arrays. Marked places fall from ${sh?.test_one_stage.n_pred} to ${sh?.test_whole.n_pred}.` : `${sh?.test_images} test photos. Detections are more often right, but more arrays are missed, so installation F1 dips.`}</p>
      <div class="w"><Seg label="Test set" bind:value={set} items={[['rvce', 'RVCE campus'], ['connecticut', 'Connecticut']]} /></div>
      {#if sh}<div class="pairs">{#each rows as [n, k]}{const a = $derived(sh.test_one_stage[k])}{const b = $derived(sh.test_whole[k])}<span>{n}</span><span class="dumb"><i style:left={pct(Math.min(a, b))} style:width={pct(Math.abs(a - b))} class={{ down: b < a }}></i><em class="one" style:left={pct(a)}></em><em class="two" style:left={pct(b)}></em></span><b class="mute">{n.endsWith('F1') ? a.toFixed(2) : pct(a)}</b><b>{n.endsWith('F1') ? b.toFixed(2) : pct(b)}</b>{/each}</div>
        <p class="key small mute"><em class="one"></em>one forest<em class="two"></em>two forests, then completing each array</p>{/if}
    {:else if app.result === 2}
      <h1>Retrain for each satellite</h1><p class="mute">A model trained on sharp photos fails on blurry ones</p>
      <Line x={R.resolution.gsd} xLabel="Metres per pixel" h={390} max={.8} series={[{ name: 'Retrained', color: '#1d5c94', y: R.resolution.retrained }, { name: 'Not retrained', color: '#cf4a2e', y: R.resolution.reused }]} />
      <p class="mute">Pixel F1. Panels under 15 m² stay hard at any sharpness: {pct(Math.min(...R.resolution.small))} to {pct(Math.max(...R.resolution.small))} are found.</p>
    {:else if app.result === 3}
      <h1>Texture matters most</h1><p class="mute">Pixel F1 after retraining without one group of attributes</p>
      <div class="flow">{#each [['All 20', R.clues.all] as [string, number], ...Object.entries(R.clues.without).sort((a, b) => a[1] - b[1]).map(([g, v]) => [`No ${group[g] ?? g}`, v] as [string, number])] as [n, v], i}<span>{n}</span><span class="bar"><i class={{ top: !i }} style:width={pct(v / .6)}></i></span><b>{v.toFixed(2)}</b>{/each}</div>
      <p class="mute">Leaving out the line attributes did not lower this score.</p>
    {:else if app.result === 4}
      <h1>A model rarely works in a new country</h1><p class="mute">Pixel F1. Rows are where it learned, columns are where it was tested.</p>
      <div class="heat" role="table" onmouseleave={() => hot = null}><span></span>{#each keys as b, j}<span class={{ lit: hot?.[1] === j }}>{site[b]}</span>{/each}
        {#each keys as a, i}<span class={{ lit: hot?.[0] === i }}>{site[a]}</span>{#each keys as b, j}{const v = $derived(cell(a, b))}<b role="cell" tabindex="-1" onmouseenter={() => hot = [i, j]} style:background={`color-mix(in oklab, #ffb21a ${Math.round(v * 130)}%, #edf2f6)`}>{v.toFixed(2)}</b>{/each}{/each}</div>
      <p class="mute">So the Bengaluru detector learns from Bengaluru photos.</p>
    {:else if app.result === 5}
      <h1>Where the syllabus shows up</h1>
      <div class="topics">{#each topics as [u, t, w]}<b>Unit {u}</b><span>{t}</span><span class="mute">{w}</span>{/each}</div>
    {:else}
      <h1>What these numbers cannot tell you</h1>
      <ul><li>{left ? `AI drafted the Bengaluru outlines. ${left} of ${R.labels.length} photos still need a person’s check, and Bengaluru scores compare against those drafts.` : 'AI drafted the Bengaluru outlines, and the team then checked them.'}</li>
        <li>The RVCE score rests on one photo with {R.shape.rvce?.test_whole.n_true ?? 17} arrays, which we also looked at during development.</li>
        <li>Peenya and Electronic City were training areas, so scans there look better than a new place would.</li>
        <li>Power and yearly units are estimated from area at 4 units per kW per day.</li>
        <li>The shape forest learned from {n0(R.shape.rvce?.training_blobs ?? 0)} blobs, of which only {R.shape.rvce?.training_blobs_real} were panels.</li></ul>
    {/if}</div>{/key}</section>{/if}
</div>
<style>
  .res { height: 100%; padding: 74px 16px 16px; display: grid; grid-template-columns: 212px minmax(0, 1fr); gap: 16px } nav { align-self: start; padding: 8px; display: grid; gap: 2px } nav button { padding: 9px 12px; border-radius: 9px; font-weight: 550; color: var(--mute); transition: background .15s, color .15s } nav button:hover { background: var(--hover); color: var(--ink) } nav .on { background: var(--ink) !important; color: #fff !important }
  section { overflow-y: auto } .in { max-width: 980px; margin: 0 auto; padding: 46px 40px; display: grid; gap: 12px } h1 { font-size: 36px } .in > p { font-size: 15px } .w { justify-self: start; margin: 14px 0 }
  .bars { position: relative; height: 350px } .bars > div { position: absolute; left: 0; right: 0; transition: top .55s var(--ease) } .bars > div, .flow { display: grid; grid-template-columns: 160px 1fr 50px; align-items: center; gap: 16px; font-size: 15px } .flow { row-gap: 18px; margin: 22px 0 14px } b { font-weight: 600; text-align: right }
  .bar { height: 30px; border-radius: 8px; background: var(--hover) } .bar i { display: block; height: 100%; border-radius: 8px; background: #b4c8d8; transition: width .6s var(--ease) } .bar .top { background: var(--sun) }
  .pairs { display: grid; grid-template-columns: 190px 1fr 50px 50px; gap: 34px 18px; align-items: center; font-size: 15px; margin: 24px 0 16px } .dumb { position: relative; height: 4px; border-radius: 2px; background: var(--line) } .dumb i { position: absolute; height: 100%; background: var(--sun); transition: left .6s var(--ease), width .6s var(--ease) } .dumb .down { background: #dba99c } em { width: 18px; height: 18px; border-radius: 50%; background: var(--ink) } em.one { background: #fff; box-shadow: inset 0 0 0 4px #8ba1b3 } .dumb em { position: absolute; top: -7px; margin-left: -9px; transition: left .6s var(--ease) } .key { display: flex; align-items: center; gap: 7px } .key em { width: 12px; height: 12px } .key em.one { box-shadow: inset 0 0 0 3px #8ba1b3 } .key .two { margin-left: 14px }
  .heat { display: grid; grid-template-columns: 110px repeat(4, 1fr); gap: 5px; align-items: center; margin: 18px 0 10px } .heat span { color: var(--mute); transition: color .15s } .heat span:nth-child(-n + 5) { text-align: center } .heat .lit { color: var(--ink); font-weight: 600 } .heat b { height: 78px; display: grid; place-items: center; border-radius: 11px; font-size: 19px; transition: transform .2s var(--ease) } .heat b:hover { transform: scale(1.04) }
  .topics { display: grid; grid-template-columns: 74px 1.2fr 1fr; margin-top: 16px } .topics > * { padding: 13px 0; border-bottom: 1px solid var(--line); text-align: left } .topics span { padding-right: 20px }
  ul { margin: 16px 0 0; padding: 0; list-style: none; max-width: 68ch; font-size: 16px } li { padding: 15px 0; border-bottom: 1px solid var(--line) }
</style>

<script lang="ts">
  import { onMount, untrack } from 'svelte'
  import { Map as GL, Marker, setWorkerUrl, type GeoJSONSource, type ImageSource } from 'maplibre-gl'
  import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
  import { app, inspect, n0, still, type Pt, type Scan } from './lib.svelte'
  setWorkerUrl(workerUrl)
  let el: HTMLDivElement
  let map = $state.raw<GL | null>(null), failed = $state(false), marks: { id: number; m: Marker }[] = []
  type Quad = [Pt, Pt, Pt, Pt]
  const empty = { type: 'FeatureCollection' as const, features: [] }
  const geo = (s: Scan, [x, y]: Pt): Pt => [s.corners[0][0] + x / s.size * (s.corners[2][0] - s.corners[0][0]), s.corners[0][1] + y / s.size * (s.corners[2][1] - s.corners[0][1])]
  const shapes = (s: Scan, rows: { id: number; rings: Pt[][] }[]) => ({ type: 'FeatureCollection' as const, features: rows.map(r => ({
    type: 'Feature' as const, properties: { id: r.id }, geometry: { type: 'MultiPolygon' as const, coordinates: r.rings.map(g => [g.map(p => geo(s, p))]) } })) })
  const blank = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='
  const room = () => ({ top: 76, bottom: 96, left: 24, right: app.scan ? 404 : 24 })
  onMount(() => {
    let m: GL
    try {
      m = new GL({ container: el, center: [77.5, 12.9231], zoom: 17.1, maxZoom: 21.5, minZoom: 2, attributionControl: { compact: false }, style: { version: 8,
        sources: { base: { type: 'raster', tiles: [location.origin + '/tiles/{z}/{x}/{y}'], tileSize: 256, maxzoom: 19, attribution: 'Imagery: Esri, Maxar, Earthstar Geographics' } },
        layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#cfd9dd' } }, { id: 'base', type: 'raster', source: 'base' }] } })
    } catch { failed = true; return }
    m.dragRotate.disable(); m.touchZoomRotate.disableRotation()
    m.on('load', () => {
      const c: Quad = [[0, .001], [.001, .001], [.001, 0], [0, 0]]
      m.addSource('mask', { type: 'geojson', data: empty }); m.addLayer({ id: 'mask', type: 'fill', source: 'mask', paint: { 'fill-color': '#f2f5f7', 'fill-opacity': .72 } })
      for (const id of ['photo', 'layer']) {
        m.addSource(id, { type: 'image', url: blank, coordinates: c })
        m.addLayer({ id, type: 'raster', source: id, paint: { 'raster-fade-duration': 0, 'raster-opacity': 0, 'raster-opacity-transition': { duration: 700 } } })
      }
      for (const [id, col, fill] of [['rejected', '#cf4a2e', .3], ['arrays', '#ffb21a', .42]] as const) {
        m.addSource(id, { type: 'geojson', data: empty })
        m.addLayer({ id: id + '-fill', type: 'fill', source: id, paint: { 'fill-color': col, 'fill-opacity': 0, 'fill-opacity-transition': { duration: 500 } }, metadata: { fill } })
        m.addLayer({ id: id + '-line', type: 'line', source: id, layout: { 'line-join': 'round' }, paint: { 'line-color': col, 'line-width': 2, 'line-opacity': 0, 'line-opacity-transition': { duration: 500 } } })
      }
      m.addLayer({ id: 'sel', type: 'line', source: 'arrays', filter: ['==', 'id', -1], layout: { 'line-join': 'round' }, paint: { 'line-color': '#fff', 'line-width': 4 } })
      m.addSource('pick', { type: 'geojson', data: empty })
      m.addLayer({ id: 'pick', type: 'circle', source: 'pick', paint: { 'circle-radius': 8, 'circle-color': '#0000', 'circle-stroke-width': 3, 'circle-stroke-color': '#fff' } })
      map = m
    })
    m.on('click', e => {
      const s = app.scan
      if (!s || app.busy) return
      const x = (e.lngLat.lng - s.corners[0][0]) / (s.corners[2][0] - s.corners[0][0]) * s.size, y = (e.lngLat.lat - s.corners[0][1]) / (s.corners[2][1] - s.corners[0][1]) * s.size
      if (x >= 0 && y >= 0 && x < s.size && y < s.size) inspect(x, y)
    })
    const ro = new ResizeObserver(() => m.resize()); ro.observe(el)
    return () => { ro.disconnect(); m.remove() }
  })
  export const centre = () => map ? { lat: map.getCenter().lat, lon: map.getCenter().lng } : null
  export const zoom = (d: number) => map?.zoomTo(map.getZoom() + d, { duration: 250 })
  export function whole() { if (map && app.scan) map.fitBounds([app.scan.corners[3], app.scan.corners[1]], { padding: room(), duration: still ? 0 : 1100 }) }
  let shown = '', lastPhoto = '', lastLayer = ''
  $effect(() => {
    const s = app.scan
    if (!map || !s || shown === s.key) return
    shown = s.key; const [a, b, c, d] = s.corners;
    (map.getSource('mask') as GeoJSONSource).setData({ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [[[-180, 85], [180, 85], [180, -85], [-180, -85], [-180, 85]], [a, b, c, d, a]] } })
    map.getCanvas().style.cursor = 'crosshair'; whole()
  })
  $effect(() => { if (app.view) untrack(whole) })
  const photo = $derived(!app.scan ? '' : app.years && app.frames && app.frame >= 0 ? `/api/scan/${app.scan.key}/history/${app.frame}` : `/api/scan/${app.scan.key}/photo`)
  const layer = $derived(!app.scan || app.years ? 'none' : app.stage === 0 ? app.layer : app.stage === 1 ? 'votes' : 'none')
  $effect(() => {
    if (!map || !app.scan || photo === lastPhoto) return
    lastPhoto = photo; (map.getSource('photo') as ImageSource).updateImage({ url: photo, coordinates: app.scan.corners as Quad }); map.setPaintProperty('photo', 'raster-opacity', 1)
  })
  $effect(() => {
    if (!map || !app.scan) return
    const on = layer !== 'none', url = `/api/scan/${app.scan.key}/layer/${encodeURIComponent(on ? layer : 'votes')}`
    if (url !== lastLayer) { lastLayer = url; (map.getSource('layer') as ImageSource).updateImage({ url, coordinates: app.scan.corners as Quad }) }
    map.setPaintProperty('layer', 'raster-opacity', on ? .9 : 0)
  })
  $effect(() => {
    if (!map) return
    const s = app.scan;
    (map.getSource('arrays') as GeoJSONSource).setData(s ? shapes(s, s.arrays) : empty);
    (map.getSource('rejected') as GeoJSONSource).setData(s ? shapes(s, s.rejected.map(r => ({ id: r.blob, rings: r.rings }))) : empty)
  })
  $effect(() => {
    if (!map) return
    const on = { arrays: app.stage >= 2 && !!app.scan, rejected: app.stage === 2 && !app.years }
    for (const id of ['arrays', 'rejected'] as const) { map.setPaintProperty(id + '-fill', 'fill-opacity', on[id] ? (id === 'arrays' ? (app.years ? 0 : .42) : .3) : 0); map.setPaintProperty(id + '-line', 'line-opacity', on[id] ? 1 : 0) }
  })
  $effect(() => {                                        // area tags that pop up on the arrays
    if (!map) return
    marks.forEach(k => k.m.remove()); marks = []
    const s = app.scan
    if (!s || app.stage !== 3 || app.years) return
    marks = s.arrays.map((a, i) => {
      const b = document.createElement('button'); b.className = 'tag'; b.innerHTML = `<span style="--d:${i * 70}ms">${n0(a.area)} m²</span>`
      b.onclick = e => { e.stopPropagation(); app.pixel = null; app.picked = a.id }; b.onmouseenter = () => app.hover = a.id; b.onmouseleave = () => app.hover = null
      return { id: a.id, m: new Marker({ element: b, anchor: 'bottom', offset: [0, -4] }).setLngLat(geo(s, [a.centre[0], a.bbox[1]])).addTo(map!) }
    })
  })
  $effect(() => { const on = app.hover ?? app.picked; void app.scan; void app.stage; marks.forEach(k => k.m.getElement().classList.toggle('on', k.id === on)); map?.setFilter('sel', ['==', 'id', app.stage === 3 ? on ?? -1 : -1]) })
  $effect(() => {
    if (!map) return
    const s = app.scan, p = app.pixel;
    (map.getSource('pick') as GeoJSONSource).setData(s && p ? { type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: geo(s, [p.x + .5, p.y + .5]) } } : empty)
  })
  $effect(() => {
    const id = app.picked
    if (!map || id === null) return
    const a = app.scan?.arrays.find(a => a.id === id)
    if (a && app.scan) map.easeTo({ center: geo(app.scan, a.centre), zoom: Math.max(map.getZoom(), 19), padding: room(), duration: still ? 0 : 900 })
  })
</script>
<div class="map" bind:this={el}>{#if failed}<p>The map needs graphics acceleration, which is off on this computer. Update the graphics driver and reopen SolarScope.</p>{/if}</div>
<style>
  .map { height: 100%; font: inherit } p { padding: 120px 40px; max-width: 50ch }
  .map :global(.tag) { cursor: pointer; padding: 0 } .map :global(.tag span) { display: block; padding: 3px 9px; border-radius: 8px; background: #fff; box-shadow: 0 2px 8px #0f223359; font-weight: 600; font-size: 12.5px; animation: pop .45s var(--d) cubic-bezier(.3, 1.6, .5, 1) backwards; transition: background .15s, color .15s } .map :global(.tag.on span) { background: var(--ink); color: #fff } .map :global(.tag.on) { z-index: 2 }
  @keyframes -global-pop { from { opacity: 0; transform: translateY(8px) scale(.6) } }
</style>

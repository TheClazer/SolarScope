export type Pt = [number, number]
export interface Why { name: string; value: number; panels: number; others: number }
export interface Arr { id: number; blobs: number[]; area: number; kw: number; units: number; vote: number; facing: { bearing: number; name: string } | null
  centre: Pt; peak: Pt; bbox: [number, number, number, number]; rings: Pt[][]; why: Why[]; fixed: boolean }
export interface Rej { blob: number; area: number; vote: number; rings: Pt[][]; why: Why[] }
export interface Scan { key: string; name: string; lat: number; lon: number; size: number; corners: Pt[]; captured: string | null
  arrays: Arr[]; rejected: Rej[]; cut: number; proposed: number; votes: number[]; pixels: number }
export interface Pixel { x: number; y: number; vote: number; threshold: number; trees: number[]; tree: number; leaf: number
  path: { clue: string; yes: boolean; value: number; cut: number; panel: number }[]
  clues: { name: string; group: string; pct: number; panel: number; other: number }[]
  blob: { id: number; vote: number; kept: boolean; cut: number; trees: number[]; why: Why[]; neighbour: boolean } | null; added: boolean }
export interface TNode { n: number; p: number; test?: string; cut?: number; yes?: TNode; no?: TNode }
export interface Score { tp: number; fp: number; fn: number; tn: number; precision: number; recall: number; f1: number }
export interface Trained { model: string; seconds: number; examples: number; checked: number; train: Score; check: Score
  curve: { depth: number; train: number; check: number; test: number }[] | null; root?: { name: string; gain: number }[]
  selection?: { name: string; depth: number; leaves: number; estimate: number; test: number }[]; tree?: TNode; map?: { n: number; p: number[]; points: [number, number, number][] } }
export interface Stage { pixel_f1: number; found: number; correct: number; installation_f1: number; n_true: number; n_pred: number }
export interface ShapeRes { training_blobs: number; training_blobs_real: number; test_images: number; test_one_stage: Stage; test_whole: Stage; importance: Record<string, number> }
export interface LabelStat { area: string; name: string; split: string; checked: boolean; by: string; shapes: number; left: number }
export interface Research { models: Record<string, { precision: number; recall: number; f1: number; obj_recall: number; obj_precision: number; obj_f1: number }>
  tiles: number; resolution: Record<'gsd' | 'retrained' | 'reused' | 'found' | 'small' | 'large', number[]>
  clues: { names: string[]; groups: string[]; importance: number[]; all: number; without: Record<string, number> }
  within: Record<string, number>; transfer: Record<string, number>; kmeans: number
  shape: { connecticut: ShapeRes | null; rvce: ShapeRes | null }; labels: LabelStat[]; live_models: string[] }
export interface Clustered { k: number; method: string; seed: number; colours: number[][]; panel_share: number; steps: { sse: number; centroids: number[][] }[]; points: number[][]; labels: number[][]
  choose: { k: number; sse: number; silhouette: number }[]; validity: { cohesion: number; separation: number }; proximity: { n: number; s: number[] }
  clusters: { cluster: number; share: number; precision: number; recall: number; f1: number; entropy: number; purity: number }[] }
export interface Searched { x: number[]; f: number[]; photos: number; paths: number[][]; found: number; best: number; looked: number }

export async function api<T>(path: string, body?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch('/api/' + path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  } catch { throw new Error('SolarScope’s engine is not answering. Close the window and open the app again.') }
  const d = await r.json()
  if (!r.ok) throw new Error(d.error ?? 'Something went wrong.')
  return d
}
interface Job { say: string; done: boolean; error: string | null; result: unknown }
export async function job<T>(path: string, body: unknown, say: (t: string) => void): Promise<T> {
  const { job } = await api<{ job: string }>(path, body)
  for (;;) {
    const j = await api<Job>('job/' + job)
    say(j.say)
    if (j.error) throw new Error(j.error)
    if (j.done) return j.result as T
    await wait(250)
  }
}
export const wait = (ms: number) => new Promise(r => setTimeout(r, ms))
export const pct = (x: number) => Math.round(x * 100) + '%'
export const n0 = (x: number) => Math.round(x).toLocaleString('en-IN')
export const message = (e: unknown) => e instanceof Error ? e.message : String(e)

export type Screen = 'scan' | 'train' | 'results' | 'labels'
export const app = $state({
  screen: 'scan' as Screen, tour: -1, result: 0, view: 0, qa: false,
  research: null as Research | null, presets: [] as { name: string; lat: number; lon: number }[],
  scan: null as Scan | null, busy: '', error: '', stage: 3,       // stage: 0 photo, 1 votes, 2 all proposals, 3 result
  layer: 'none', years: false, hover: null as number | null, notes: false, picked: null as number | null, pixel: null as Pixel | null,
  frames: null as { i: number; date: string }[] | null, frame: -1,
  lab: { model: 'Decision Tree', depth: 4, trees: 30, examples: 1000, clues: [] as string[], criterion: 'gini' },
  lesson: 'classify' as 'classify' | 'cluster' | 'search',
  km: { k: 4, method: 'kmeans', seed: 0 }, hc: { method: 'hill' as 'hill' | 'restart' | 'anneal', start: .1, step: 1, seed: 0 },
})
let turn = 0
export const still = matchMedia('(prefers-reduced-motion: reduce)').matches
export async function scanPlace(q: { text?: string; lat?: number; lon?: number; name?: string }) {
  const mine = ++turn
  Object.assign(app, { error: '', busy: 'Starting', picked: null, pixel: null, frames: null, frame: -1, layer: 'none', years: false })
  try {
    const s = await job<Scan>('scan', q, t => { if (mine === turn) app.busy = t })
    if (mine !== turn) return
    app.stage = 0; app.scan = s; app.busy = ''
    for (const [st, ms] of [[0, 1300], [1, 1800], [2, 1800], [3, 0]] as const) {      // walk through the four steps once
      app.stage = st
      await wait(still ? 0 : ms)
      if (mine !== turn || app.stage !== st) return                                     // the person took over
    }
  } catch (e) { if (mine === turn) app.error = message(e) }
  if (mine === turn) app.busy = ''
}
export const hold = () => { if (!app.busy) turn++ }                // stops the automatic walk through the steps
export async function inspect(x: number, y: number) {
  if (!app.scan) return
  hold()
  const key = app.scan.key
  try { const p = await api<Pixel>(`scan/${key}/pixel?x=${Math.round(x)}&y=${Math.round(y)}`); if (app.scan?.key === key) { app.pixel = p; app.picked = null; app.stage = Math.max(app.stage, 1) } }
  catch (e) { app.error = message(e) }
}
export async function change(path: 'fix' | 'cut', body: unknown) {
  if (!app.scan) return
  try { app.scan = await api<Scan>(`scan/${app.scan.key}/${path}`, body); app.picked = null }
  catch (e) { app.error = message(e) }
}
export async function loadResearch() { app.research = await api<Research>('research') }

export async function loadYears() {
  if (!app.scan) return
  const key = app.scan.key
  app.years = true
  if (app.frames) return
  try {
    const f = await job<{ i: number; date: string }[]>(`scan/${key}/history`, undefined, () => {})
    if (app.scan?.key === key) { app.frames = f; app.frame = f.length - 1 }
  } catch (e) { app.error = message(e); app.years = false }
}
export const when = (d: string | null) => d ? new Date(d).toLocaleDateString('en-IN', { month: 'short', year: 'numeric' }) : 'undated'
export const fmt = (x: number) => Math.abs(x) >= 10 ? x.toFixed(0) : x.toFixed(2)

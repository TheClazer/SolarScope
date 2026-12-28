// Builds the slides:  NODE_PATH=<folder with pptxgenjs> node docs/make_deck.js <image folder> <output.pptx>
const pptxgen = require('pptxgenjs'), fs = require('fs'), path = require('path')
const root = path.join(__dirname, '..'), [img, out] = process.argv.slice(2)
const J = n => JSON.parse(fs.readFileSync(path.join(root, 'results', n + '.json')))
const R = J('shape_rvce'), C = J('shape_connecticut'), M = J('e1_connecticut').models
const pct = x => Math.round(x * 100) + '%', f2 = x => x.toFixed(2), I = n => path.join(img, n)
const ink = '0F2233', mute = '5C6F80', line = 'DFE6EB', cell = '1D5C94', sun = 'FFB21A', pale = 'F2F5F7'
const p = new pptxgen(); p.layout = 'LAYOUT_WIDE'; p.title = 'SolarScope'; p.author = 'Rayyan Shaikh, Pooja Nagesh, Aiman Suhana'
p.theme = { headFontFace: 'Segoe UI Semibold', bodyFontFace: 'Segoe UI' }
p.defineSlideMaster({ title: 'PAGE', background: { color: 'FFFFFF' }, slideNumber: { x: 12.2, y: 6.98, w: .55, h: .3, fontSize: 11, color: mute, align: 'right' },
  objects: [{ placeholder: { options: { name: 'title', type: 'title', x: .6, y: .45, w: 12.1, h: .8, fontFace: 'Segoe UI Semibold', fontSize: 32, color: ink, align: 'left', valign: 'middle', margin: 0 }, text: '' } }] })
p.defineSlideMaster({ title: 'COVER', background: { color: 'FFFFFF' }, objects: [{ placeholder: { options: { name: 'title', type: 'title', x: .6, y: 1.35, w: 6.1, h: 2.5, fontFace: 'Segoe UI Semibold', fontSize: 34, color: ink, align: 'left', valign: 'top', margin: 0 }, text: '' } }] })
const T = (s, t, x, y, w, h, o = {}) => s.addText(t, { x, y, w, h, fontSize: 16, color: ink, margin: 0, valign: 'top', fontFace: 'Segoe UI', ...o })
const page = (title, notes) => { const s = p.addSlide({ masterName: 'PAGE' }); s.addText(title, { placeholder: 'title' }); s.addNotes(notes); return s }
const table = (s, rows, x, y, w, colW, rowH, size = 15) => s.addTable(rows.map((r, i) => r.map((c, j) => ({ text: String(c), options: { fontSize: size, fontFace: 'Segoe UI', bold: !!i && !j, color: i ? ink : mute, valign: 'middle', border: [{ type: 'none' }, { type: 'none' }, { pt: 1, color: line }, { type: 'none' }], margin: [0, .1, 0, 0] } }))), { x, y, w, colW, rowH })

let s = p.addSlide({ masterName: 'COVER' })
s.addImage({ path: I('cover.png'), x: 7.2, y: 0, w: 6.13, h: 7.5, sizing: { type: 'cover', w: 6.13, h: 7.5 }, altText: 'RVCE campus from above with detected solar arrays in amber' })
T(s, 'SolarScope', .6, .7, 6, .45, { fontSize: 20, bold: true, color: cell })
s.addText('Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images', { placeholder: 'title' })
T(s, [['Rayyan Shaikh', '1RV24CY044'], ['Pooja Nagesh', '1RV24CY038'], ['Aiman Suhana', '1RV25CY400']].map(([n, u], i) => ({ text: `${n}  ${u}`, options: { breakLine: i < 2 } })), .6, 4.4, 6, 1.1, { fontSize: 18 })
T(s, 'Guide: Prof. Mekhala Vinod Purohit, Assistant Professor\nArtificial Intelligence and Machine Learning (IS353IA), RV College of Engineering', .6, 5.75, 6.2, .8, { fontSize: 14, color: mute })
T(s, 'Photo: RVCE campus. Amber: detected panels. Imagery: Esri, Maxar, Earthstar Geographics.', .6, 6.95, 6.3, .3, { fontSize: 11, color: mute })
s.addNotes('20 seconds. Nobody has a full list of rooftop solar panels. Power companies need it to plan the grid, and cities need it to track solar schemes. Our project finds panels in satellite photos and measures them. This is our own campus.')

s = page('From a satellite photo to measured arrays', '40 seconds. We measure 20 attributes at every pixel. Thirty decision trees vote on each pixel. That marks too much, so K-means fills in objects and a second random forest judges each shape. Red shapes were rejected. Last, we complete partly found arrays and report area, power and direction.')
;[['Photo', 'Each pixel covers about 30 cm. We compute 20 attributes for it.'], ['Votes', '30 decision trees vote. Yellow means more trees said panel.'], ['Shapes', 'A second forest checks each shape. Red ones are rejected.'], ['Arrays', 'Partly found arrays are completed, then measured.']].forEach(([h, t], i) => {
  const x = .6 + i * 3.09
  s.addImage({ path: I(`p${i + 1}.png`), x, y: 1.65, w: 2.85, h: 2.85, altText: h })
  T(s, h, x, 4.7, 2.85, .4, { fontSize: 20, bold: true }); T(s, t, x, 5.15, 2.8, 1.1, { fontSize: 15, color: mute })
})
T(s, 'All algorithms are our own NumPy code. We do not use scikit-learn. Imagery: Esri, Maxar, Earthstar Geographics.', .6, 6.6, 11, .3, { fontSize: 13, color: mute })

s = page('AIML techniques from the syllabus', '30 seconds, then switch to the app and press Present. Point at decision trees and random forest: they are the detector. The others are compared or shown live in the Lab.')
table(s, [['Unit', 'Technique', 'Where we use it'],
  ['II', 'Hill climbing, random restarts, simulated annealing', 'Lab: search for the best vote threshold'],
  ['III', 'Decision trees, Gini index, entropy', 'Every tree in both forests'],
  ['III', 'Overfitting, validation, model selection', 'Lab: live training; detector settings chosen on validation photos'],
  ['IV', 'Random forest', 'The detector: one for pixels, one for shapes'],
  ['IV', 'Bagging, AdaBoost, KNN, naive Bayes, logistic regression', 'Compared on the same photos'],
  ['V', 'K-means, bisecking K-means, cluster evaluation', 'Fills in panels; Lab: why clusters alone are not enough']], .6, 1.6, 12.1, [.9, 5.6, 5.6], .68)

s = page('Random forest finds installations best', 'After the demo, or if asked about results. The chart compares seven classifiers on unseen Connecticut photos. The table shows our campus. The second forest makes detections more often right but misses more arrays. In Connecticut it did not improve installation F1.')
const names = Object.keys(M).sort((a, b) => M[a].pooled.obj_f1 - M[b].pooled.obj_f1)
s.addChart(p.charts.BAR, [{ name: 'Installation F1', labels: names, values: names.map(n => +M[n].pooled.obj_f1.toFixed(3)) }], { x: .5, y: 1.75, w: 5.9, h: 4.7, barDir: 'bar', barGapWidthPct: 45, chartColors: names.map(n => n === 'Random Forest' ? sun : 'B9C9D6'), showValue: true, dataLabelFormatCode: '0.00', dataLabelFontSize: 13, dataLabelColor: ink, catAxisLabelFontSize: 13, catAxisLabelColor: ink, valAxisHidden: true, valGridLine: { style: 'none' }, valAxisMinVal: 0, valAxisMaxVal: .8, showLegend: false, catAxisLineShow: false })
T(s, 'Installation F1 on 30 unseen Connecticut photos', .6, 1.45, 5.8, .35, { fontSize: 14, color: mute })
T(s, `RVCE campus, one test photo with ${R.test_whole.n_true} arrays`, 6.9, 1.45, 5.8, .35, { fontSize: 14, color: mute })
const a = R.test_one_stage, b = R.test_two_stage, c = R.test_whole
table(s, [['', 'One forest', 'Shape check', 'Completion'], ['Arrays found', ...[a, b, c].map(r => pct(r.found))], ['Detections correct', ...[a, b, c].map(r => pct(r.correct))], ['Installation F1', ...[a, b, c].map(r => f2(r.installation_f1))], ['Pixel F1', ...[a, b, c].map(r => f2(r.pixel_f1))]], 6.9, 1.95, 5.8, [2.05, 1.15, 1.35, 1.25], .6, 14)
T(s, `In Connecticut the shape check lowered installation F1 from ${f2(C.test_one_stage.installation_f1)} to ${f2(C.test_two_stage.installation_f1)}; with completion it is ${f2(C.test_whole.installation_f1)}. It helps most where false alarms are common.`, 6.9, 5.25, 5.7, 1.1, { fontSize: 15 })

s = page('What it cannot do yet', 'Leave this slide up during questions. Say the label point yourself before someone asks.')
;[['The labels need checking', 'AI drafted the Bengaluru outlines. The team has not finished checking them, and the scores compare against them.'],
  ['The campus test is small', `It is one photo with ${c.n_true} arrays, and we looked at it during development.`],
  ['It misses about half the campus arrays', 'Small panels, such as those on the red roof, are often rejected.'],
  ['It needs local training', 'Models trained in the USA and Germany found none of the RVCE arrays.']].forEach(([h, t], i) => { T(s, h, .6, 1.65 + i * 1.12, 4.6, .8, { fontSize: 18, bold: true }); T(s, t, 5.4, 1.67 + i * 1.12, 7.2, .8, { color: mute }) })
s.addShape(p.shapes.RECTANGLE, { x: .6, y: 6.02, w: 12.1, h: .75, fill: { color: 'FFF2D6' } })
T(s, 'Next: check the labels, retrain, and test on new parts of Bengaluru.', .85, 6.02, 11.6, .75, { fontSize: 17, valign: 'middle' })
p.writeFile({ fileName: out }).then(() => console.log('saved', out))

# SolarScope

**Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images**

AIML project (IS353IA), RV College of Engineering. Rayyan Shaikh (1RV24CY044), Pooja Nagesh (1RV24CY038),
Aiman Suhana (1RV25CY400). Guide: Prof. Mekhala Vinod Purohit.

SolarScope finds solar panels in a satellite photo, outlines each array, and estimates its area, power and direction.
The machine learning is written from scratch in NumPy, and the app shows how each decision was made.

[![A frame from the demo video: every pixel rises by its votes](docs/demo/preview.gif)](docs/demo/SolarScope_Demo.mp4)

**[Watch the demo video](docs/demo/SolarScope_Demo.mp4)** (1 min 40 s, with sound). New to the project? Read the three-page [team briefing](docs/SolarScope_Team_Briefing.pdf).

![RVCE campus after a scan](docs/screenshots/map.png)
*RVCE campus after a scan. Amber shapes are detected arrays. Imagery: Esri, Maxar, Earthstar Geographics, and the GIS
User Community.*

## How it works

1. **Measure.** Compute 20 attributes at every 30 cm pixel: colour, texture, lines and contrast with the surroundings.
2. **Vote.** A random forest of 30 decision trees votes on each pixel.
3. **Fill.** K-means groups similar colours, so a detection covers its whole object.
4. **Check the shape.** A second random forest of 80 trees judges each blob by 20 shape measurements.
5. **Complete.** A weaker blob is kept if it is within 6 m of a detected panel with the same colour and direction. Each
   array then grows to matching pixels inside its rectangle.
6. **Report.** Rows within 3 m form one array, with its area, estimated power (0.2 kW per m²) and direction.

## AIML techniques

| Syllabus unit | Technique | Where it is used |
|---|---|---|
| II | Hill climbing, random restarts, simulated annealing | Lab: search for the best vote threshold |
| III | Decision trees, Gini index, entropy, overfitting, model selection | Both forests; the Lab trains trees live; thresholds are chosen on validation photos |
| IV | Random forest | The detector: once for pixels, once for shapes |
| IV | Bagging, AdaBoost, KNN, naive Bayes, logistic regression | Compared on the same photos |
| V | K-means, bisecting K-means, SSE, silhouette, purity | Fills in panels; Lab: why clustering alone is not enough |

![The Lab](docs/screenshots/lab_tree.png)
*The Lab trains a model on real pixels while you watch.*

## Run it

```
run.bat                     (or: python run.py)
```

The trained models and the Bengaluru satellite photos are **not in this repository**. A fresh clone needs the `models/`
and `cache/` folders from a team member's copy. `python run.py
--classic` opens the older interface.

| Path | What |
|---|---|
| `solarscope/ml/` | The algorithms: trees, forests, boosting, KNN, naive Bayes, logistic regression, K-means, local search |
| `solarscope/shape.py`, `scan.py` | Shape check, array completion, and one full scan |
| `web/` | Interface (Svelte, TypeScript, MapLibre), shown in a PySide6 desktop window. After editing: `npm install`, `npm run build` |
| `tests/` | `python -m unittest discover tests` |
| `results/`, `figures/` | Experiment results (JSON) and figures |
| `docs/` | Team briefing, IEEE-style paper (Word and LaTeX), project reports |
| `build_exe.bat` | Builds `dist\SolarScope\SolarScope.exe` |

## Results

Scores on test photos. *Found* is the share of real arrays detected. *Correct* is the share of detections that are real.

| | Found | Correct | Installation F1 | Pixel F1 |
|---|---|---|---|---|
| RVCE, pixel forest only | 71% | 12% | 0.20 | 0.42 |
| RVCE, plus shape check | 47% | 57% | 0.52 | 0.50 |
| RVCE, plus completion (the app) | 47% | 60% | 0.53 | 0.54 |
| Connecticut, pixel forest only | 71% | 62% | 0.66 | 0.46 |
| Connecticut, plus shape check | 49% | 88% | 0.63 | 0.43 |
| Connecticut, plus completion | 50% | 87% | 0.64 | 0.60 |

The RVCE test is one photo with 17 arrays, also seen during development. Its outlines, like all the Bengaluru ones,
were **drafted by AI and are not yet checked by the team**. The shape check removes most false alarms but also rejects
some real panels.

| Experiment | Result |
|---|---|
| E1 · 7 classifiers at 30 cm (Connecticut) | Tree ensembles win: bagging pixel F1 0.57, random forest installation F1 0.66; naive Bayes worst (correlated features) |
| E2 · 30 → 120 cm per pixel | Retrained for each resolution, most installations are still found at 0.8 m; small systems (<15 m²) are the hardest everywhere. A 30 cm detector applied to 80 cm imagery **without retraining** collapses (pixel F1 0.20): train for the sensor |
| E3 · transfer | Works within a source (real Gaofen-2 satellite: pixel F1 0.72) but fails across regions (≤ 0.15) |
| E4 · ablation | Texture is the most important evidence at both 30 cm and 80 cm |
| E5 · K-means | Unsupervised clusters do not isolate panels (best-cluster F1 0.15) |
| E6 · corrections | 200 correction clicks do not repair a foreign detector; local training data is needed |
| Bengaluru | Detectors trained in the USA and Germany find none of the RVCE arrays, so the app uses one trained on three other Bengaluru areas |

## Data

![Dataset samples](data/samples.jpg)

The repository holds the full Connecticut set (87 photos) and samples of the other three. [data/README.md](data/README.md) lists what is
included, with licences and credits. The full downloads are about 6 GB.

| Dataset | GSD | Licence | Where |
|---|---|---|---|
| Connecticut (SolarMapper) | 0.30 m | CC BY 4.0 | figshare 18982199 → `data/raw/connecticut/` |
| Modesto (Bradbury et al.) | 0.30 m | CC0 | figshare 3385789 + labels 3385780 → `data/raw/bradbury/` |
| Jiang et al. PV08 (Gaofen-2) | 0.80 m | CC BY 4.0 | zenodo 5171712 (PV08.z01, .z02, .zip; extract with 7-Zip into `data/raw/jiang/extracted/`) |
| Clark & Pacifici (WorldView-3) | 0.31 m | labels CC BY 4.0, imagery CC BY-NC 4.0 | labels figshare 22081091; image chips via Vantor's solar-panel sample form → `data/raw/clark/` (extract `image_chips/image_chips_native`, unzip `labels.zip` into `labels/`) |

`bash data/download.sh` fetches the open sets (figshare sometimes refuses automated downloads; retry or use the browser).

## Reproduce

```
python -m solarscope.experiments        # E1–E6 (about 2–3 h on a laptop; features cached in cache/)
python -m solarscope.figures            # figures/
python -m solarscope.train_shape rvce    # shape forest (also: connecticut)
python docs/rvce_case.py                # Bengaluru case study (needs data/raw/rvce/)
python docs/make_brief.py               # team briefing (PDF)
python docs/make_docs.py                # paper (Word + LaTeX) + report; numbers are read from results/
```

The Bengaluru case study uses Esri World Imagery (zoom 19) of the RVCE campus, Peenya, Electronic City and
Whitefield, with AI-drafted panel outlines that the team checks in the app's *Labels* screen. The raw imagery is not in the repository; the figures and screenshots
that show parts of it carry the attribution below.

**Imagery attribution (Bengaluru):** Esri, Maxar, Earthstar Geographics, and the GIS User Community.

**Imagery attribution (WorldView-3 chips):** © 2023 Maxar Technologies. This imagery is provided under the Creative Commons Attribution-NonCommercial 4.0 International Public License. (https://creativecommons.org/licenses/by-nc/4.0/legalcode#s3a1Ai)

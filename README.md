# SolarScope

**Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images**
AIML project (IS353IA), RV College of Engineering — Rayyan Shaikh (1RV24CY044), Pooja Nagesh (1RV24CY038),
Aiman Suhana (1RV25CY400). Guide: Prof. Mekhala Vinod Purohit.

SolarScope looks at a satellite image, marks every solar panel installation it can find, counts them and estimates
their area and power capacity. It explains each decision and learns from corrections. Behind it is one research
question: **how sharp does the satellite image have to be?**

![Overview screen](docs/screenshots/overview.png)
*Overview: the project in one page, for a first-time viewer.*

![Live detection on the RVCE campus](docs/screenshots/detect.png)
*Live detection on the RVCE campus, Bengaluru: panels found (amber), the team's outlines (green), the result, and the
reason behind one decision in plain words (all 20 clues one click away). Imagery: Esri, Maxar, Earthstar Geographics,
and the GIS User Community.*

![Explore: any place on Earth](docs/screenshots/explore.png)
*Explore: type any place; SolarScope downloads today's satellite photo of a 300 × 300 m square, finds the arrays and
reads which way each one faces.*

![Time machine](docs/screenshots/explore_then.png)
*Time machine: the same spot in January 2018, with today's panels outlined. Dragging back to January 2017 shows bare
roofs. Imagery: Esri World Imagery Wayback.*

![Resolution study](docs/screenshots/resolution.png)
*Resolution study: the same rooftops at 80 cm, with a detector retrained for that sharpness (left) and the 30 cm
detector reused (right).*

## What is in here

| Path | What |
|---|---|
| `run.bat` / `python run.py` | The desktop app: **Overview**, **Live detection** (place, satellite sharpness, classifier, *Why here?*, click-to-correct), **Explore** (any place on Earth, panel direction, time machine over Esri Wayback photos since 2014), **Resolution study** and **Lab** |
| `solarscope/` | Data loaders, ground-scale features, from-scratch classifiers (`ml/`), detection, experiments, figures, UI |
| `results/` | Experiment results (JSON) |
| `figures/` | Figures used by the paper, report and Lab |
| `docs/SolarScope_Paper.docx/.pdf` | IEEE-style research paper (Word) |
| `docs/latex/` | The same paper in IEEEtran LaTeX (compile on Overleaf) |
| `docs/SolarScope_Report.docx/.pdf` | Project report |
| `build_exe.bat` | Builds `dist\SolarScope\SolarScope.exe` |

## Key findings (unseen test tiles)

| Experiment | Result |
|---|---|
| E1 · 7 classifiers at 30 cm (Connecticut) | Tree ensembles win: bagging pixel F1 0.57, random forest installation F1 0.66; naive Bayes worst (correlated features) |
| E2 · 30 → 120 cm per pixel | Retrained for each resolution, most installations are still found at 0.8 m; small systems (<15 m²) are the hardest everywhere. A 30 cm detector applied to 80 cm imagery **without retraining** collapses (pixel F1 ≈ 0.3) — train for the sensor |
| E3 · transfer | Works within a source (real Gaofen-2 satellite: pixel F1 0.72) but fails across regions (≤ 0.15) |
| E4 · ablation | Texture is the most important evidence at both 30 cm and 80 cm |
| E5 · K-means | Unsupervised clusters do not isolate panels (best-cluster F1 0.15) |
| E6 · corrections | 200 correction clicks do not repair a foreign detector; local training data is needed |
| Bengaluru case study | On the RVCE campus (17 installations), detectors trained in the USA and Germany find none; one trained on three other Bengaluru areas, with object-based fill, finds 59% (only 10% of its detections are real panels; small test, labels drawn by the team) |

## Data (not in the repository; ~4 GB)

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
python docs/rvce_case.py                # Bengaluru case study (needs data/raw/rvce/)
python docs/make_docs.py                # paper (Word + LaTeX) + report; numbers are read from results/
```

The Bengaluru case study uses Esri World Imagery (zoom 19) of the RVCE campus, Peenya, Electronic City and
Whitefield, with panel outlines drawn by the team. The raw imagery is not in the repository; the figures and screenshots
that show parts of it carry the attribution below.

**Imagery attribution (Bengaluru):** Esri, Maxar, Earthstar Geographics, and the GIS User Community.

**Imagery attribution (WorldView-3 chips):** © 2023 Maxar Technologies. This imagery is provided under the Creative Commons Attribution-NonCommercial 4.0 International Public License. (https://creativecommons.org/licenses/by-nc/4.0/legalcode#s3a1Ai)

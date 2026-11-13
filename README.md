# SolarScope

**Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images**
AIML project (IS353IA), RV College of Engineering — Pooja Nagesh (1RV24CY038), Rayyan Shaikh (1RV24CY044),
Aiman Suhana (1RV25CY400). Guide: Prof. Mekhala Vinod Purohit.

SolarScope finds solar panel installations in very-high-resolution overhead imagery with interpretable,
from-scratch machine learning, and asks a research question: **how sharp must satellite imagery be?**

![Detect screen: 97 installations found on a Connecticut test tile at 30 cm](docs/screenshots/detect.png)
*Detect: panels found on an unseen 30 cm test tile, with count, area, estimated capacity and accuracy against the human labels.*

![Why here? panel explaining one detection](docs/screenshots/why.png)
*Why here?: click any spot to see which clues (colour, texture, geometry, context) made the model call it a panel.*

![Lab screen: the resolution study](docs/screenshots/lab.png)
*Lab: the resolution study, i.e. how detection holds up from 30 cm to 120 cm per pixel, with and without retraining.*

## What is in here

| Path | What |
|---|---|
| `run.bat` / `python run.py` | The desktop app: **Detect** (scenes, satellite-resolution slider, classifier, *Why here?*, click-to-correct) and **Lab** (all figures) |
| `solarscope/` | Data loaders, ground-scale features, from-scratch classifiers (`ml/`), detection, experiments, figures, UI |
| `results/` | Experiment results (JSON) |
| `figures/` | Figures used by the paper, report and Lab |
| `docs/SolarScope_Paper.docx/.pdf` | IEEE-style research paper |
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
python docs/make_docs.py                # paper + report (numbers are read from results/)
```

**Imagery attribution (WorldView-3 chips):** © 2023 Maxar Technologies. This imagery is provided under the Creative Commons Attribution-NonCommercial 4.0 International Public License. (https://creativecommons.org/licenses/by-nc/4.0/legalcode#s3a1Ai)

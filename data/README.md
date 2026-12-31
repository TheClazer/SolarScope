# Dataset images

![One row per dataset, with the labelled panels in amber](samples.jpg)

*Top to bottom: Connecticut, Modesto, Gaofen-2 satellite (China), WorldView-3 satellite (Germany). Amber marks the labels.*

| Folder | What is here | Full set | Licence |
|---|---|---|---|
| `raw/connecticut/` | **All 87 photos** with panel masks, 0.30 m per pixel | complete | CC BY 4.0 |
| `samples/modesto/` | 12 crops of 800 × 800 pixels with masks, 0.30 m | 20 photos, 1.4 GB | CC0 |
| `samples/jiang_pv08/` | 40 photos with masks, 0.80 m (20 ground, 20 rooftop) | 763 photos | CC BY 4.0 |
| `samples/worldview3/` | 24 image chips with box labels, 0.31 m | 2,542 chips, 1.3 GB | imagery CC BY-NC 4.0, labels CC BY 4.0 |
| `raw/rvce/` | Outlines only, for four Bengaluru areas | photos not included | outlines are our own files |

The large sets are samples because GitHub is not made for several gigabytes of images. `bash data/download.sh` fetches
the open sets in full, and `python data/make_samples.py` shows how the samples were picked (at random, among photos with panels for Modesto).

The Connecticut photos sit where the code looks for them, so a fresh clone finds them without extra downloads.

**Bengaluru.** The satellite photos of RVCE, Peenya, Electronic City and Whitefield come from Esri World Imagery.
Unlike the sets above, they have no open licence, so they are not shared here. The outlines (`labels.json` and `train/*.json`) were drafted by AI and are not yet checked by the team.

## Credits

- **Connecticut (SolarMapper).** figshare 18982199, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Files unchanged. Dataset: W. Hu et al., 2022. Method: J. M. Malof et al., "Mapping solar array location, size, and capacity using deep learning and overhead imagery", arXiv:1902.10895, 2019.
- **Modesto.** K. Bradbury et al., "Distributed solar photovoltaic array location and extent dataset for remote sensing object identification", *Scientific Data* 3, 160106, 2016. figshare 3385780, CC0. Cropped, saved as JPEG, and masks drawn from the published polygons.
- **Jiang PV08.** H. Jiang et al., "Multi-resolution dataset for photovoltaic panel segmentation from satellite and aerial imagery", *Earth System Science Data* 13, 5389–5401, 2021. zenodo 5171712, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Photos converted from BMP to JPEG, labels to PNG.
- **WorldView-3.** C. N. Clark and F. Pacifici, "A solar panel dataset of very high resolution satellite imagery to support the Sustainable Development Goals", *Scientific Data* 10, 636, 2023. Labels: figshare 22081091, CC BY 4.0, unchanged. Chips converted from TIFF to JPEG.
  © 2023 Maxar Technologies. This imagery is provided under the Creative Commons Attribution-NonCommercial 4.0 International Public License. (https://creativecommons.org/licenses/by-nc/4.0/legalcode#s3a1Ai)

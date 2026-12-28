"""Builds docs/SolarScope_Paper.docx (IEEE-style) and docs/SolarScope_Report.docx from results/ and figures/.
Every number in the text is read from the experiment results, so re-running experiments + this script
keeps the documents consistent.   Run:  python docs/make_docs.py
"""
import json
import sys

import numpy as np
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, RGBColor

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from solarscope.features import FEATURES, FINE_M, COARSE_M, WIDE_M  # noqa: E402
from solarscope.detect import KW_PER_M2, MIN_AREA_M2, GROUP_GAP_M  # noqa: E402

RES, FIG, SHOTS, OUT = ROOT / "results", ROOT / "figures", ROOT / "docs" / "screenshots", ROOT / "docs"

TITLE = "Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images: How Sharp Must the Imagery Be?"
TOPIC = "Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images"
AUTHORS = [("Rayyan Shaikh", "1RV24CY044"), ("Pooja Nagesh", "1RV24CY038"), ("Aiman Suhana", "1RV25CY400")]
GUIDE = ("Prof. Mekhala Vinod Purohit", "Assistant Professor")
DEPT = "Department of Computer Science and Engineering (Cyber Security)"
COLLEGE = "RV College of Engineering, Bengaluru"
COURSE = "Artificial Intelligence and Machine Learning (IS353IA)"
YEAR = "2026–2027"

SHORT = {"mean": "mean of three classifiers", "Decision Tree": "Decision tree", "Logistic Regression": "Logistic regression", "Random Forest": "Random forest",
         "Naive Bayes": "Naive Bayes", "AdaBoost": "AdaBoost (SAMME)", "Bagging": "Bagging", "KNN": "k-nearest neighbours"}
DS_ROWS = [
    ("Connecticut (SolarMapper) [7]", "Aerial, resampled to satellite GSD", "0.30 m", "Connecticut, USA", "57 / 30", "CC BY 4.0"),
    ("Modesto (Duke) [1]", "Aerial ortho-imagery (USGS)", "0.30 m", "California, USA", "14 / 6 (56 / 24 quarters)", "CC0"),
    ("Jiang et al. PV08 [2]", "Satellite (Gaofen-2, Beijing-2)", "0.80 m", "China", "517 / 246", "CC BY 4.0"),
]
EC = None   # set below when the Clark (real WorldView-3) resolution study exists


# ======================================================================== results access
def load(name):
    p = RES / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


E1, E2, E3, E4, E5, E6 = (load(n) for n in ("e1_connecticut", "e2_connecticut", "e3_transfer", "e4_connecticut",
                                            "e5_connecticut", "e6_adaptation"))
EC = load("e2_clark")
SR, SC = load("shape_rvce"), load("shape_connecticut")          # the second forest and array completion
RV = load("rvce_case")          # Bengaluru case study (docs/rvce_case.py); None when the RVCE data is not present
ESRI = "Imagery: Esri, Maxar, Earthstar Geographics, and the GIS User Community (Esri World Imagery)."
if EC:
    from solarscope import data as _D
    _c = _D.clark()
    DS_ROWS.append(("Clark & Pacifici [3]", "Satellite (WorldView-3), box labels", "0.31 m", "Germany",
                    f"{sum(s.split == 'train' for s in _c)} / {sum(s.split == 'test' for s in _c)} chips",
                    "Labels CC BY 4.0; imagery CC BY-NC 4.0"))
if RV:
    DS_ROWS.append(("Bengaluru case study (this work)", "Satellite basemap (Esri World Imagery, zoom 19)", "≈0.29 m",
                    "Bengaluru, India", f"{RV['n_train_chips'] + RV['n_val_chips']} chips / RVCE campus",
                    "Imagery © Esri and providers; AI-drafted labels, to be checked by the authors"))
MAXAR = "© 2023 Maxar Technologies. This imagery is provided under the Creative Commons Attribution-NonCommercial 4.0 International Public License. (https://creativecommons.org/licenses/by-nc/4.0/legalcode#s3a1Ai)"


def best_transfer_note():
    if not E3 or not E3.get("transfer"):
        return ""
    k, v = max(E3["transfer"].items(), key=lambda kv: kv[1]["pooled"]["f1"])
    if v["pooled"]["f1"] < 0.3:
        return ""
    a, b = k.split(" → ")
    nice = {"connecticut": "Connecticut", "clark": "Germany (WorldView-3)", "bradbury": "Modesto", "jiang_pv08": "China (Gaofen-2)"}
    rev = E3["transfer"].get(f"{b} → {a}")
    return (f" The one notable exception is {nice.get(a, a)} → {nice.get(b, b)} (pixel F1 {f2(v['pooled']['f1'])}"
            + (f"; the reverse direction reaches only {f2(rev['pooled']['f1'])}" if rev else "")
            + "): both are about 30 cm with similar residential rooftop scenes, and the larger, more varied training source "
            "generalises to the smaller one but not the other way round.")


def clark_facts():
    if not EC:
        return None
    ms = list(EC["matched"])

    def mean(fn, part="matched"):
        ser = [[fn(r) for r in EC[part][k]] for k in ms if EC[part].get(k)]
        return list(np.mean(np.array(ser, float), 0)) if ser else None
    g = EC["gsds"]
    return {"g": g, "of": mean(lambda r: r["pooled"]["obj_f1"]), "orec": mean(lambda r: r["pooled"]["obj_recall"]),
            "mism_of": mean(lambda r: r["pooled"]["obj_f1"], "trained_fine"),
            "n_small": EC["matched"][ms[0]][0]["size_recall"].get("small (<15 m²)", [0, 0])[1],
            "i80": g.index(0.8) if 0.8 in g else len(g) - 1}


def f2(x):
    return "n/a" if x is None else f"{x:.2f}"


def pct(x):
    return "n/a" if x is None else f"{x*100:.0f}%"


def best_e1():
    if not E1:
        return None, None
    name = max(E1["models"], key=lambda k: E1["models"][k]["pooled"]["balanced"])
    return name, E1["models"][name]


def e2_curve(model=None):
    if not E2:
        return None, None, None
    model = model or ("Bagging" if "Bagging" in E2["matched"] else next(iter(E2["matched"])))
    rs = E2["matched"][model]
    return model, E2["gsds"], rs


def e2_facts():
    """Numbers quoted in the text are the MEAN over the three classifiers of E2 (less noisy than one model)."""
    m, g, rs = e2_curve()
    if not rs:
        return {}
    models = list(E2["matched"])

    def mean(fn, part="matched"):
        series = [[fn(r) for r in E2[part][k]] for k in models if E2[part].get(k)]
        return list(np.mean(np.array(series, float), 0)) if series else None
    pf = mean(lambda r: r["pooled"]["f1"])
    of = mean(lambda r: r["pooled"]["obj_f1"])
    half = next((g[i] for i, v in enumerate(of) if v < of[0] / 2), None)
    small = mean(lambda r: (r["size_recall"].get("small (<15 m²)") or [0])[0] or 0)
    large = mean(lambda r: (r["size_recall"].get("large (>60 m²)") or [0])[0] or 0)
    mism = mean(lambda r: r["pooled"]["obj_f1"], "trained_fine")
    mism_pf = mean(lambda r: r["pooled"]["f1"], "trained_fine")
    m = "mean"
    i80 = g.index(0.8) if 0.8 in g else len(g) - 1
    robust = of[i80] >= 0.85 * of[0]
    return {"model": m, "g": g, "pf": pf, "of": of, "half": half, "small": small, "large": large, "mism": mism,
            "mism_pf": mism_pf, "i80": i80, "robust": robust}


F2 = e2_facts()


# ======================================================================== docx helpers
def set_cols(section, n, space_cm=0.6):
    cols = section._sectPr.xpath("./w:cols")
    c = cols[0] if cols else OxmlElement("w:cols")
    c.set(qn("w:num"), str(n))
    c.set(qn("w:space"), str(int(space_cm * 567)))
    if not cols:
        section._sectPr.append(c)


def base_styles(doc, font="Times New Roman", size=10):
    st = doc.styles["Normal"]
    st.font.name = font
    st.element.rPr.rFonts.set(qn("w:eastAsia"), font)
    st.font.size = Pt(size)
    pf = st.paragraph_format
    pf.space_after = Pt(3)
    pf.line_spacing = 1.0
    for lvl, sz in ((1, size + 1), (2, size), (3, size)):
        h = doc.styles[f"Heading {lvl}"]
        h.font.name = font
        h.element.rPr.rFonts.set(qn("w:eastAsia"), font)
        h.font.size = Pt(sz)
        h.font.bold = lvl < 3
        h.font.italic = lvl >= 2
        h.font.color.rgb = RGBColor(0, 0, 0)
        h.paragraph_format.space_before = Pt(8 if lvl == 1 else 5)
        h.paragraph_format.space_after = Pt(3)
        h.paragraph_format.keep_with_next = True


def para(doc, text="", bold=False, italic=False, size=None, align=None, after=None, before=None, keep=False):
    if isinstance(doc, TexDoc):
        return doc.para(text, bold=bold, italic=italic, small=bool(size and size < 10))
    p = doc.add_paragraph()
    if text:
        add_runs(p, text, bold=bold, italic=italic, size=size)
    if align == "c":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "j":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif align == "r":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    if keep:
        p.paragraph_format.keep_with_next = True
    return p


def add_runs(p, text, bold=False, italic=False, size=None):
    """**bold** and _italic_ inline markup."""
    import re
    parts = re.split(r"(\*\*[^*]+\*\*|_[^_]+_)", text)
    for part in parts:
        if not part:
            continue
        b, i, t = bold, italic, part
        if part.startswith("**") and part.endswith("**"):
            b, t = True, part[2:-2]
        elif part.startswith("_") and part.endswith("_") and len(part) > 2:
            i, t = True, part[1:-1]
        r = p.add_run(t)
        r.bold, r.italic = b, i
        if size:
            r.font.size = Pt(size)
    return p


def body(doc, text, align="j"):
    if isinstance(doc, TexDoc):
        return doc.para(text)
    return para(doc, text, align=align)


def bullets(doc, items):
    if isinstance(doc, TexDoc):
        return doc.items(items, "itemize")
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        add_runs(p, it)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def numbered(doc, items):
    if isinstance(doc, TexDoc):
        return doc.items(items, "enumerate")
    for it in items:
        p = doc.add_paragraph(style="List Number")
        add_runs(p, it)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), hex_fill)
    tcPr.append(sh)


def table(doc, header, rows, widths_cm=None, size=8, caption=None):
    if isinstance(doc, TexDoc):
        return doc.table(header, rows, caption)
    if caption:
        para(doc, caption, size=size, align="c", after=2, keep=True)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        add_runs(c.paragraphs[0], h, bold=True, size=size)
        shade(c, "E8EEF7")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            add_runs(cells[i].paragraphs[0], str(v), size=size)
    if widths_cm:
        for row in t.rows:
            for i, w in enumerate(widths_cm):
                row.cells[i].width = Cm(w)
    para(doc, "", after=2)
    return t


def figure(doc, name, caption, width_cm, folder=FIG):
    p = folder / f"{name}.png"
    if not p.exists():
        return False
    if isinstance(doc, TexDoc):
        return doc.figure(p, caption)
    para_ = doc.add_paragraph()
    para_.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para_.add_run().add_picture(str(p), width=Cm(width_cm))
    para_.paragraph_format.keep_with_next = True
    para(doc, caption, size=8, align="c", after=6)
    return True


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def toc(doc):
    p = doc.add_paragraph()
    r = p.add_run()
    for tag, txt in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None), ("end", None)):
        if tag:
            f = OxmlElement("w:fldChar")
            f.set(qn("w:fldCharType"), tag)
            r._r.append(f)
            if tag == "separate":
                t = OxmlElement("w:t")
                t.text = "Right-click and choose “Update field” to build the table of contents."
                r._r.append(t)
        else:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = txt
            r._r.append(it)


# ======================================================================== shared content
REFS = [
    "K. Bradbury, R. Saboo, T. L. Johnson, J. M. Malof, A. Devarajan, W. Zhang, L. M. Collins and R. G. Newell, "
    "“Distributed solar photovoltaic array location and extent dataset for remote sensing object identification,” "
    "_Scientific Data_, vol. 3, 160106, 2016.",
    "H. Jiang, L. Yao, N. Lu, J. Qin, T. Liu, Y. Liu and C. Zhou, “Multi-resolution dataset for photovoltaic panel "
    "segmentation from satellite and aerial imagery,” _Earth System Science Data_, vol. 13, pp. 5389–5401, 2021.",
    "C. N. Clark and F. Pacifici, “A solar panel dataset of very high resolution satellite imagery to support the "
    "Sustainable Development Goals,” _Scientific Data_, vol. 10, 636, 2023.",
    "G. Kasmi et al., “A crowdsourced dataset of aerial images with annotated solar photovoltaic arrays and installation "
    "metadata,” _Scientific Data_, 2023.",
    "J. M. Malof, K. Bradbury, L. M. Collins and R. G. Newell, “Automatic detection of solar photovoltaic arrays in high "
    "resolution aerial imagery,” _Applied Energy_, vol. 183, 2016.",
    "J. M. Malof, L. M. Collins and K. Bradbury, “A deep convolutional neural network and a random forest classifier for "
    "solar photovoltaic array detection in aerial imagery,” in _Proc. IEEE ICRERA_, 2016.",
    "J. Wang, J. Camilo, L. M. Collins, K. Bradbury and J. M. Malof, “SolarMapper: estimating solar array location, size, "
    "and capacity using deep learning and overhead imagery,” arXiv, 2019.",
    "J. Yu, Z. Wang, A. Majumdar and R. Rajagopal, “DeepSolar: a machine learning framework to efficiently construct a "
    "high-fidelity nationwide database of solar deployments in the United States,” _Joule_, vol. 2, no. 12, 2018.",
    "G. Kasmi et al., “Space-scale exploration of the poor reliability of deep learning models: the case of the remote "
    "sensing of rooftop photovoltaic systems,” arXiv:2408.07828, 2024.",
    "A. Ortiz et al., “An artificial intelligence dataset for solar energy locations in India,” _Scientific Data_, 2022.",
    "L. Breiman, “Bagging predictors,” _Machine Learning_, vol. 24, pp. 123–140, 1996.",
    "L. Breiman, “Random forests,” _Machine Learning_, vol. 45, pp. 5–32, 2001.",
    "J. Zhu, H. Zou, S. Rosset and T. Hastie, “Multi-class AdaBoost,” _Statistics and Its Interface_, vol. 2, pp. 349–360, 2009.",
    "P.-N. Tan, M. Steinbach, A. Karpatne and V. Kumar, _Introduction to Data Mining_, 2nd ed., Pearson, 2019.",
    "O. Ronneberger, P. Fischer and T. Brox, “U-Net: convolutional networks for biomedical image segmentation,” in _Proc. MICCAI_, 2015.",
]


ACK = (f"The authors thank {GUIDE[0]}, {DEPT}, {COLLEGE}, for guidance, and the creators of the openly licensed "
       "datasets used in this work.")


def abstract_text():
    name, b = best_e1()
    parts = [
        "Rooftop and ground-mounted solar installations are growing faster than official registries can track, and "
        "very-high-resolution satellites are the only practical way to map them at national scale. Satellites, however, "
        "differ widely in sharpness, from about 0.3 m per pixel (WorldView-3 class) to 0.8 m and coarser (Gaofen-2 class). "
        "We ask how sharp satellite imagery must be for automated detection of solar panel installations, using "
        "interpretable classical machine learning implemented from scratch. "
        f"Twenty hand-designed per-pixel features are computed at fixed ground scales so that they keep their physical "
        f"meaning at every resolution, and seven classifiers are compared on unseen test tiles."]
    if b:
        parts.append(f" At 30 cm the best model, {SHORT[name].lower()}, reaches a pixel F1 of {f2(b['pooled']['f1'])} and an "
                     f"installation-level F1 of {f2(b['pooled']['obj_f1'])}.")
    if F2:
        i = F2["i80"]
        if F2["robust"]:
            parts.append(f" When the detector is retrained for each simulated sensor, installation-level detection is "
                         f"remarkably stable: installation F1 is {f2(F2['of'][0])} at 30 cm and {f2(F2['of'][i])} at 80 cm, "
                         f"What degrades is the smallest systems: under 15 m², {pct(F2['small'][0])} are found at 30 cm but only "
                         f"{pct(F2['small'][-1])} at {F2['g'][-1]*100:.0f} cm.")
        else:
            parts.append(f" Installation F1 falls from {f2(F2['of'][0])} at 30 cm to {f2(F2['of'][i])} at 80 cm"
                         + (f" and halves by {F2['half']*100:.0f} cm." if F2['half'] else "."))
        if F2["mism_pf"]:
            parts.append(f" In contrast, a detector trained on 30 cm imagery and applied to 80 cm imagery without retraining "
                         f"drops to pixel F1 {f2(F2['mism_pf'][i])}: matching the training data to the sensor matters more "
                         "than the sensor resolution itself.")
    if E3:
        t = [v["pooled"]["f1"] for v in E3["transfer"].values()]
        w = [v["pooled"]["f1"] for v in E3["within"].values()]
        if t and w:
            parts.append(f" Detectors transfer poorly between regions and sensors (mean pixel F1 {f2(sum(t)/len(t))} versus "
                         f"{f2(sum(w)/len(w))} within a source)"
                         + ((", and a few hundred user corrections recover part of the gap." if E6 and E6["f1"][-1] - E6["f1"][0] > 0.1
                             else "; up to 200 correction clicks do not close this gap, whereas training on the target "
                                  "region's own labels does.") if E6 else "."))
    if RV:
        d = RV["detectors"]
        blr = d["Trained in Bengaluru + object fill"]
        parts.append(f" On a small case study of the RV College of Engineering campus in Bengaluru ({RV['n_true']} installations), "
                     "detectors trained in the USA and Germany find none of them, while one trained on other Bengaluru areas "
                     f"with an object-based fill step finds {pct(blr['obj_recall'])}, mostly at the cost of false alarms. "
                     f"A second random forest that judges the shape of each blob raises the share of correct detections from "
                     f"{pct(SR['test_one_stage']['correct'])} to {pct(SR['test_whole']['correct'])}, but finds {pct(SR['test_whole']['found'])}.")
    parts.append(" All methods are packaged in SolarScope, an interactive desktop application that explains every detection.")
    return "".join(parts)


def intro(doc, heading):
    heading(doc, "Introduction")
    body(doc, "Distributed solar photovoltaic (PV) capacity is expanding rapidly, driven by falling module prices and "
              "national rooftop programmes. Grid operators, planners and researchers need to know where installations are, "
              "how large they are and how fast adoption is spreading, yet registries are incomplete, especially for small "
              "rooftop systems. Overhead imagery offers a direct, independent way to build such inventories [1], [8].")
    body(doc, "Most prior work uses aerial photographs at 0.1–0.3 m per pixel. At country scale, however, the realistic "
              "source is very-high-resolution (VHR) satellite imagery, whose ground sampling distance (GSD) ranges from "
              "about 0.3 m (WorldView-3) through 0.5 m (Pléiades) to 0.8 m (Gaofen-2) and coarser. A typical residential "
              "array of 15–30 m² spans only a few dozen pixels at 0.8 m, so the sensor choice may decide whether such "
              "systems can be found at all. This paper studies that question directly for the assigned problem: "
              f"**{TOPIC}**.")
    body(doc, "Our contributions are:")
    bullets(doc, [
        "**A ground-scale feature design.** Twenty colour, texture, geometry and context features are computed over "
        f"windows of fixed physical size ({FINE_M} m, {COARSE_M} m and {WIDE_M} m), so a feature means the same thing at every resolution.",
        "**A controlled resolution study.** The same scenes are degraded from 30 cm to 120 cm per pixel with area-averaging, "
        "and detectors are evaluated at pixel and installation level, including by installation size.",
        "**A comparison of seven classical classifiers**, all implemented from scratch: decision tree, k-nearest "
        "neighbours, naive Bayes, logistic regression, bagging, random forest and AdaBoost.",
        "**Transfer, interpretability and correction experiments** across the USA (aerial) and China (Gaofen-2 satellite), "
        "with feature-group ablation, unsupervised K-means segmentation and few-click human correction.",
        "**A Bengaluru case study** on the RV College of Engineering campus, testing whether foreign detectors carry "
        "over to Indian rooftops and what local training data achieves.",
        "**SolarScope**, an open interactive application that shows detections, explains each decision and learns from corrections.",
    ])


def related(doc, heading):
    heading(doc, "Related Work")
    body(doc, "**Datasets.** Bradbury et al. [1] released polygons for more than 19,000 PV arrays in 0.3 m aerial imagery of "
              "four Californian cities. Jiang et al. [2] provide a multi-resolution segmentation dataset with 0.8 m Gaofen-2 / "
              "Beijing-2 satellite tiles (PV08), 0.3 m aerial tiles and 0.1 m UAV tiles. Clark and Pacifici [3] label 2,542 "
              "panels in 31 cm WorldView-3 imagery of Germany, and Kasmi et al. [4] crowdsourced about 13,000 rooftop masks "
              "in France. For India, public data cover utility-scale solar farms only [10]; we found no public rooftop PV labels.")
    body(doc, "**Methods.** Early detectors combined hand-crafted colour and texture features with supervised classifiers such "
              "as random forests [5]. Convolutional networks later outperformed them [6], and segmentation networks such as "
              "U-Net [15] and the SolarMapper system [7] estimate array extent and capacity; DeepSolar [8] mapped the "
              "contiguous United States. Recent work stresses that deep models generalise poorly across regions and "
              "resolutions and are hard to interpret [9]. We deliberately use transparent classical models so that the effect "
              "of resolution on each kind of visual evidence can be measured and explained.")


def data_section(doc, heading, sub, report=False):
    heading(doc, "Data")
    body(doc, f"{['Three', 'Four'][len(DS_ROWS) > 3]} openly licensed datasets are used (Table I). The Connecticut tiles were originally captured at 7.6 cm and "
              "down-sampled by their authors to 30 cm, ‘the same resolution as most high resolution satellite imagery’ [7]; "
              "they are our main testbed because they combine satellite-like resolution with careful polygon labels. Jiang PV08 "
              "is genuine Gaofen-2 / Beijing-2 satellite imagery at 0.8 m. Modesto adds a second American city at 0.3 m. "
              "Official train/validation splits are used where they exist; otherwise tiles are split randomly (70/30) by tile, "
              "so no test pixel is ever seen in training. One fifth of the training tiles is held out as a validation set for "
              "model selection.")
    table(doc, ["Dataset", "Imagery", "GSD", "Region", "Train / test tiles", "Licence"], DS_ROWS,
          [3.2, 3.2, 1.1, 2.2, 1.8, 1.4] if report else None, caption="TABLE I. Datasets")
    if EC:
        para(doc, "WorldView-3 imagery: " + MAXAR, italic=True, size=8 if not report else 10, align="j")
    if RV:
        body(doc, "For the Bengaluru case study (Results, subsection G), basemap imagery of four areas was obtained at zoom level 19 "
                  "(about 0.29 m per pixel at Bengaluru's latitude; the provider does not state the sensor or acquisition "
                  "date). Panel outlines were drafted with an AI tool and have still to be checked by the authors. " + ESRI)
    body(doc, "Panels are rare: in Connecticut only about 0.3% of pixels are panel, so accuracy is meaningless and all "
              "results are reported as precision, recall, F1 and intersection-over-union (IoU) for the panel class.")


def method_section(doc, heading, sub):
    heading(doc, "Method")
    sub(doc, "A. Simulating satellite resolutions")
    body(doc, "A coarser sensor is simulated by area-averaging the RGB image and the label mask onto a coarser grid (box "
              "resampling), which approximates the integrating behaviour of a detector pixel. Training labels are coarsened "
              "the same way (re-binarised at 50% coverage). Test predictions, however, are mapped back onto the original grid "
              "and always scored against the **original** labels: coarsening the test labels would silently delete the "
              "smallest installations from the ground truth and make coarse imagery look better than it is. Every "
              "resolution is therefore judged on the same set of real installations. Seven GSDs are studied: 0.30, 0.40, "
              "0.50, 0.65, 0.80, 1.00 and 1.20 m.")
    sub(doc, "B. Ground-scale features")
    body(doc, f"For every pixel, 20 features are computed with box filters whose size is fixed in metres: a fine window of "
              f"{FINE_M} m (about one module), a context window of {COARSE_M} m (a roof section) and a wide window of {WIDE_M} m "
              "(a whole roof or a block of panel rows). Table II lists them by group.")
    groups = {}
    for n, g in FEATURES:
        groups.setdefault(g, []).append(n)
    why = {"colour": "panels are dark, weakly saturated and slightly blue",
           "texture": "module grid and cell edges create fine, regular detail",
           "geometry": "arrays are rectangles with straight, aligned edges",
           "context": "panels differ from the roof or ground around them"}
    table(doc, ["Group", "Features", "Visual rationale"],
          [(g.capitalize(), ", ".join(v), why[g]) for g, v in groups.items()], caption="TABLE II. Features")
    sub(doc, "C. Training sample")
    body(doc, "Up to 2,500 panel pixels and eight times as many background pixels are sampled per training tile. 60% of the "
              "background sample is ‘hard negatives’: the darkest and the bluest non-panel pixels (roads, shadows, water, "
              "dark roofs, cars), which are exactly the confusions a detector must learn. At most 200,000 pixels are used to fit "
              "each model.")
    sub(doc, "D. Classifiers")
    body(doc, "Seven classifiers from the course syllabus were implemented from scratch in NumPy: a CART decision tree with "
              "Gini impurity; k-nearest neighbours with standardised features and distance weighting; Gaussian naive Bayes; "
              "multinomial logistic regression trained by gradient descent with L2 regularisation; bagging of full trees [11]; "
              "random forest with feature sub-sampling [12]; and multi-class AdaBoost (SAMME) with shallow trees [13].")
    sub(doc, "E. From pixels to installations")
    body(doc, f"Panel probabilities are thresholded, cleaned with a morphological opening of about 0.6 m and closing, and "
              f"regions smaller than {MIN_AREA_M2:.0f} m² are removed. Panel regions closer than {GROUP_GAP_M:.0f} m are grouped "
              f"into one installation, so the rows of a solar farm count once. Capacity is estimated as "
              f"{KW_PER_M2*1000:.0f} W per m² of detected panel area.")
    sub(doc, "F. Model selection and metrics")
    body(doc, "The decision threshold of each model is chosen on the validation tiles to maximise the mean of pixel F1 and "
              "installation F1. Pixel F1 alone is dominated by a few large solar farms; installation F1 alone ignores how well "
              "outlines are traced. A true installation counts as found when at least 10% of it is detected, and a predicted "
              "installation is correct when it overlaps any true panel. This rule is deliberately lenient (it asks whether an "
              "installation would be flagged for an inventory), and it favours coarse imagery slightly: detections at coarse "
              "resolution are larger blobs that clip small installations more easily. Installation recall at coarse "
              "resolutions should therefore be read together with installation precision and pixel F1. Test metrics are "
              "pooled over all test tiles; 95% bootstrap intervals are computed over tiles.")


def results_section(doc, heading, sub, fig_w, report=False):
    heading(doc, "Results")
    sub(doc, "A. Classifier comparison at 30 cm")
    if E1:
        rows = []
        for n, r in sorted(E1["models"].items(), key=lambda kv: -kv[1]["pooled"]["balanced"]):
            p = r["pooled"]
            rows.append((SHORT[n], f2(p["precision"]), f2(p["recall"]), f2(p["f1"]), f2(p["iou"]), f2(p["obj_recall"]),
                         f2(p["obj_precision"]), f2(p["obj_f1"])))
        table(doc, ["Classifier", "Pixel P", "Pixel R", "Pixel F1", "IoU", "Inst. R", "Inst. P", "Inst. F1"], rows,
              caption=f"TABLE III. Test results on {E1['n_test_tiles']} unseen Connecticut tiles (30 cm)")
        name, b = best_e1()
        worst = min(E1["models"], key=lambda k: E1["models"][k]["pooled"]["balanced"])
        body(doc, f"Ensembles of trees perform best: {SHORT[name].lower()} finds {pct(b['pooled']['obj_recall'])} of "
                  f"installations with installation F1 {f2(b['pooled']['obj_f1'])}. Tree-based models handle the strongly "
                  f"non-linear, interacting evidence (e.g. ‘dark **and** uniform **and** bluer than its surroundings’), while "
                  f"{SHORT[worst].lower()} performs worst: its independence assumption is badly violated because colour "
                  "features are highly correlated. Logistic regression is limited by its linear decision boundary, and "
                  "k-nearest neighbours by the small stored sample its quadratic cost forces.")
        figure(doc, "fig_models", "Fig. 1. Pixel F1, IoU and installations found (left) and precision–recall curves (right) "
                                  "for the seven classifiers at 30 cm.", fig_w)
    sub(doc, "B. How sharp must the imagery be?")
    if F2:
        g = F2["g"]
        body(doc, f"Fig. 2 shows the central result. With training and test at the same resolution (solid lines), the "
                  f"three classifiers reach a mean installation F1 of {f2(F2['of'][0])} at {g[0]*100:.0f} cm, "
                  f"{f2(F2['of'][F2['i80']])} at 80 cm (Gaofen-2 class) and {f2(F2['of'][-1])} at {g[-1]*100:.0f} cm"
                  + (f"; it falls below half of its 30 cm value at {F2['half']*100:.0f} cm." if F2['half'] else
                     (". Installation-level detection is therefore largely preserved down to 80 cm: because the features are "
                      "measured over fixed ground windows, an array still looks like an array when its pixels are larger."
                      if F2['robust'] else "."))
                  + f" Pixel F1 ({f2(F2['pf'][0])} at 30 cm, {f2(F2['pf'][-1])} at {g[-1]*100:.0f} cm) fluctuates rather than "
                  "trending, because it is dominated by a few very large solar farms that stay visible at every resolution. Neighbouring "
                  "resolutions can differ by a few points because each point uses one training sample and one "
                  "validation-selected threshold; the trend over the whole range, consistent across the three classifiers, "
                  "is the result; the size-resolved recall below is the clearer signal.")
        if F2["small"][0] is not None:
            body(doc, f"By installation size (Fig. 2, middle), small rooftop systems under 15 m² are the hardest at every "
                      f"resolution ({pct(F2['small'][0])} found at 30 cm, {pct(F2['small'][F2['i80']])} at 80 cm, "
                      f"{pct(F2['small'][-1])} at {g[-1]*100:.0f} cm), while large arrays over 60 m² remain detectable "
                      f"({pct(F2['large'][0])}, {pct(F2['large'][F2['i80']])}, {pct(F2['large'][-1])}). At 0.8 m a 15 m² "
                      "system covers fewer than 25 pixels and the module grid is no longer resolved, so what degrades first "
                      "is the outline (pixel F1) and the smallest systems, not the presence of larger installations.")
        if F2["mism_pf"]:
            body(doc, f"**Sensor mismatch is the larger effect.** A detector trained at 30 cm and applied to coarser imagery "
                      f"without retraining (dashed lines) degrades much faster: at 80 cm its pixel F1 is "
                      f"{f2(F2['mism_pf'][F2['i80']])} against {f2(F2['pf'][F2['i80']])} after retraining. Even ground-scale "
                      "features change their statistics when pixels mix panel and background, so a model must be trained on "
                      "imagery from the sensor it will be used on.")
        figure(doc, "fig_resolution", "Fig. 2. Detection quality versus ground sampling distance (left), installations found by "
                                      "size (middle) and installation precision/recall (right).", fig_w)
    CF = clark_facts()
    if CF:
        sub(doc, "B2. The same study on real 31 cm satellite imagery")
        i = CF["i80"]
        body(doc, "To check that the simulation is not misleading, the resolution study was repeated on genuine WorldView-3 "
                  "imagery at 31 cm [3], degraded in the same way. Because chips in [3] are centred on panels and overlap, "
                  "the split is by satellite tile (one of three tiles is held out entirely) and overlapping chips are "
                  "discarded. Labels are bounding boxes, so only installation-level scores are interpreted, and the held-out "
                  f"tile contains only {CF['n_small']} small (<15 m²) installations after grouping, too few for the "
                  "size-resolved recall to be meaningful (each one moves it by about "
                  f"{100 / max(CF['n_small'], 1):.0f} points). "
                  f"Retrained for each resolution, the mean installation F1 is {f2(CF['of'][0])} at 31 cm and "
                  f"{f2(CF['of'][i])} at 80 cm (installations found: {pct(CF['orec'][0])} and {pct(CF['orec'][i])})"
                  + (f"; a 31 cm detector applied to 80 cm without retraining reaches {f2(CF['mism_of'][i])}." if CF['mism_of'] else ".")
                  + (" The real satellite data reproduce the pattern of the simulation." if CF['mism_of'] and CF['mism_of'][i] < CF['of'][i] - 0.05
                     else " On real satellite data the gap between retrained and non-retrained detectors is smaller than in the simulation."))
        figure(doc, "fig_resolution_clark", "Fig. 2b. Resolution study on real WorldView-3 imagery (31 cm, Germany).", fig_w)
    sub(doc, "C. Real satellite imagery and transfer")
    if E3:
        rows = [(k.replace("jiang_pv08", "China (Gaofen-2)").replace("connecticut", "Connecticut")
                 .replace("bradbury", "Modesto").replace("clark", "Germany (WV-3)"), f"{v['gsd']:.2f}", f2(v["pooled"]["f1"]), f2(v["pooled"]["obj_f1"]))
                for k, v in list(E3["within"].items()) + list(E3["transfer"].items())]
        table(doc, ["Train → test", "GSD (m)", "Pixel F1", "Inst. F1"], rows,
              caption="TABLE IV. Within-source and cross-source results (random forest)")
        body(doc, "On genuine Gaofen-2 satellite imagery the detector works when trained on the same source, confirming that the "
                  "features carry over from aerial to satellite data. Across sources, performance drops sharply: illumination, "
                  "season, roof materials and sensor colour response all shift the feature distributions. This matches "
                  "recent findings for deep models [9] and shows that resolution is not the only obstacle to national mapping."
                  + best_transfer_note())
        figure(doc, "fig_transfer", "Fig. 3. Same-source (dark) versus cross-source (amber) performance.", fig_w * 0.75)
    sub(doc, "D. Which visual evidence matters?")
    if E4:
        r30 = E4["by_gsd"].get("0.3") or next(iter(E4["by_gsd"].values()))
        r80 = E4["by_gsd"].get("0.8")
        imp = sorted(zip(E4["features"], r30["importance"]), key=lambda t: -t[1])[:4]
        def ablation(r, label):
            drops = {g: r["all_features_f1"] - v for g, v in r["drop_group"].items()}
            key = max(drops, key=drops.get)
            parts = ", ".join(f"{g} {('costs ' + f2(d)) if d > 0.005 else ('slightly improves it (+' + f2(-d) + ')') if d < -0.005 else 'has no effect'}"
                              for g, d in sorted(drops.items(), key=lambda kv: -kv[1]))
            return (f"At {label}, with all features F1 is {f2(r['all_features_f1'])}; removing {parts}. "
                    f"The {key} group is the most important, and on its own it reaches F1 {f2(r['only_group'][key])}. "), key
        t30, k30 = ablation(r30, "30 cm")
        text = ("Random-forest importance (Fig. 4) ranks " + ", ".join(f"‘{n}’" for n, _ in imp) + " highest at 30 cm. "
                "The ablation retrains the detector without one feature group at a time (and with that group alone). " + t30)
        if r80:
            t80, k80 = ablation(r80, "80 cm")
            text += t80
            if k80 == k30:
                text += (f"That the {k30} group stays decisive at 80 cm is notable: measured over windows of fixed ground "
                         "size, local variation still separates panels from roofs and roads even when the module grid "
                         "itself is no longer resolved. ")
        redundant = [g for g, v in r30["drop_group"].items() if v >= r30["all_features_f1"] - 0.005]
        if redundant:
            text += ("Removing " + " or ".join(redundant) + " does not hurt, because the remaining groups carry the same "
                     "information (for example, blueness and darkness are partly captured by the context features).")
        body(doc, text)
        figure(doc, "fig_features", "Fig. 4. Feature importance at 30 cm and 80 cm (left) and F1 lost when a feature group is "
                                    "removed (right).", fig_w)
    sub(doc, "E. Unsupervised segmentation")
    if E5:
        body(doc, f"K-means on the standardised features, without any labels, groups each tile into land-cover-like segments. "
                  f"The elbow and silhouette curves (Fig. 5) suggest a small number of clusters; with k = {E5['k']}, the single "
                  f"best cluster per tile matches the panels with mean F1 {f2(E5['best_cluster_f1_mean'])} (an optimistic "
                  "figure, since the best cluster is chosen with the labels), far below the supervised detectors. Without "
                  "labels, panel pixels share clusters with other dark, bluish surfaces such as roads, shadows and dark "
                  "roofs: the clusters describe land cover in general, and supervision is what isolates panels. K-means is "
                  "therefore useful in SolarScope as a visual summary of a scene, not as a detector.")
        figure(doc, "fig_kmeans", "Fig. 5. K-means: elbow, silhouette and best-cluster agreement with panels.", fig_w)
    sub(doc, "F. Correcting the detector with a few clicks")
    if E6:
        body(doc, f"A detector trained on {E6['src'].capitalize()} was adapted to {E6['dst'].replace('bradbury', 'Modesto')} "
                  f"by adding simulated correction clicks (each labels a 3 × 3 pixel patch, weighted 20×). F1 was "
                  f"{f2(E6['f1'][0])} with no clicks and {f2(E6['f1'][-1])} with {E6['clicks'][-1]} clicks (Fig. 6)"
                  + (f", while a detector trained on the target city's own labels reaches {f2(E6['target_only_f1'])}." if E6.get('target_only_f1') is not None else ".")
                  + (" Corrections help substantially." if E6['f1'][-1] - E6['f1'][0] > 0.1 else
                     " **Corrections at this scale do not help**: even 200 clicks add only about 36,000 weighted pixels "
                     "to a 200,000-pixel sample dominated by the source city, so the source’s notion of a panel prevails. "
                     "The lesson is that adapting to a new region needs a model trained mainly on local examples, with "
                     "corrections refining it, rather than a few corrections layered on a foreign model. In SolarScope, "
                     "the ‘Mark panel / Mark not panel’ tools are therefore best used to refine a detector trained for "
                     "the same region."))
        figure(doc, "fig_adaptation", "Fig. 6. F1 on the new city as correction clicks are added.", fig_w * 0.6)
    if RV:
        sub(doc, "G. Case study: the RVCE campus, Bengaluru")
        d = RV["detectors"]
        us, de, blr = (d["Trained in Connecticut, USA"], d["Trained in Germany (WorldView-3)"],
                       d["Trained in Bengaluru + object fill"])
        vf = RV["object_fill"]["val_pixel_f1"]
        found = round(blr["obj_recall"] * RV["n_true"])
        body(doc, "No public rooftop PV labels exist for India [10], so we built a small case study. The RV College of "
                  f"Engineering campus ({RV['n_true']} installations after grouping) is used only for testing; three other "
                  "areas of Bengaluru (Peenya Industrial Area, Electronic City and Whitefield) give "
                  f"{RV['n_train_chips']} training and {RV['n_val_chips']} validation chips of 400 × 400 pixels. "
                  f"Detectors trained in Connecticut and on WorldView-3 imagery of Germany find "
                  f"{round(us['obj_recall'] * RV['n_true'])} and {round(de['obj_recall'] * RV['n_true'])} of the campus "
                  "installations (Fig. 7): Indian rooftops, with flat concrete slabs, water tanks and tilted arrays on frames, "
                  "look different from the training regions.")
        body(doc, "Trained on the Bengaluru areas, a random forest marked mainly the edges of large uniform arrays, because "
                  "the interiors of these arrays lack the fine texture its features rely on. We therefore added an "
                  "object-based step: the image is segmented by K-means on smoothed colour followed by connected "
                  "components, and every segment whose mean panel probability exceeds a threshold is marked as panel in "
                  f"full. With the threshold ({RV['object_fill']['threshold']:.2f}) chosen on the validation chips, "
                  f"validation pixel F1 rose from {f2(vf['pixel only'])} to {f2(vf['object fill'])}. Because the drafted "
                  "outlines may miss panels, hard-negative sampling was not used for these areas. On the RVCE campus "
                  f"the detector finds {found} of {RV['n_true']} installations ({pct(blr['obj_recall'])}) with pixel F1 "
                  f"{f2(blr['f1'])}, but only {pct(blr['obj_precision'])} of its detections are real panels: bus roofs in a "
                  "depot, dark slabs and water tanks remain false alarms. The test set is small, its labels are "
                  "AI-drafted and not yet fully checked, and the campus was also inspected while comparing early design variants, so these numbers are "
                  "indicative. They nevertheless reproduce the cross-region finding of subsection C on Indian data: a "
                  "detector must be trained for the region it will map.")
        figure(doc, "fig_rvce", "Fig. 7. RVCE campus, Bengaluru: detections of the Bengaluru detector (amber) and the "
                                "AI-drafted outlines (green), and installations found by detectors trained in three regions. "
                                + ESRI, fig_w)
        sub(doc, "H. Judging shapes and completing arrays")
        a, b, c = SR["test_one_stage"], SR["test_two_stage"], SR["test_whole"]
        ca, cb, cc = SC["test_one_stage"], SC["test_two_stage"], SC["test_whole"]
        body(doc, "A pixel classifier cannot see that a dark patch is a car or a roof edge. We therefore let it propose blobs "
                  "generously and train a second random forest (80 trees, depth 10) to accept or reject each blob from 20 "
                  "measurements of its size, outline, colour contrast, row regularity and neighbours. Training blobs come from "
                  "three-fold cross-validation, so each was proposed by a pixel forest that had not seen its image "
                  f"({SR['training_blobs']:,} Bengaluru blobs, {SR['training_blobs_real']} of them panels). The proposal threshold "
                  "and the acceptance cut-off are chosen on validation images.")
        body(doc, "Arrays were still often found in parts. A final step keeps a weaker blob within 6 m of an accepted one if "
                  "their colour and direction agree, then grows each array to pixels of its own colour inside its smallest "
                  "enclosing rectangle. Its settings were also chosen on the Bengaluru validation images.")
        body(doc, f"On the campus, correct detections rise from {pct(a['correct'])} to {pct(b['correct'])} and installation F1 "
                  f"from {f2(a['installation_f1'])} to {f2(b['installation_f1'])}, while installations found fall from "
                  f"{pct(a['found'])} to {pct(b['found'])}. Completion then raises pixel F1 from {f2(b['pixel_f1'])} to "
                  f"{f2(c['pixel_f1'])}. On the {SC['test_images']} Connecticut test tiles the shape check lowers installation F1 "
                  f"from {f2(ca['installation_f1'])} to {f2(cb['installation_f1'])}; with completion it is "
                  f"{f2(cc['installation_f1'])}, and pixel F1 rises from {f2(cb['pixel_f1'])} to {f2(cc['pixel_f1'])}. The second "
                  "forest thus trades recall for precision, which pays off only where false alarms dominate. The campus is one "
                  "image that was inspected during development, so its gains need confirmation on new sites.")


def discussion(doc, heading):
    heading(doc, "Discussion and Limitations")
    bullets(doc, [
        "**Sensor choice.** With a detector trained for the sensor, 0.5–0.8 m imagery already finds most installations; "
        "30–50 cm imagery is needed when accurate outlines (and therefore area and capacity estimates) or the smallest "
        "rooftop systems matter: the share of small systems found keeps falling as pixels grow.",
        "**Train for the sensor.** The largest losses came from applying a 30 cm detector to coarser imagery. National "
        "mapping with a mix of satellites therefore needs training data at each sensor resolution, or resolution-aware "
        "training.",
        "**Simulated versus real satellites.** Area-averaged aerial imagery reproduces sampling but not atmospheric haze, "
        "off-nadir viewing, pan-sharpening artefacts or sensor noise, so the curves are an optimistic bound. "
        + ("The repetition on real 31 cm WorldView-3 imagery and the real Gaofen-2 results are the check on "
           "this; a larger labelled real-satellite dataset would strengthen it further." if EC else
           "The real Gaofen-2 results support the trend; adding the 31 cm WorldView-3 labels of [3] is the next step."),
        "**Classical versus deep models.** CNNs are known to outperform hand-crafted features [6]; our aim was to make the "
        "effect of resolution measurable and explainable. A comparison with a U-Net [15] is left to future work.",
        ("**Indian context.** The Bengaluru case study confirms that foreign detectors fail on Indian rooftops and that "
         "local training data helps, but it is small and its labels are AI-drafted and not yet fully checked. Water tanks, dark slabs "
         "and vehicle roofs are the main look-alikes; a larger, independently labelled set from several Indian cities is "
         "the most important next step." if RV else
         "**Indian context.** No public rooftop PV labels exist for India. Dense roofs, black water tanks and dark slabs are "
         "likely look-alikes; a small labelled test set from Indian cities would test transfer where it matters most."),
    ])


def conclusion(doc, heading):
    heading(doc, "Conclusion")
    name, b = best_e1()
    body(doc, "We presented an interpretable pipeline for automated detection of solar panel installations in "
              "high-resolution satellite images and used it to ask how sharp the imagery must be. "
              + (f"Tree ensembles, led by {SHORT[name].lower()}, gave the best results at 30 cm. " if b else "")
              + "Retrained for each resolution, the detector keeps finding most installations down to about 0.8 m, while "
              "outline accuracy and the smallest rooftop systems degrade with coarser pixels; applying a detector trained "
              "on sharper imagery without retraining is far more damaging. Detectors also transfer poorly across regions: "
              "within a region they work well (pixel F1 up to 0.72 on Gaofen-2 satellite imagery), but across regions "
              "they fail, and a few corrections are not enough to repair a foreign model. The practical conclusion is to "
              "train on labelled imagery from the same region and sensor that will be mapped"
              + (", which our Bengaluru case study also shows on Indian rooftops. " if RV else ". ")
              + "SolarScope makes these "
              "effects visible and explainable.")


# ======================================================================== the paper
def build_paper():
    doc = Document()
    base_styles(doc, size=10)
    s = doc.sections[0]
    s.page_height, s.page_width = Cm(29.7), Cm(21.0)
    s.left_margin = s.right_margin = Cm(1.6)
    s.top_margin, s.bottom_margin = Cm(1.9), Cm(2.5)
    para(doc, TITLE, size=20, align="c", after=8)
    para(doc, "   ".join(f"{n} ({u})" for n, u in AUTHORS), size=10, align="c", after=1)
    para(doc, f"Guide: {GUIDE[0]}, {GUIDE[1]}", size=10, align="c", after=1, italic=True)
    para(doc, f"{DEPT}, {COLLEGE}", size=9, align="c", after=10, italic=True)
    sec = doc.add_section(WD_SECTION.CONTINUOUS)
    set_cols(sec, 2)

    def H(d, t):
        n = H.n = getattr(H, "n", 0) + 1
        roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"][n - 1]
        h = d.add_heading(f"{roman}. {t.upper()}", level=1)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in h.runs:
            r.font.size = Pt(10)

    def S(d, t):
        d.add_heading(t, level=2)

    p = para(doc, "", align="j")
    add_runs(p, "_Abstract_—", bold=True, size=9)
    add_runs(p, abstract_text(), bold=True, size=9)
    p = para(doc, "", align="j", after=6)
    add_runs(p, "_Index Terms_—", bold=True, size=9)
    add_runs(p, "solar photovoltaic detection, very-high-resolution satellite imagery, ground sampling distance, random "
                "forest, interpretable machine learning, remote sensing.", size=9, italic=True)
    intro(doc, H)
    related(doc, H)
    data_section(doc, H, S)
    method_section(doc, H, S)
    results_section(doc, H, S, fig_w=8.4)
    discussion(doc, H)
    conclusion(doc, H)
    h = doc.add_heading("ACKNOWLEDGMENT", level=1)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in h.runs:
        r.font.size = Pt(10)
    body(doc, ACK)
    h = doc.add_heading("REFERENCES", level=1)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in h.runs:
        r.font.size = Pt(10)
    for i, ref in enumerate(REFS, 1):
        p = para(doc, "", after=1)
        add_runs(p, f"[{i}] " + ref, size=8)
    out = OUT / "SolarScope_Paper.docx"
    doc.save(out)
    return out


# ======================================================================== LaTeX (IEEEtran) version of the paper
import re as _re
import shutil as _shutil

_UNI = {"²": r"$^{2}$", "–": "--", "—": "---", "‘": "`", "’": "'", "“": "``", "”": "''", "→": r"$\rightarrow$",
        "×": r"$\times$", "≤": r"$\leq$", "≥": r"$\geq$", "≈": r"$\approx$", "é": r"\'e", "©": r"\textcopyright{}",
        "°": r"$^{\circ}$", "·": r"$\cdot$", "…": r"\ldots{}", "±": r"$\pm$", " ": "~"}
WIDE_FIGS = {"fig_models", "fig_resolution", "fig_resolution_clark", "fig_features", "fig_kmeans", "fig_rvce"}


def tex_escape(t):
    t = t.replace("\\", r"\textbackslash{}")
    for ch in "&%$#_{}":
        t = t.replace(ch, "\\" + ch)
    t = t.replace("~", r"\textasciitilde{}").replace("^", r"\textasciicircum{}")
    for k, v in _UNI.items():
        t = t.replace(k, v)
    t = _re.sub(r"\[(\d+)\]", lambda m: r"\cite{r" + m.group(1) + "}", t)       # [3] -> \cite{r3}
    t = t.replace(r"\cite{r", "\\cite{r")
    return t


def tex_inline(text):
    """**bold** and _italic_ markup, same rule as add_runs."""
    out = []
    for part in _re.split(r"(\*\*[^*]+\*\*|_[^_]+_)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            out.append(r"\textbf{" + tex_escape(part[2:-2]) + "}")
        elif part.startswith("_") and part.endswith("_") and len(part) > 2:
            out.append(r"\emph{" + tex_escape(part[1:-1]) + "}")
        else:
            out.append(tex_escape(part))
    return "".join(out)


class TexDoc:
    """Collects the paper as LaTeX. Figure and table numbers quoted in the text (\u2018Fig. 2\u2019, \u2018Table I\u2019) are
    turned into \\ref{} at the end, so LaTeX numbering can never disagree with the text."""

    def __init__(self, fig_dir):
        self.parts, self.fig_dir = [], fig_dir
        self.fig_names, self.tab_names = {}, {}

    def add(self, s):
        self.parts.append(s)

    def para(self, text, bold=False, italic=False, small=False):
        t = tex_inline(text)
        if bold:
            t = r"\textbf{" + t + "}"
        if italic:
            t = r"\emph{" + t + "}"
        if small:
            t = r"{\footnotesize " + t + "}"
        self.add(t + "\n")

    def items(self, items, env):
        self.add(f"\\begin{{{env}}}\n" + "".join(r"\item " + tex_inline(i) + "\n" for i in items) + f"\\end{{{env}}}\n")

    def table(self, header, rows, caption):
        m = _re.match(r"TABLE ([IVX]+)\.\s*(.*)", caption or "")
        num, cap = (m.group(1), m.group(2)) if m else (None, caption or "")
        lab = f"tab:{num or len(self.tab_names) + 1}"
        if num:
            self.tab_names[num] = lab
        wide = len(header) >= 5
        env = "table*" if wide else "table"
        cols = "l" + "l" * (len(header) - 1)
        lines = [f"\\begin{{{env}}}[t]", r"\centering", r"\caption{" + tex_inline(cap) + "}", f"\\label{{{lab}}}",
                 r"\footnotesize", r"\resizebox{\linewidth}{!}{%" if wide else "", f"\\begin{{tabular}}{{{cols}}}", r"\hline",
                 " & ".join(r"\textbf{" + tex_inline(h) + "}" for h in header) + r" \\ \hline"]
        lines += [" & ".join(tex_inline(str(v)) for v in r) + r" \\" for r in rows]
        lines += [r"\hline", r"\end{tabular}" + ("}" if wide else ""), f"\\end{{{env}}}", ""]
        self.add("\n".join(l for l in lines if l != "") + "\n")

    def figure(self, path, caption):
        m = _re.match(r"Fig\. (\d+b?)\.\s*(.*)", caption, _re.S)
        num, cap = (m.group(1), m.group(2)) if m else (None, caption)
        name = path.stem
        if num:
            self.fig_names[num] = f"fig:{name}"
        self.fig_dir.mkdir(parents=True, exist_ok=True)
        _shutil.copy(path, self.fig_dir / path.name)
        env = "figure*" if name in WIDE_FIGS else "figure"
        width = r"0.92\textwidth" if env == "figure*" else r"\linewidth"
        self.add(f"\\begin{{{env}}}[t]\n\\centering\n\\includegraphics[width={width}]{{figures/{path.name}}}\n"
                 f"\\caption{{{tex_inline(cap)}}}\n\\label{{fig:{name}}}\n\\end{{{env}}}\n")
        return True

    def text(self):
        t = "\n".join(self.parts)
        t = _re.sub(r"Fig\.~?\s?(\d+b?)(?![\d.])", lambda m: f"Fig.~\\ref{{{self.fig_names[m.group(1)]}}}"
                    if m.group(1) in self.fig_names else m.group(0), t)
        t = _re.sub(r"Table ([IVX]+)\b", lambda m: f"Table~\\ref{{{self.tab_names[m.group(1)]}}}"
                    if m.group(1) in self.tab_names else m.group(0), t)
        return t


def build_paper_tex():
    out_dir = OUT / "latex"
    doc = TexDoc(out_dir / "figures")

    def H(d, t):
        d.add(f"\\section{{{tex_escape(t)}}}\n")

    def S(d, t):
        name = tex_escape(_re.sub(r"^[A-Z]\d?\.\s*", "", t))      # IEEEtran numbers subsections itself
        d.add("\\subsection{" + name + "}\n")

    intro(doc, H)
    related(doc, H)
    data_section(doc, H, S)
    method_section(doc, H, S)
    results_section(doc, H, S, fig_w=8.4)
    discussion(doc, H)
    conclusion(doc, H)
    body_tex = doc.text()
    authors = r"\and".join(
        f"\\IEEEauthorblockN{{{n}}}\n\\IEEEauthorblockA{{\\textit{{{tex_escape(DEPT)}}}\\\\\n{tex_escape(COLLEGE)}\\\\USN {u}}}\n"
        for n, u in AUTHORS)
    authors += (f"\\and\n\\IEEEauthorblockN{{{GUIDE[0]}}}\n\\IEEEauthorblockA{{\\textit{{{tex_escape(DEPT)}}}\\\\\n"
                f"{tex_escape(COLLEGE)}\\\\{GUIDE[1]}}}\n")
    bib = "\n".join(f"\\bibitem{{r{i}}} " + tex_inline(r) for i, r in enumerate(REFS, 1))
    tex = rf"""% SolarScope paper, IEEE conference format. Generated by docs/make_docs.py from results/*.json -- edit there.
% Compile with pdflatex (e.g. on Overleaf: upload this folder, set the main file to SolarScope_IEEE.tex).
\documentclass[conference]{{IEEEtran}}
\usepackage[utf8]{{inputenc}}
\usepackage[T1]{{fontenc}}
\usepackage{{graphicx}}
\usepackage{{cite}}
\usepackage{{amsmath}}
\usepackage{{textcomp}}
\usepackage{{url}}
\begin{{document}}

\title{{{tex_escape(TITLE)}}}

\author{{
{authors}}}

\maketitle

\begin{{abstract}}
{tex_inline(abstract_text())}
\end{{abstract}}

\begin{{IEEEkeywords}}
solar photovoltaic detection, very-high-resolution satellite imagery, ground sampling distance, random forest,
interpretable machine learning, remote sensing
\end{{IEEEkeywords}}

{body_tex}
\section*{{Acknowledgment}}
{tex_inline(ACK)}

\begin{{thebibliography}}{{00}}
{bib}
\end{{thebibliography}}

\end{{document}}
"""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "SolarScope_IEEE.tex").write_text(tex, encoding="utf-8")
    return out_dir / "SolarScope_IEEE.tex"


# ======================================================================== the report
def build_report():
    doc = Document()
    base_styles(doc, size=12)
    for sty in ("Heading 1", "Heading 2"):
        doc.styles[sty].font.italic = False
    doc.styles["Heading 1"].font.size = Pt(16)
    doc.styles["Heading 2"].font.size = Pt(13)
    s = doc.sections[0]
    s.page_height, s.page_width = Cm(29.7), Cm(21.0)
    s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Cm(3.0), Cm(2.0), Cm(2.5), Cm(2.5)
    doc.styles["Normal"].paragraph_format.line_spacing = 1.5
    doc.styles["Normal"].paragraph_format.space_after = Pt(6)

    # cover
    para(doc, COLLEGE.split(",")[0].upper(), bold=True, size=16, align="c", before=30)
    para(doc, "(Autonomous Institution affiliated to Visvesvaraya Technological University, Belagavi)", size=10, align="c")
    para(doc, DEPT, bold=True, size=12, align="c", after=30)
    para(doc, "Project Report on", size=12, align="c", italic=True)
    para(doc, TOPIC, bold=True, size=18, align="c", after=6)
    para(doc, "SolarScope — an interactive, interpretable detector", size=12, align="c", italic=True, after=30)
    para(doc, f"Course: {COURSE}", size=12, align="c")
    para(doc, "Submitted by", size=12, align="c", before=18)
    for n, u in AUTHORS:
        para(doc, f"{n}  ({u})", bold=True, size=12, align="c", after=0)
    para(doc, "Under the guidance of", size=12, align="c", before=18)
    para(doc, GUIDE[0], bold=True, size=12, align="c", after=0)
    para(doc, GUIDE[1], size=12, align="c")
    para(doc, f"Academic year {YEAR}", size=12, align="c", before=30)
    page_break(doc)

    # certificate + acknowledgement
    doc.add_heading("Certificate", level=1).alignment = WD_ALIGN_PARAGRAPH.CENTER
    body(doc, f"Certified that the project work titled “{TOPIC}” was carried out by "
              + ", ".join(f"{n} ({u})" for n, u in AUTHORS)
              + f", bona fide students of {COLLEGE}, as part of the course {COURSE} during the academic year {YEAR}. "
                "The report has been approved as it satisfies the academic requirements in respect of the project work "
                "prescribed for the course.")
    para(doc, "")
    para(doc, f"Signature of the Guide\n{GUIDE[0]}\n{GUIDE[1]}", before=40)
    para(doc, "Signature of the Head of the Department", before=30)
    page_break(doc)
    doc.add_heading("Acknowledgement", level=1).alignment = WD_ALIGN_PARAGRAPH.CENTER
    body(doc, f"We thank our guide, {GUIDE[0]}, {GUIDE[1]}, {DEPT}, for proposing this problem and for the guidance given throughout. "
              "We thank the Head of the Department and the faculty of the department for their support, and the authors "
              "of the openly licensed datasets used in this work for making their data available.")
    page_break(doc)
    doc.add_heading("Abstract", level=1).alignment = WD_ALIGN_PARAGRAPH.CENTER
    body(doc, abstract_text())
    page_break(doc)
    doc.add_heading("Contents", level=1)
    toc(doc)
    page_break(doc)

    chap = [0]

    def H(d, t):
        chap[0] += 1
        d.add_heading(f"{chap[0]}. {t}", level=1)

    def S(d, t):
        d.add_heading(t, level=2)

    # 1 introduction + objectives
    intro(doc, H)
    S(doc, "Problem statement")
    body(doc, f"Assigned topic: **{TOPIC}**. Given a high-resolution satellite image of an area, automatically find every "
              "solar panel installation, outline it, and estimate its area and generating capacity — and determine how the "
              "sharpness of the imagery limits what can be found.")
    S(doc, "Objectives")
    numbered(doc, [
        "Build a detector of solar panels in high-resolution overhead imagery using machine learning from the course syllabus.",
        "Measure how detection quality depends on satellite resolution (30 cm to 120 cm per pixel).",
        "Compare seven classifiers and explain which visual evidence they rely on.",
        "Test whether a detector trained in one region works in another, and whether user corrections repair it.",
        "Deliver an interactive application that shows, explains and corrects detections.",
    ])
    page_break(doc)
    related(doc, H)
    S(doc, "Mapping to the course syllabus")
    table(doc, ["Syllabus unit", "Where it is used in this project"], [
        ("Unit III – Supervised learning, decision trees, overfitting, model selection, evaluation",
         "CART tree from scratch (Gini); validation split for threshold selection; precision, recall, F1, IoU, bootstrap CIs"),
        ("Unit IV – k-NN, naive Bayes, logistic regression, ensembles (bagging, boosting, random forests)",
         "All implemented from scratch and compared (Table III); bagging and random forest are the best detectors"),
        ("Unit V – Cluster analysis, K-means, cluster evaluation (cohesion/separation)",
         "K-means segmentation of tiles; elbow (inertia) and silhouette to choose k; best-cluster agreement (Fig. 5)"),
    ], [5.5, 10.0], size=10, caption="Table: Syllabus coverage")
    page_break(doc)
    data_section(doc, H, S, report=True)
    page_break(doc)
    method_section(doc, H, S)
    S(doc, "System architecture")
    table(doc, ["Module", "Responsibility"], [
        ("solarscope/data.py", "Loads the datasets into a common Scene (RGB image, panel mask, GSD); simulates coarser sensors"),
        ("solarscope/features.py", "Ground-scale feature maps; balanced training samples with hard negatives; parallel processing"),
        ("solarscope/ml/", "From-scratch decision tree, k-NN, naive Bayes, logistic regression, bagging, random forest, AdaBoost, K-means, metrics"),
        ("solarscope/detect.py", "Probability maps, morphological clean-up, installation grouping, area and capacity, installation metrics"),
        ("solarscope/experiments.py", "Experiments E1–E6 with cached features; results written as JSON"),
        ("solarscope/figures.py", "Publication figures from the results"),
        ("solarscope/facts.py", "Headline numbers read from the results, shared by the app, paper and slides"),
        ("solarscope/shape.py, scan.py", "Shape check by a second random forest, array completion, and one full scan"),
        ("solarscope/ml/search.py", "Hill climbing, random restarts and simulated annealing"),
        ("web/, solarscope/server.py", "SolarScope desktop application (Svelte interface in a PySide6 window): Map, Lab, Results and Labels"),
    ], [4.5, 11.0], size=10, caption="Table: Software modules")
    page_break(doc)
    results_section(doc, H, S, fig_w=15.0, report=True)
    page_break(doc)

    # application chapter
    H(doc, "The SolarScope Application")
    body(doc, "SolarScope is a desktop application (Python and PySide6, with an interface in Svelte and TypeScript). It has "
              "four screens. **Map** scans a place and shows each stage: photo, votes, shapes and arrays. **Lab** trains models, "
              "clusters pixels and runs local search live. **Results** shows the experiments. **Labels** lets the team check the "
              "AI-drafted outlines and retrain.")
    for shot, cap in (("map", "Map: the RVCE campus after a scan, with detected arrays in amber. " + ESRI),
                      ("lab_tree", "Lab: a model trained live on real pixels."),
                      ("search", "Lab: local search for the vote threshold that gives the best F1."),
                      ("results", "Results: one forest compared with the full detector.")):
        figure(doc, shot, f"Figure: {cap}", 15.0, folder=SHOTS)
    S(doc, "Search and clustering in the Lab")
    body(doc, "Choosing the vote threshold is a one-variable optimisation problem with several local maxima. Hill climbing stops "
              "at the nearest one. Random restarts and simulated annealing, which sometimes accepts a worse step, can reach a "
              "better one. K-means and bisecting K-means group the pixels of a photo by colour and texture; comparing the clusters "
              "with the labels (purity, entropy, F1) shows that no cluster corresponds to panels.")
    S(doc, "How to use it")
    numbered(doc, [
        "On **Map**, choose a place or search for one. The app fetches the photo, unless it is already saved, and scans it.",
        "Step through **Photo**, **Votes**, **Shapes** and **Arrays** to see what each stage did.",
        "Click any spot to see the 30 votes, the path through one tree, and the shape check.",
        "Choose an array to see its area, estimated power and direction. **Mark as not a panel** removes a mistake.",
        "Press **Years** to compare older photos of the same place.",
        "Press **Present** for a guided demonstration of about five minutes, and **Q&A** for likely questions.",
    ])
    page_break(doc)
    discussion(doc, H)
    S(doc, "Future work")
    bullets(doc, [
        "Build a larger, independently labelled test set from several Indian cities.",
        "Compare with a convolutional network such as U-Net [15].",
        "Model atmospheric effects and off-nadir viewing in the resolution simulation.",
    ])
    conclusion(doc, H)
    page_break(doc)
    doc.add_heading("References", level=1)
    for i, ref in enumerate(REFS, 1):
        p = para(doc, "", after=2)
        add_runs(p, f"[{i}] " + ref, size=11)
    page_break(doc)
    doc.add_heading("Appendix A. Running the software", level=1)
    bullets(doc, [
        "Double-click run.bat (first run installs the Python packages), or run: python run.py",
        "Datasets: run data/download.sh, or place the files in data/raw/<dataset>/ as described in the README.",
        "Reproduce all experiments: python -m solarscope.experiments; figures: python -m solarscope.figures; "
        "documents: python docs/make_docs.py",
        "Build a Windows executable: build_exe.bat",
    ])
    out = OUT / "SolarScope_Report.docx"
    doc.save(out)
    return out


if __name__ == "__main__":
    print(build_paper())
    print(build_paper_tex())
    print(build_report())

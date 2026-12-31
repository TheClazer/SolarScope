"""Builds the RVCE Experiential Learning report in the department's report format.

The format (letterhead, watermark, page border, fonts, spacing, section layout) is taken from a previous RVCE
EL report that is used only as a template:   python docs/make_el_report.py "<template.docx>"
Only its formatting is kept: every paragraph of its text is replaced. All numbers come from results/*.json.
"""
import copy
import importlib.util
import json
import re
import sys
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from solarscope.facts import facts  # noqa: E402

DEFAULT_TEMPLATE = Path.home() / "Desktop" / "DAA EL REPORT (final).docx"
OUT = ROOT / "docs" / "SolarScope_Report_RVCE.docx"
FIG = ROOT / "figures"
SHOT = ROOT / "docs" / "screenshots"

TITLE = "Automated Detection of Solar Panel Installations Using High-Resolution Satellite Images"
COURSE = "Artificial Intelligence and Machine Learning – IS353IA"
YEAR, YEAR_SHORT, SEM = "2026-2027", "2026-27", "Fifth"
STUDENTS = [("Rayyan Shaikh", "1RV24CY044"), ("Pooja Nagesh", "1RV24CY038"), ("Aiman Suhana", "1RV25CY400")]
GUIDE, DESIG = "Prof. Mekhala Vinod Purohit", "Assistant Professor"
DEGREE = "Bachelor of Engineering in Computer Science and Engineering (CY)"

_spec = importlib.util.spec_from_file_location("make_docs", ROOT / "docs" / "make_docs.py")
_md = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_md)
REFS = _md.REFS

F = facts()
E1 = json.loads((ROOT / "results" / "e1_connecticut.json").read_text(encoding="utf-8"))
E6 = json.loads((ROOT / "results" / "e6_adaptation.json").read_text(encoding="utf-8"))
RV = F["rvce"]
SR, SC = (json.loads((ROOT / "results" / f"shape_{n}.json").read_text(encoding="utf-8")) for n in ("rvce", "connecticut"))


def pc(x):
    return f"{x * 100:.0f}%"


# ======================================================================== low-level XML helpers
def text_of(el):
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def runs_rpr(p):
    """rPr of the first run that carries text (the paragraph's look)."""
    for r in p.iter(qn("w:r")):
        if text_of(r).strip():
            rp = r.find(qn("w:rPr"))
            return copy.deepcopy(rp) if rp is not None else OxmlElement("w:rPr")
    return OxmlElement("w:rPr")


def _set_flag(rpr, tag, on):
    el = rpr.find(qn(tag))
    if el is not None:
        rpr.remove(el)
    if on is None:
        if el is not None:
            rpr.append(el)
        return
    new = OxmlElement(tag)
    if not on:
        new.set(qn("w:val"), "0")
    # keep schema order: b/i go near the front
    rpr.insert(0, new)


def set_runs(p, segments, base_rpr=None):
    """Replace all runs of paragraph element p. segments: str or list of (text, bold, italic); None keeps base."""
    if isinstance(segments, str):
        segments = [(segments, None, None)]
    base = base_rpr if base_rpr is not None else runs_rpr(p)
    for child in list(p):
        if child.tag in (qn("w:r"), qn("w:hyperlink"), qn("w:bookmarkStart"), qn("w:bookmarkEnd"),
                         qn("w:proofErr"), qn("w:smartTag"), qn("w:ins"), qn("w:del")):
            p.remove(child)
    for txt, b, i in segments:
        r = OxmlElement("w:r")
        rpr = copy.deepcopy(base)
        for tag in ("w:bCs", "w:iCs"):
            e = rpr.find(qn(tag))
            if e is not None:
                rpr.remove(e)
        _set_flag(rpr, "w:i", i)
        _set_flag(rpr, "w:b", b)
        r.append(rpr)
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = txt
        r.append(t)
        p.append(r)
    return p


def rich(s):
    """'**bold** and _italic_' -> segments."""
    out = []
    for part in re.split(r"(\*\*.+?\*\*|(?<!\w)_[^_]+?_(?!\w))", s):
        if not part:
            continue
        if part.startswith("**"):
            out.append((part[2:-2], True, None))
        elif part.startswith("_") and part.endswith("_"):
            out.append((part[1:-1], None, True))
        else:
            out.append((part, None, None))
    return out


def ppr(p):
    pp = p.find(qn("w:pPr"))
    if pp is None:
        pp = OxmlElement("w:pPr")
        p.insert(0, pp)
    return pp


def strip_num(p):
    pp = ppr(p)
    n = pp.find(qn("w:numPr"))
    if n is not None:
        pp.remove(n)
    ind = pp.find(qn("w:ind"))
    if ind is not None:
        pp.remove(ind)


def set_align(p, val):
    pp = ppr(p)
    jc = pp.find(qn("w:jc"))
    if jc is None:
        jc = OxmlElement("w:jc")
        pp.append(jc)
    jc.set(qn("w:val"), val)


def set_outline(p, level):
    pp = ppr(p)
    o = pp.find(qn("w:outlineLvl"))
    if o is None:
        o = OxmlElement("w:outlineLvl")
        pp.append(o)
    o.set(qn("w:val"), str(level))


def page_break_before(p):
    pp = ppr(p)
    if pp.find(qn("w:pageBreakBefore")) is None:
        pp.insert(1 if pp.find(qn("w:pStyle")) is not None else 0, OxmlElement("w:pageBreakBefore"))


def keep_next(p):
    pp = ppr(p)
    if pp.find(qn("w:keepNext")) is None:
        pp.insert(1 if pp.find(qn("w:pStyle")) is not None else 0, OxmlElement("w:keepNext"))


def fix_ppr_order(p):
    """Word is strict about pPr child order; re-sort the children we touch."""
    order = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr", "suppressLineNumbers",
             "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap", "overflowPunct", "topLinePunct",
             "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind", "contextualSpacing",
             "mirrorIndents", "suppressOverlap", "jc", "textDirection", "textAlignment", "textboxTightWrap",
             "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange"]
    pp = p.find(qn("w:pPr"))
    if pp is None:
        return
    kids = list(pp)
    kids.sort(key=lambda e: order.index(e.tag.split("}")[1]) if e.tag.split("}")[1] in order else 99)
    for k in kids:
        pp.remove(k)
    for k in kids:
        pp.append(k)


# ======================================================================== builder
class Builder:
    def __init__(self, template):
        self.doc = docx.Document(str(template))
        self.body = self.doc.element.body
        els = list(self.body)
        find = lambda start, cond: next(e for e in els if text_of(e).strip().startswith(start) and cond(e))
        anyp = lambda e: e.tag == qn("w:p")
        self.P = {
            "ch": copy.deepcopy(find("CHAPTER 1: INTRODUCTION", anyp)),
            "h2": copy.deepcopy(find("1.1 Overview and Objective", anyp)),
            "h3": copy.deepcopy(find("1.3.1 Clear Statement", anyp)),
            "body": copy.deepcopy(find("Autonomous agents operating", anyp)),
            "bul": copy.deepcopy(find("Temporal Blindness", anyp)),
            "num": copy.deepcopy(find("Setup state", anyp)),
            "figt": copy.deepcopy(find("Figure 1", anyp)),
            "refh": copy.deepcopy(find("REFERENCES", anyp)),
            "ref": copy.deepcopy(find("E. W. Dijkstra", anyp)),
            "apph": copy.deepcopy(find("APPENDIX A", anyp)),
            "tbl": copy.deepcopy(next(e for e in els if e.tag == qn("w:tbl") and "Study" in text_of(e))),
        }
        cap = None
        for i, e in enumerate(els):
            if text_of(e).strip().startswith("Interactive editor with tool palette"):
                cap = e
                break
        self.P["figc"] = copy.deepcopy(cap)
        self.els = els
        self.anchor = None          # new content is inserted before this element
        self.fig_n = {}
        self.tab_n = {}
        self.chapter = 0

    # ---------------- front matter
    def front_matter(self):
        els = self.els
        by = lambda start: next(e for e in els if text_of(e).strip().startswith(start))
        set_runs(by("Temporal Disaster Navigator"), TITLE)
        set_runs(by("Design and Analysis of Algorithms"), COURSE)
        # cover: students table, guide table, year
        tables = self.doc.tables
        names = tables[0]
        for r, (n, u) in zip(names.rows, STUDENTS + [("", "")] * 4):
            for c, txt in zip(r.cells, (n, u)):
                p = c.paragraphs[0]._p
                if txt:
                    set_runs(p, txt, runs_rpr(names.rows[0].cells[0].paragraphs[0]._p) if c is r.cells[0]
                             else runs_rpr(names.rows[0].cells[1].paragraphs[0]._p))
        g = tables[1].rows[0].cells[0]
        gp = [p for p in g.paragraphs if p.text.strip()]
        set_runs(gp[0]._p, GUIDE)
        set_runs(gp[1]._p, DESIG)
        set_runs(by("2025-2026"), YEAR)
        # certificate
        cert = by("Certified that the project work titled")
        names_s = ", ".join(f"{n} ({u})" for n, u in STUDENTS[:-1]) + f" and {STUDENTS[-1][0]} ({STUDENTS[-1][1]})"
        set_runs(cert, [("Certified that the project work titled ", None, None), (TITLE, True, True),
                        (" is carried out by ", None, None), (names_s, True, None),
                        (" who are bonafide students of RV College of Engineering, Bengaluru, in partial fulfilment for "
                         "the award of degree of ", None, None), (DEGREE, True, None), (" of the ", None, None),
                        ("Visvesvaraya Technological University", True, None),
                        (f", Belagavi during the academic year {YEAR}. It is certified that all corrections/suggestions "
                         "indicated for the Internal Assessment have been incorporated in the report deposited in the "
                         "departmental library. The report has been approved as it satisfies the academic requirements in "
                         "respect of experiential learning work prescribed by the institution for the said degree.", None, None)])
        gn = by("Guide Name:")
        t = text_of(gn)
        set_runs(gn, t.replace("Dr. Manonmani S", GUIDE))
        # declaration
        dec = by("We, Rayyan Shaikh")
        set_runs(dec, [("We, ", None, None), (", ".join(n for n, _ in STUDENTS[:-1]) + f" and {STUDENTS[-1][0]}", True, None),
                       (f", students of {SEM} semester B.E., department of Computer Science and Engineering, RV College of "
                        "Engineering, Bengaluru, hereby declare that the Experiential Learning (Lab) project titled ", None, None),
                       (f"‘{TITLE}’", True, True),
                       (" has been carried out by us and submitted in partial fulfilment for the award of degree of ", None, None),
                       (DEGREE, True, None), (f" during the academic year {YEAR_SHORT}.", None, None)])
        n1 = by("Rayyan Shaikh (1RV24CY044)")
        n2 = by("Pooja Nagesh (1RV24CY038)")
        set_runs(n1, f"{STUDENTS[0][0]} ({STUDENTS[0][1]})")
        set_runs(n2, f"{STUDENTS[1][0]} ({STUDENTS[1][1]})")
        n3 = copy.deepcopy(n2)
        set_runs(n3, f"{STUDENTS[2][0]} ({STUDENTS[2][1]})")
        n2.addnext(n3)
        # abstract: three paragraphs after the ABSTRACT heading
        ab = by("ABSTRACT")
        paras = []
        e = ab.getnext()
        while e is not None and not e.xpath("./w:pPr/w:sectPr"):
            if text_of(e).strip():
                paras.append(e)
            e = e.getnext()
        texts = abstract_paragraphs()
        for p_el, txt in zip(paras, texts):
            set_runs(p_el, rich(txt))
        for extra in paras[len(texts):]:
            extra.getparent().remove(extra)

    # ---------------- table of contents page + remove the old chapters
    def reset_body(self):
        els = list(self.body)
        toc_title = next(e for e in els if text_of(e).strip() == "Table of Contents")
        page_no = toc_title.getnext()
        sect = next(e for e in els[els.index(page_no):] if e.tag == qn("w:p") and e.xpath("./w:pPr/w:sectPr"))
        e = page_no.getnext()
        while e is not sect:
            nxt = e.getnext()
            self.body.remove(e)
            e = nxt
        set_runs(sect, [])
        self.anchor = sect
        # TOC field
        p = copy.deepcopy(self.P["body"])
        strip_num(p)
        set_runs(p, [])
        r = OxmlElement("w:r")
        r.append(runs_rpr(self.P["body"]))
        for tag, txt in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None),
                         (None, "Right-click and choose Update Field to show the contents."), ("end", None)):
            if tag:
                fc = OxmlElement("w:fldChar")
                fc.set(qn("w:fldCharType"), tag)
                r.append(fc)
            elif txt.startswith("TOC"):
                it = OxmlElement("w:instrText")
                it.set(qn("xml:space"), "preserve")
                it.text = txt
                r.append(it)
            else:
                t = OxmlElement("w:t")
                t.text = txt
                r.append(t)
        p.append(r)
        self.add(p)
        # the TOC entries take Times New Roman like the rest of the document
        for lvl in (1, 2):
            try:
                st = self.doc.styles[f"TOC {lvl}"]
            except KeyError:
                st = self.doc.styles.add_style(f"TOC {lvl}", 1)
            st.font.name = "Times New Roman"
            st.font.size = docx.shared.Pt(12)
            st.paragraph_format.left_indent = Inches(0.3 * (lvl - 1))
            st.paragraph_format.space_after = docx.shared.Pt(2)

    # ---------------- content primitives
    def add(self, el):
        self.anchor.addprevious(el)
        return el

    def chapter_h(self, title):
        self.chapter += 1
        p = copy.deepcopy(self.P["ch"])
        set_runs(p, f"CHAPTER {self.chapter}: {title.upper()}")
        page_break_before(p)
        set_outline(p, 0)
        keep_next(p)
        fix_ppr_order(p)
        return self.add(p)

    def h2(self, txt):
        p = copy.deepcopy(self.P["h2"])
        set_runs(p, txt)
        set_outline(p, 1)
        keep_next(p)
        fix_ppr_order(p)
        return self.add(p)

    def h3(self, txt):
        p = copy.deepcopy(self.P["h3"])
        set_runs(p, txt)
        keep_next(p)
        fix_ppr_order(p)
        return self.add(p)

    def para(self, txt, align=None):
        p = copy.deepcopy(self.P["body"])
        strip_num(p)
        set_runs(p, rich(txt))
        if align:
            set_align(p, align)
        fix_ppr_order(p)
        return self.add(p)

    def bullets(self, items):
        for it in items:
            p = copy.deepcopy(self.P["bul"])
            set_runs(p, rich(it), runs_rpr(self.P["body"]))
            self.add(p)

    def numbered(self, items):
        p0 = copy.deepcopy(self.P["num"])
        num_id = self._new_num(p0)
        for it in items:
            p = copy.deepcopy(p0)
            set_runs(p, rich(it), runs_rpr(self.P["body"]))
            np_ = p.find(qn("w:pPr")).find(qn("w:numPr"))
            np_.find(qn("w:numId")).set(qn("w:val"), str(num_id))
            self.add(p)

    def _new_num(self, p):
        """A fresh w:num on the same abstract list, so each numbered list restarts at 1."""
        numbering = self.doc.part.numbering_part.element
        old = p.find(qn("w:pPr")).find(qn("w:numPr")).find(qn("w:numId")).get(qn("w:val"))
        src = next(n for n in numbering.findall(qn("w:num")) if n.get(qn("w:numId")) == old)
        abs_id = src.find(qn("w:abstractNumId")).get(qn("w:val"))
        new_id = max(int(n.get(qn("w:numId"))) for n in numbering.findall(qn("w:num"))) + 1
        num = OxmlElement("w:num")
        num.set(qn("w:numId"), str(new_id))
        a = OxmlElement("w:abstractNumId")
        a.set(qn("w:val"), abs_id)
        num.append(a)
        ov = OxmlElement("w:lvlOverride")
        ov.set(qn("w:ilvl"), "0")
        so = OxmlElement("w:startOverride")
        so.set(qn("w:val"), "1")
        ov.append(so)
        num.append(ov)
        numbering.append(num)
        return new_id

    def figure(self, path, title, caption, width_in=6.0):
        n = self.fig_n.setdefault(self.chapter, 0) + 1
        self.fig_n[self.chapter] = n
        label = f"Figure {self.chapter}.{n}"
        t = copy.deepcopy(self.P["figt"])
        for d in list(t.iter(qn("w:drawing"))):
            r = d.getparent()
            r.getparent().remove(r)
        strip_num(t)
        set_runs(t, [(f"{label} — {title}", True, None)])
        set_align(t, "center")
        keep_next(t)
        fix_ppr_order(t)
        self.add(t)
        ip = copy.deepcopy(self.P["body"])
        strip_num(ip)
        set_runs(ip, [])
        set_align(ip, "center")
        keep_next(ip)
        fix_ppr_order(ip)
        self.add(ip)
        Paragraph(ip, self.doc._body).add_run().add_picture(str(path), width=Inches(width_in))
        c = copy.deepcopy(self.P["figc"])
        strip_num(c)
        set_runs(c, [(caption, None, True)], runs_rpr(self.P["figc"]))
        set_align(c, "center")
        fix_ppr_order(c)
        self.add(c)
        return label

    def table(self, title, header, rows, widths=None, size_half_pts=21):
        n = self.tab_n.setdefault(self.chapter, 0) + 1
        self.tab_n[self.chapter] = n
        label = f"Table {self.chapter}.{n}"
        t = copy.deepcopy(self.P["figt"])
        for d in list(t.iter(qn("w:drawing"))):
            r = d.getparent()
            r.getparent().remove(r)
        strip_num(t)
        set_runs(t, [(f"{label} — {title}", True, None)])
        set_align(t, "center")
        keep_next(t)
        fix_ppr_order(t)
        self.add(t)
        tbl = copy.deepcopy(self.P["tbl"])
        trs = tbl.findall(qn("w:tr"))
        head_tr, body_tr = trs[0], trs[1]
        for tr in trs:
            tbl.remove(tr)
        grid = tbl.find(qn("w:tblGrid"))
        total = sum(int(gc.get(qn("w:w"))) for gc in grid.findall(qn("w:gridCol")))
        ncol = len(header)
        widths = widths or [1] * ncol
        ws = [int(total * w / sum(widths)) for w in widths]
        for gc in list(grid):
            grid.remove(gc)
        for w in ws:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(w))
            grid.append(gc)
        for vals, proto in ([(header, head_tr)] + [(r, body_tr) for r in rows]):
            tr = copy.deepcopy(proto)
            tcs = tr.findall(qn("w:tc"))
            tc0 = tcs[0]
            for tc in tcs:
                tr.remove(tc)
            for v, w in zip(vals, ws):
                tc = copy.deepcopy(tc0)
                tcw = tc.find(qn("w:tcPr")).find(qn("w:tcW")) if tc.find(qn("w:tcPr")) is not None else None
                if tcw is not None:
                    tcw.set(qn("w:w"), str(w))
                    tcw.set(qn("w:type"), "dxa")
                ps = tc.findall(qn("w:p"))
                for extra in ps[1:]:
                    tc.remove(extra)
                p = ps[0]
                base = runs_rpr(p)
                for tag in ("w:sz", "w:szCs"):
                    e = base.find(qn(tag))
                    if e is None:
                        e = OxmlElement(tag)
                        base.append(e)
                    e.set(qn("w:val"), str(size_half_pts))
                set_runs(p, rich(str(v)) if proto is body_tr else [(str(v), True, None)], base)
                tr.append(tc)
            tbl.append(tr)
        self.add(tbl)
        sp = copy.deepcopy(self.P["body"])
        strip_num(sp)
        set_runs(sp, [])
        self.add(sp)
        return label

    def references(self):
        h = copy.deepcopy(self.P["refh"])
        set_runs(h, "REFERENCES")
        page_break_before(h)
        set_outline(h, 0)
        fix_ppr_order(h)
        self.add(h)
        p0 = copy.deepcopy(self.P["ref"])
        num_id = self._new_num(p0)
        for ref in REFS:
            p = copy.deepcopy(p0)
            p.find(qn("w:pPr")).find(qn("w:numPr")).find(qn("w:numId")).set(qn("w:val"), str(num_id))
            set_runs(p, rich(ref))
            self.add(p)

    def appendix(self, title):
        h = copy.deepcopy(self.P["apph"])
        set_runs(h, title)
        page_break_before(h)
        set_outline(h, 0)
        fix_ppr_order(h)
        return self.add(h)

    def save(self, path):
        # the template's last section is empty: make it continuous so it does not add a blank page
        last = self.body.find(qn("w:sectPr"))
        t = last.find(qn("w:type"))
        if t is None:
            t = OxmlElement("w:type")
            last.insert(0, t)
        t.set(qn("w:val"), "continuous")
        self.doc.core_properties.title = TITLE
        self.doc.core_properties.author = ", ".join(n for n, _ in STUDENTS)
        self.doc.core_properties.comments = ""
        self.doc.save(str(path))


# ======================================================================== content
def abstract_paragraphs():
    lo, hi = F["objrec_range"]
    return [
        f"This project, titled **{TITLE}**, builds a system that finds rooftop and ground-mounted solar photovoltaic (PV) "
        "installations in very-high-resolution satellite imagery, counts them and estimates their panel area and power "
        "capacity. Small rooftop systems are spreading faster than official registers can track them, and satellites "
        "are the practical way to map them at city scale. Satellites, however, differ widely in sharpness, from about "
        "0.3 m per pixel (WorldView-3 class) to 0.8 m (Gaofen-2) and coarser, and sharper imagery costs far more. The "
        "central question of this work is therefore: how sharp must satellite imagery be for automated detection of "
        "solar panel installations?",
        "The methodology uses interpretable machine learning implemented from scratch in NumPy. Twenty hand-designed "
        "per-pixel features describing colour, texture, geometry and context are computed over windows of fixed ground "
        "size (1.2 m, 4.8 m and 12 m), so that the same feature measures the same physical quantity at every resolution. "
        "Seven classifiers (decision tree, k-nearest neighbours, naive Bayes, logistic regression, bagging, random forest "
        "and AdaBoost) are trained on four open datasets from the USA, China and Germany, and K-means is used for "
        "unsupervised segmentation. Coarser sensors are simulated by area-averaging, and pixels are grouped into "
        "installations so that results are reported per installation and not only per pixel. A desktop application, "
        "SolarScope, shows every detection, explains each decision through its twenty clues and learns from user "
        "corrections.",
        f"Experiments on unseen test tiles show that tree ensembles perform best (pixel F1 {F['best_f1']:.2f}, "
        f"{pc(F['best_obj_recall'])} of installations found). When the detector is retrained for each sensor, "
        f"{pc(lo)} to {pc(hi)} of installations are still found at every sharpness from 0.30 m to 1.20 m, but reusing a "
        f"0.30 m detector on 0.80 m imagery lowers pixel F1 from {F['f1_80_retrained']:.2f} to {F['f1_80_fine']:.2f}. "
        f"Small installations (under 15 m²) are the hardest at every resolution. A case study on the RVCE campus in "
        f"Bengaluru shows that detectors trained in the USA and Germany find none of its {RV['n_true']} installations, while "
        f"a detector trained on nearby Bengaluru areas finds {round(RV['detectors']['Trained in Bengaluru + object fill']['obj_recall'] * RV['n_true'])}. "
        "The work concludes that detectors must be trained for both the sensor and the region.",
    ]


def chapter1(b):
    b.chapter_h("Introduction")
    b.h2("1.1 Overview and Objective")
    b.para("Solar photovoltaic capacity is growing quickly, and a large share of new capacity is installed on rooftops "
           "by households and small businesses. Electricity distribution companies, city planners and researchers need "
           "to know where these systems are and how large they are, but official registers are usually incomplete for "
           "small installations. Very-high-resolution (VHR) satellites photograph entire cities regularly, so the "
           "installations visible on rooftops can, in principle, be mapped automatically.")
    b.para("The objective of this project is to detect solar panel installations in high-resolution satellite images "
           "automatically, to report each installation with its area and estimated capacity, and to measure how the "
           "quality of detection depends on the sharpness (ground sampling distance, GSD) of the satellite image. The "
           "result is SolarScope, an interpretable detector and desktop application, together with a controlled "
           "resolution study.")
    b.h3("1.1.1 Evolution of the System")
    b.para("The project was developed in three phases:")
    b.bullets(["**Phase I: Classical detector.** Dataset loaders, twenty ground-scale features and seven classifiers "
               "implemented from scratch in NumPy, evaluated on unseen test tiles.",
               "**Phase II: Resolution and transfer study.** Simulated sensors from 0.30 m to 1.20 m per pixel, real "
               "satellite data from China (Gaofen-2) and Germany (WorldView-3), and cross-region transfer experiments.",
               "**Phase III: Application and case study.** The SolarScope desktop application with explanations and "
               "click-to-correct retraining, and a case study on the RVCE campus using Bengaluru satellite imagery."])
    b.h3("1.1.2 Significance and Applicability")
    b.para("Knowing where rooftop solar is installed helps distribution companies plan the grid, helps governments track "
           "renewable-energy targets and helps researchers estimate generation. Measuring how much image sharpness is "
           "needed has a direct cost implication: imagery at 0.3 m is several times more expensive than imagery at "
           "0.8 m to 1 m, so a clear answer allows mapping projects to buy only the resolution they need.")

    b.h2("1.2 Literature Survey")
    b.table("Summary of related work", ["Study / Reference", "Key Contributions & Findings", "Relevance to Current Project"], [
        ["Bradbury et al. (2016) [1]", "Released polygon labels of more than 19,000 PV arrays over 0.3 m aerial imagery of four Californian cities.",
         "Source of the Modesto dataset used for training and testing."],
        ["Malof et al. (2016) [5]", "Detected PV arrays in aerial imagery with hand-crafted colour and texture features and a random forest.",
         "Shows that classical features can detect panels; this work extends the idea with ground-scale features and resolution analysis."],
        ["Malof et al. (2016) [6]", "Compared a convolutional neural network with a random forest on aerial imagery.",
         "Motivates comparing classical models fairly before moving to deep learning."],
        ["Yu et al., DeepSolar (2018) [8]", "Built a nationwide database of US solar deployments using deep learning on aerial imagery.",
         "Shows the value of large-scale mapping; relies on sharp aerial imagery and a black-box model."],
        ["Malof et al., SolarMapper (2019) [7]", "Estimated solar array location, size and capacity with deep learning.",
         "Source of the Connecticut imagery and labels; motivates per-installation capacity estimates."],
        ["Jiang et al. (2021) [2]", "Published a multi-resolution PV dataset (0.1 m, 0.3 m, 0.8 m) from aerial, UAV and Gaofen-2 satellite imagery.",
         "Source of the real 0.8 m satellite data (PV08) used in this work."],
        ["Clark and Pacifici (2023) [3]", "Released labelled WorldView-3 satellite chips (0.31 m) of solar panels.",
         "Provides real satellite imagery to confirm the resolution findings."],
        ["Kasmi et al. (2024) [9]", "Showed that deep models for rooftop PV become unreliable when the image scale or region changes.",
         "Directly motivates measuring resolution and region effects with interpretable models."],
        ["Ortiz et al. (2022) [10]", "Mapped utility-scale solar farms across India from satellite imagery.",
         "Indian context, but only for large farms; small rooftop systems remain unmapped."],
    ], widths=[1.15, 1.9, 1.9])

    b.h2("1.3 Problem Statement and Definition")
    b.h3("1.3.1 Clear Statement of the Problem")
    b.para("Given a very-high-resolution satellite image, automatically identify every solar panel installation, outline "
           "its panels, and estimate its area and capacity; and determine how the reliability of this detection changes "
           "as the ground sampling distance of the satellite image increases from 0.30 m to 1.20 m per pixel.")
    b.h3("1.3.2 Context and Significance of the Problem")
    b.para("Rooftop panels are small: a typical home system covers only 10 to 30 m², which is a few hundred pixels at "
           "0.3 m but only a few dozen at 0.8 m. As the image gets coarser, panels blur into dark patches that resemble "
           "shadows, dark roofs, water tanks and vehicles. A method that works on sharp aerial photographs may therefore "
           "fail on the satellite imagery that is actually affordable at city scale.")
    b.h3("1.3.3 Identification of Research Gaps")
    b.para("A review of the literature shows the following gaps:")
    b.bullets(["**Resolution dependence is rarely measured per installation.** Most studies report pixel scores at a "
               "single resolution, so it is unclear how many installations are lost on coarser satellites.",
               "**Transfer across regions is rarely tested.** Detectors are usually trained and tested in the same "
               "country, so it is unknown whether they work on Indian rooftops.",
               "**Decisions are not explained.** Deep models give a map but cannot show why a roof was flagged, which "
               "makes errors hard to diagnose and correct."])
    b.h3("1.3.4 Consequences of Unaddressed Issues")
    b.bullets(["Mapping projects may buy expensive imagery they do not need, or cheap imagery that misses most rooftop systems.",
               "Detectors trained abroad may be deployed in India and silently miss most installations.",
               "Users cannot verify or correct a black-box map, which reduces trust in the resulting statistics."])
    b.h3("1.3.5 Proposed Solution Definition")
    b.para("SolarScope describes every pixel by twenty interpretable features measured at fixed ground scales, classifies "
           "it with classical machine-learning models, groups the detected pixels into installations, and reports area "
           "and capacity. The same pipeline is run at seven simulated satellite resolutions and on real satellite data "
           "from three countries, which makes the effect of sharpness and region directly measurable.")

    b.h2("1.4 Objectives")
    b.h3("1.4.1 Main Objective")
    b.para("To design, implement and evaluate an interpretable system for the automated detection of solar panel "
           "installations in high-resolution satellite images, and to determine how sharp the imagery must be.")
    b.h3("1.4.2 Specific Objectives")
    b.bullets(["**Feature design:** describe each pixel with colour, texture, geometry and context features computed at "
               "fixed ground sizes, so that they mean the same thing at every resolution.",
               "**Classifier comparison:** implement and compare seven supervised classifiers from scratch.",
               "**Resolution study:** measure pixel-level and installation-level detection from 0.30 m to 1.20 m, with "
               "and without retraining for the sensor.",
               "**Transfer study:** test detectors across four datasets and three countries, and on the RVCE campus.",
               "**Interpretability:** explain each decision and analyse which feature groups matter (ablation).",
               "**Application:** build a desktop application that detects, explains and learns from user corrections."])


def chapter2(b):
    b.chapter_h("Solution Design")
    b.h2("2.1 Technology Stack and Rationale")
    b.bullets(["**Programming language:** Python 3.11, chosen for its scientific ecosystem and readability.",
               "**Numerical computing:** NumPy and SciPy (image filters, morphology, connected components). All "
               "machine-learning algorithms are written from scratch on NumPy; no machine-learning library is used.",
               "**Imaging:** Pillow for image input/output and area-averaging resampling.",
               "**Desktop application:** a Svelte and TypeScript interface with MapLibre maps, shown in a PySide6 (Qt for Python) window.",
               "**Figures and documents:** Matplotlib for figures, python-docx for reports, PyInstaller for the Windows executable."])
    b.h2("2.2 System Architecture")
    b.para("The system is organised in four layers. The data layer loads each dataset into a common scene format "
           "(image, panel mask and GSD) and simulates coarser sensors. The feature layer computes the twenty per-pixel "
           "features. The learning layer contains the classifiers, the experiments and the post-processing. The "
           "application layer caches trained detectors and provides the desktop interface.")
    b.figure(FIG / "el_architecture.png", "System architecture", "Four layers from raw data to the desktop application.", 6.2)
    b.h2("2.3 Ground-Scale Feature Design")
    b.para("Each feature is computed over a window of fixed size on the ground rather than a fixed number of pixels, "
           "so the window covers the same physical area at 0.3 m and at 1.2 m per pixel. Three window sizes are used: "
           "1.2 m (about one panel module), 4.8 m (a roof section) and 12 m (a whole roof or block of panel rows).")
    from solarscope.features import FEATURES
    groups = {}
    for n, g in FEATURES:
        groups.setdefault(g, []).append(n)
    why = {"colour": "Panels are dark, slightly blue and weakly saturated.",
           "texture": "Panels show a fine, regular grid of cells.",
           "geometry": "Panels have straight edges in one dominant direction.",
           "context": "Panels are darker and bluer than the roof they sit on."}
    b.table("The twenty features in four groups",
            ["Group", "Features", "What it captures"],
            [[g.capitalize(), ", ".join(ns), why[g]] for g, ns in groups.items()], widths=[0.8, 2.6, 1.6])
    b.h2("2.4 Selection and Justification of Models and Data Structures")
    b.bullets(["**Decision tree (CART):** interpretable yes/no questions on the features; the basis of the ensembles.",
               "**Random forest and bagging:** many trees on bootstrap samples reduce variance; random forest also "
               "samples features at each split [11], [12].",
               "**AdaBoost (SAMME):** shallow trees trained in sequence, each focusing on the previous mistakes [13].",
               "**k-nearest neighbours:** an instance-based baseline that compares a pixel with stored examples.",
               "**Gaussian naive Bayes and logistic regression:** probabilistic and linear baselines.",
               "**K-means and bisecting K-means:** colour regions for the object fill, and a test of whether clusters alone isolate panels.",
               "**Second random forest:** accepts or rejects each detected blob by its shape and surroundings.",
               "**Hill climbing, random restarts and simulated annealing:** search for the best vote threshold in the Lab.",
               "**Data structures:** images and feature maps are NumPy arrays (height × width × 20); trees are stored "
               "as linked node objects with feature, threshold and class counts; installations are connected "
               "components labelled with SciPy."])
    b.h2("2.5 Flow Chart and its Description")
    b.figure(FIG / "el_flowchart.png", "Flow chart of SolarScope", "Processing of one image. The shape check and completion (steps 8 and 9) run just before the installations are grouped.", 5.3)
    b.numbered(["**Load:** a satellite image is loaded at its native GSD.",
                "**Resample:** the image is area-averaged to the chosen sensor sharpness (0.30 m to 1.20 m).",
                "**Features:** the twenty ground-scale features are computed for every pixel.",
                "**Detector:** the classifier trained for this source and GSD is loaded from the cache, or trained once.",
                "**Probability map:** the classifier gives a panel probability for every pixel.",
                "**Clean-up:** the map is thresholded, cleaned with morphological opening and closing, and blobs under 2 m² are removed.",
                "**Object fill (region-specific):** for regions where arrays fill whole roofs, detections grow to the whole uniform region.",
                "**Shape check:** a second random forest rejects blobs that do not look like an array.",
                "**Completion:** weaker blobs beside an accepted one are kept, and each array fills its rectangle.",
                "**Installations:** panels closer than 3 m are grouped into one installation; area and capacity are computed.",
                "**Result and correction:** the result is shown and scored if labels exist; the user can mark mistakes and retrain."])


def chapter3(b):
    b.chapter_h("Implementation Details")
    b.para("This chapter describes the implementation in the order requested: dataset source and metadata, "
           "preprocessing, model training (including hyperparameters and epochs), validation, testing and "
           "post-processing, followed by the code organisation.")
    # ---------------- 3.1
    b.h2("3.1 Dataset Source and Metadata")
    b.para("Four public datasets and one case-study area are used. Every dataset is split by tile, so pixels from the "
           "same tile never appear in both training and testing.")
    b.table("Dataset sources and metadata", ["Dataset", "Source / provider", "Sensor and GSD", "Labels", "Licence", "Tiles (fit / val / test)"], [
        ["Connecticut, USA", "SolarMapper / CT ECO orthoimagery [7]", "Aerial, resampled to 0.30 m", "Panel polygons (masks)", "CC BY 4.0", "46 / 11 / 30"],
        ["Modesto, USA", "Bradbury et al., Duke University [1]", "Aerial, 0.30 m", "Panel polygons", "CC0", "45 / 11 / 24"],
        ["China (PV08)", "Jiang et al., Zenodo 5171712 [2]", "Gaofen-2 / Beijing-2 satellite, 0.80 m", "Pixel masks", "CC BY 4.0", "414 / 103 / 246"],
        ["Germany", "Clark and Pacifici, Maxar [3]", "WorldView-3 satellite, 0.31 m", "Bounding boxes", "Labels CC BY 4.0, imagery CC BY-NC 4.0", "176 / 44 / 156"],
        ["Bengaluru (case study)", "Esri World Imagery, zoom 19", "Satellite basemap, about 0.29 m", "AI-drafted panel outlines, to be checked by the authors", "Esri terms (non-commercial, attribution)",
         f"{RV['n_train_chips']} / {RV['n_val_chips']} / 1 (RVCE campus)"],
    ], widths=[1.05, 1.35, 1.15, 0.95, 1.05, 0.95], size_half_pts=18)
    b.bullets(["**Connecticut:** 87 tiles of aerial orthoimagery; the official tile assignment decides the test tiles.",
               "**Modesto:** 5000 × 5000-pixel tiles are split into quarters (80 scenes) so that each fits in memory.",
               "**China (PV08):** 763 image patches with masks; 30% are held out for testing (fixed random seed).",
               "**Germany:** 416-pixel chips; chips centred on the same panels overlap, so only non-overlapping chips are "
               "kept and a whole satellite tile is reserved for testing to avoid leakage.",
               f"**Bengaluru:** Peenya Industrial Area, Electronic City Phase 1 and Whitefield (EPIP) are cut into 400-pixel "
               f"training chips; the RVCE campus ({RV['n_true']} labelled installations) is used only for testing."])
    # ---------------- 3.2
    b.h2("3.2 Preprocessing Steps")
    b.numbered(["**Loading and label rasterisation:** each image is read as RGB; polygon, box or mask labels are converted "
                "into a binary panel mask of the same size.",
                "**Tiling:** large tiles are split (Modesto into quarters, Germany into 416-pixel chips, Bengaluru into "
                "400-pixel chips) so that feature maps fit in memory.",
                "**Train / validation / test split:** test tiles are fixed per dataset; 20% of the remaining training "
                "tiles (fixed seed) are held out as validation tiles.",
                "**Sensor simulation:** to study coarser satellites, each image is resampled by area averaging (box "
                "filter) to 0.40, 0.50, 0.65, 0.80, 1.00 and 1.20 m per pixel. The panel labels are kept at the native "
                "resolution for scoring.",
                "**Feature extraction:** the twenty features are computed with SciPy filters over windows of 1.2 m, "
                "4.8 m and 12 m, converted to pixels for each GSD.",
                "**Training sample:** from each training tile up to 2,500 panel pixels and eight times as many background "
                "pixels are sampled. 60% of the background pixels are hard negatives: the darkest 15% and the bluest 15% "
                "(roads, shadows, dark roofs, water). Hard negatives are not used for Bengaluru, whose AI-drafted labels "
                "may miss some panels.",
                f"**Size cap:** the Connecticut training set has {E1['n_train_pixels']:,} pixels; a random sample of "
                "200,000 is used for training (class ratio preserved), and k-nearest neighbours stores 8,000 examples.",
                "**Prediction grid:** for validation and testing, features are evaluated on a regular grid of at most "
                "80,000 (validation) or 150,000 (test) points per tile and interpolated back to full size."])
    # ---------------- 3.3
    b.h2("3.3 Model Training Details")
    b.para("All models are trained on the sampled feature vectors (20 features per pixel) with class labels panel / "
           "not panel. The hyperparameters below were chosen once on validation tiles and then kept fixed for every "
           "dataset and resolution.")
    rows = [["Decision tree (CART)", "Gini impurity, max depth 12, min samples per leaf 10", "Not applicable: built in one greedy pass", f"{E1['models']['Decision Tree']['fit_seconds']:.0f} s"],
            ["Random forest", "30 trees, max depth 14, min leaf 3, √20 features per split, bootstrap samples", "Not applicable (30 trees)", f"{E1['models']['Random Forest']['fit_seconds']:.0f} s"],
            ["Bagging", "20 trees, max depth 14, min leaf 3, all features, bootstrap samples", "Not applicable (20 trees)", f"{E1['models']['Bagging']['fit_seconds']:.0f} s"],
            ["AdaBoost (SAMME)", "40 trees of depth 3, learning rate 0.8", "40 boosting rounds", f"{E1['models']['AdaBoost']['fit_seconds']:.0f} s"],
            ["k-nearest neighbours", "k = 15, distance-weighted vote, 8,000 stored examples", "Not applicable (no training)", "< 1 s"],
            ["Gaussian naive Bayes", "variance smoothing 0.01", "Not applicable (closed form)", "< 1 s"],
            ["Logistic regression", "softmax, learning rate 0.3, L2 penalty 0.001, class-balanced weights, full-batch gradient descent", "300 epochs", f"{E1['models']['Logistic Regression']['fit_seconds']:.0f} s"],
            ["K-means (unsupervised)", "k chosen by elbow and silhouette (2 to 10), 15,000 sampled pixels", "At most 50 iterations", "< 5 s"]]
    b.table("Hyperparameters, epochs and training time (Connecticut, 0.30 m)", ["Model", "Hyperparameters", "Epochs / iterations", "Training time"],
            rows, widths=[1.15, 2.4, 1.15, 0.75], size_half_pts=19)
    b.para("**Epochs.** Only logistic regression is trained iteratively: 300 full passes (epochs) of gradient descent "
           "over the whole training sample, with the loss decreasing monotonically. Trees are grown in a single greedy "
           "pass that chooses the best split at each node, so the notion of an epoch does not apply; the ensembles are "
           "controlled by the number of trees instead. AdaBoost runs 40 boosting rounds, and K-means stops when the "
           "cluster assignment no longer changes or after 50 iterations.")
    b.para("**Per-resolution training.** For the resolution study a separate detector is trained at each of the seven "
           "GSDs on imagery resampled to that GSD. The application trains a detector once per dataset, classifier and "
           "GSD and caches it on disk, so later use is immediate.")
    b.para("**Training hardware.** All training runs on a laptop CPU (16 GB RAM) with up to five worker processes for "
           "feature extraction; no GPU is required.")
    # ---------------- 3.4
    b.h2("3.4 Validation Process")
    b.bullets(["**Held-out validation tiles:** 20% of the training tiles are never used for fitting; they are used only "
               "to choose settings.",
               "**Decision threshold:** each trained model outputs a probability. Ten thresholds (0.30 to 0.97) are tried "
               "on the validation tiles and the one with the best balanced score is kept.",
               "**Balanced score:** the mean of pixel F1 and installation F1, pooled over the validation tiles. Pixel F1 "
               "alone is dominated by a few very large solar farms; installation F1 alone ignores how well outlines are traced.",
               f"**Object-fill threshold (Bengaluru):** chosen on the Bengaluru validation chips only; it raised validation "
               f"pixel F1 from {RV['object_fill']['val_pixel_f1']['pixel only']:.2f} to "
               f"{RV['object_fill']['val_pixel_f1']['object fill']:.2f}.",
               "**No test leakage:** test tiles are never used to choose a model, a threshold or a feature."])
    # ---------------- 3.5
    b.h2("3.5 Testing")
    b.bullets(["**Unseen test tiles:** every score in Chapter 4 is computed on test tiles that were used neither for "
               "training nor for validation.",
               "**Pixel-level metrics:** precision, recall, F1 score and intersection over union (IoU) between the "
               "predicted panel mask and the labelled mask, pooled over all test tiles.",
               "**Installation-level metrics:** a labelled installation counts as found if at least 10% of it is covered "
               "by detections; a detected installation counts as correct if at least 10% of it overlaps a labelled one. "
               "Recall and precision are computed from these counts.",
               "**By installation size:** recall is also reported for small (< 15 m²), medium (15 to 60 m²) and large "
               "(> 60 m²) installations.",
               "**Confidence intervals:** the mean F1 per test tile is reported with a 95% bootstrap confidence interval.",
               "**Fair scoring across resolutions:** predictions at coarse GSDs are mapped back to the original grid and "
               "scored against the original labels, so every resolution is judged on the same installations.",
               "**Transfer tests:** a detector trained on one dataset is tested on the others, and on the RVCE campus."])
    # ---------------- 3.6
    b.h2("3.6 Post-processing Steps")
    b.numbered(["**Thresholding:** pixels with panel probability above the validated threshold are marked as panel.",
                "**Morphological clean-up:** an opening with a 0.6 m radius removes isolated pixels, and a closing fills "
                "small gaps between panel rows.",
                "**Minimum area:** connected regions smaller than 2 m² (about one panel module) are removed as noise.",
                "**Object-based fill (Bengaluru detector):** the image is segmented into uniform colour regions "
                "(K-means on smoothed colour, then connected regions); a region whose mean panel probability reaches "
                "0.25 is marked panel in full, as long as it is between 2 m² and 4,000 m².",
                "**Shape check:** a second random forest (80 trees) judges each region by 20 measurements of its size, outline, "
                "contrast, rows and neighbours. It is trained on regions proposed by forests that had not seen the image.",
                "**Array completion:** a weaker region within 6 m of an accepted one is kept if colour and direction agree; "
                "each array then grows to matching pixels inside its smallest enclosing rectangle.",
                "**Grouping into installations:** panel regions closer than 3 m are merged into one installation, so "
                "the rows of a solar farm count as one installation.",
                "**Area and capacity:** area is the panel pixel count times the pixel area; capacity is estimated at "
                "0.2 kW per m² of panel (about 200 W per m² for crystalline modules); confidence is the mean probability."])
    # ---------------- 3.7
    b.h2("3.7 Project File Layout and Build Instructions")
    b.bullets(["**solarscope/data.py:** dataset loaders and sensor simulation (resampling).",
               "**solarscope/features.py:** the twenty ground-scale features and training-sample selection.",
               "**solarscope/ml/:** decision tree, ensembles, k-nearest neighbours, naive Bayes, logistic regression, "
               "K-means and evaluation metrics, all in NumPy.",
               "**solarscope/experiments.py:** training, validation and testing for experiments E1 to E6.",
               "**solarscope/detect.py:** probability maps, post-processing, installation grouping and installation-level metrics.",
               "**solarscope/shape.py and scan.py:** shape check, array completion and one full scan.",
               "**solarscope/engine.py, server.py and web/:** detector cache, local server and the interface.",
               "**Build:** run.bat starts the application; build_exe.bat packages it as a Windows executable with PyInstaller."])
    b.h2("3.8 Coding Best Practices")
    b.bullets(["**Modularity:** every classifier implements the same fit / predict_proba interface, so experiments and "
               "the application can swap models freely.",
               "**Reproducibility:** fixed random seeds for splits and sampling; every number in this report is read "
               "from saved result files, not typed by hand.",
               "**Caching:** feature maps and trained detectors are cached on disk to avoid repeated computation.",
               "**Memory safety:** the number of worker processes is capped and large tiles are split, so training fits in 16 GB of RAM.",
               "**Readability:** descriptive names, docstrings on every module and function, and constants with units "
               "(for example MIN_AREA_M2 = 2.0, GROUP_GAP_M = 3.0)."])


def chapter4(b):
    b.chapter_h("Results and Discussion")
    b.h2("4.1 Comparison of Classifiers")
    rows = []
    for m in ["Bagging", "Random Forest", "Decision Tree", "KNN", "AdaBoost", "Logistic Regression", "Naive Bayes"]:
        r = E1["models"][m]
        p = r["pooled"]
        rows.append([m, f"{p['precision']:.2f}", f"{p['recall']:.2f}", f"{p['f1']:.2f}", f"{p['iou']:.2f}", pc(r["obj_recall"]), f"{r['threshold']:.2f}"])
    b.table("Detection quality on unseen Connecticut test tiles at 0.30 m", ["Classifier", "Precision", "Recall", "Pixel F1", "IoU", "Installations found", "Threshold"],
            rows, widths=[1.5, 0.8, 0.8, 0.8, 0.7, 1.1, 0.8], size_half_pts=20)
    b.para(f"Tree ensembles perform best: bagging reaches pixel F1 {F['best_f1']:.2f} and finds {pc(F['best_obj_recall'])} of "
           "installations, and the random forest finds "
           f"{pc(F['rf_obj_recall'])} with higher precision. Naive Bayes performs worst because its assumption of "
           "independent features is badly violated: many colour features are strongly correlated.")
    b.figure(FIG / "fig_models.png", "Classifier comparison", "Detection quality and precision-recall curves of the seven classifiers.", 6.3)
    b.h2("4.2 How Sharp Must the Imagery Be?")
    lo, hi = F["objrec_range"]
    b.para(f"When a detector is retrained for each sensor, between {pc(lo)} and {pc(hi)} of the test installations are found "
           "at every GSD from 0.30 m to 1.20 m: installation-level detection degrades much less than expected. Reusing "
           f"the 0.30 m detector on coarser imagery is a different story: at 0.80 m its pixel F1 falls to "
           f"{F['f1_80_fine']:.2f}, against {F['f1_80_retrained']:.2f} for a retrained detector. Small installations are the "
           f"hardest at every resolution: on average {pc(F['small_mean'])} of small and {pc(F['large_mean'])} of large "
           "installations are found.")
    b.figure(FIG / "fig_resolution.png", "Resolution study on the Connecticut test tiles",
             "Left: retrained (solid) against reused 0.30 m detector (dashed). Middle: by installation size. Right: installation level.", 6.4)
    b.para(f"Real WorldView-3 satellite data from Germany confirms the pattern: at 0.80 m, a retrained detector finds "
           f"{pc(F['wv3_objrec_80_retrained'])} of installations and a reused 0.31 m detector {pc(F['wv3_objrec_80_fine'])}.")
    b.figure(FIG / "fig_resolution_clark.png", "Resolution study on real WorldView-3 imagery", "The same experiment on satellite imagery from Germany.", 6.0)
    b.h2("4.3 Which Features Matter?")
    t = F["texture_drop"]
    b.para(f"The ablation study removes one group of features at a time. Texture is the most important group at both "
           f"resolutions: removing it costs {t['0.3']:.2f} F1 at 0.30 m and {t['0.8']:.2f} at 0.80 m. Colour alone is "
           "not enough, because many dark surfaces have a panel-like colour.")
    b.figure(FIG / "fig_features.png", "Feature importance and ablation", "Random-forest importance and the F1 lost when a feature group is removed.", 6.2)
    b.h2("4.4 Transfer Across Regions and the RVCE Case Study")
    best_pair, best_v = F["transfer_best"]
    b.para(f"Within one dataset, pixel F1 reaches up to {max(F['within_f1'].values()):.2f} (China, Gaofen-2). Across "
           f"datasets the median is only {F['transfer_median']:.2f}; the best transfer ({best_pair}) reaches {best_v:.2f}. "
           "Detectors therefore have to be trained for the region where they are used.")
    b.figure(FIG / "fig_transfer.png", "Cross-region transfer", "Pixel F1 when training on one dataset and testing on another.", 5.8)
    d = RV["detectors"]
    rows = [[n, pc(v["obj_recall"]), pc(v["obj_precision"]), f"{v['f1']:.2f}"] for n, v in d.items()]
    b.table(f"Detectors on the RVCE campus ({RV['n_true']} labelled installations)", ["Detector", "Installations found", "Detections correct", "Pixel F1"],
            rows, widths=[2.4, 1.1, 1.1, 0.8])
    blr = d["Trained in Bengaluru + object fill"]
    b.para(f"On the RVCE campus, detectors trained in the USA and in Germany find none of the {RV['n_true']} installations. "
           f"A detector trained on three nearby Bengaluru areas, with object-based fill, finds "
           f"{round(blr['obj_recall'] * RV['n_true'])} of them. It still produces many false alarms (only "
           f"{pc(blr['obj_precision'])} of its detections are real panels), mostly on vehicles in a bus depot and car "
           "parks. This is a small test, so the result shows a clear trend rather than a precise accuracy.")
    rows = [[n, pc(v["found"]), pc(v["correct"]), f"{v['installation_f1']:.2f}", f"{v['pixel_f1']:.2f}"]
            for place, s in (("RVCE", SR), ("Connecticut", SC))
            for n, v in ((f"{place}: pixel forest", s["test_one_stage"]), (f"{place}: with shape check", s["test_two_stage"]),
                         (f"{place}: with completion", s["test_whole"]))]
    b.table("Effect of the shape check and array completion", ["Detector", "Installations found", "Detections correct", "Installation F1", "Pixel F1"],
            rows, widths=[2.0, 1.0, 1.0, 1.0, 0.8])
    b.para("The shape check makes detections far more often correct on the campus, at the cost of missing more installations. "
           "In Connecticut, where false alarms were fewer, it slightly lowers installation F1. Completion improves the outlines "
           "in both places. The campus is a single image that was also inspected during development.")
    rimg = FIG / "rvce_overlay.jpg" if (FIG / "rvce_overlay.jpg").exists() else FIG / "fig_rvce.png"
    b.figure(rimg, "Detections on the RVCE campus", "Pixel forest with object fill, before the shape check. Amber: detected panels. Green: AI-drafted panel outlines. Imagery: Esri, Maxar, Earthstar Geographics.", 6.0)
    b.h2("4.5 Unsupervised Segmentation and User Corrections")
    c, v = F["clicks"], F["clicks_f1"]
    b.para(f"K-means without labels does not isolate panels: the best single cluster reaches only F1 "
           f"{F['kmeans_best_f1']:.2f}. Correction clicks on a foreign region also do not repair a detector trained elsewhere: "
           f"F1 stays near {v[0]:.2f} from {c[0]} to {c[-1]} clicks, while a model trained only on local data reaches "
           f"{E6['target_only_f1']:.2f}. Corrections are useful for fixing individual mistakes, but a new region needs local training data.")
    b.figure(FIG / "fig_kmeans.png", "K-means segmentation", "Elbow and silhouette analysis, and the best cluster against the panel labels.", 6.0)
    b.h2("4.6 Handling of Special and Edge Cases")
    b.bullets(["**Images without panels:** any detection on a tile with no labelled panels is counted as a false alarm, "
               "so false alarms are measured, not hidden.",
               "**Very large solar farms:** panel rows closer than 3 m are grouped into a single installation, so one "
               "farm is not counted as hundreds of installations.",
               "**Coarse images:** predictions are always scored against the original labels, so small installations "
               "that disappear at coarse resolution are counted as missed.",
               "**Overlapping image chips:** overlapping chips in the German dataset are removed and a whole satellite "
               "tile is kept for testing, which prevents leakage between training and testing.",
               "**User images:** any image can be opened in the application with its GSD; the detector then runs without labels."])
    b.h2("4.7 Discussion of Improvements")
    b.bullets(["A convolutional network (for example U-Net [15]) trained on the same benchmark could learn texture "
               "directly and would be a natural comparison.",
               "More labelled Indian areas would reduce false alarms on vehicles and dark roofs.",
               "Imagery of the same place from several real satellites would test the resolution findings without simulation."])
    b.h2("4.8 GUI Images")
    for f_, t_, c_ in (("map.png", "Map screen", "RVCE campus after a scan. Imagery: Esri, Maxar, Earthstar Geographics."),
                       ("lab_tree.png", "Lab screen", "A model trained live on real pixels."),
                       ("search.png", "Local search in the Lab", "Search for the vote threshold that gives the best F1."),
                       ("results.png", "Results screen", "One forest compared with the full detector.")):
        if (SHOT / f_).exists():
            b.figure(SHOT / f_, t_, c_, 6.2)


def chapter5(b):
    b.chapter_h("Conclusion and Future Scope")
    b.para("This chapter summarises the contributions of the project and proposes concrete extensions.")
    b.h2("5.1 Summary of Contributions")
    lo, hi = F["objrec_range"]
    b.bullets(["Built an interpretable detector of solar panel installations from twenty ground-scale features and seven "
               "classifiers implemented from scratch.",
               f"Measured detection from 0.30 m to 1.20 m per pixel: retrained for the sensor, {pc(lo)} to {pc(hi)} of "
               "installations are found at every resolution, while reusing a sharp-image detector on a coarser sensor fails.",
               "Showed that small rooftop installations are the hardest at every resolution and that texture is the most "
               "important evidence.",
               "Showed that detectors do not transfer between countries, and that a detector trained on Bengaluru imagery "
               "works on the RVCE campus where foreign detectors fail.",
               "Added a second random forest that judges shapes, and a step that completes partly detected arrays.",
               "Delivered SolarScope, a desktop application that detects and measures arrays, estimates capacity and explains "
               "each decision."])
    b.h2("5.2 Real-World Applicability")
    b.para("Distribution companies and city planners can use this approach to estimate rooftop solar capacity from "
           "satellite imagery, choosing the cheapest resolution that still meets their needs. The resolution study "
           "gives a practical rule: buy imagery at the sharpness you can afford, but train the detector on imagery from "
           "the same sensor and region.")
    b.h2("5.3 Novelty and Future Roadmap")
    b.para("The novelty of the work lies in measuring installation-level detection across satellite resolutions with "
           "interpretable, ground-scale features, and in testing transfer to Indian rooftops on the authors' own campus. "
           "Future work:")
    b.numbered(["**Deep learning comparison:** train a convolutional network on the same benchmark and compare it with the classical models.",
                "**More Indian data:** label more areas of Bengaluru and other Indian cities to reduce false alarms.",
                "**Real multi-sensor imagery:** compare imagery of the same places from several satellites instead of simulated resampling.",
                "**Capacity validation:** compare estimated capacity with utility records where available."])


def appendix(b):
    b.appendix("APPENDIX A: DRAFT PAPER")
    b.para(f"**Title:** {TITLE}: How Sharp Must the Imagery Be?")
    b.para("**Authors:** " + ", ".join(n for n, _ in STUDENTS) + f"; {GUIDE}, {DESIG}, Department of Computer Science and "
           "Engineering (Cyber Security), RV College of Engineering, Bengaluru.")
    b.para("**Format:** IEEE conference paper (two columns), submitted with this report as SolarScope_Paper.pdf; LaTeX "
           "source in docs/latex/SolarScope_IEEE.tex.")
    b.para("**Outline:** I. Introduction; II. Related Work; III. Data; IV. Method; V. Results; VI. Discussion and "
           "Limitations; VII. Conclusion; References.")
    b.para("**Plagiarism report:** to be generated with the plagiarism-checking tool prescribed by the department and attached here.")


def build(template=DEFAULT_TEMPLATE, out=OUT):
    b = Builder(template)
    b.front_matter()
    b.reset_body()
    chapter1(b)
    chapter2(b)
    chapter3(b)
    chapter4(b)
    chapter5(b)
    b.references()
    appendix(b)
    b.save(out)
    return out


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TEMPLATE))

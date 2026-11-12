"""Dataset loaders. Every dataset becomes a list of Scene objects:
RGB image + panel mask + ground sampling distance (metres per pixel).

  connecticut  30 cm  (SolarMapper / CT ECO, CC BY 4.0)      aerial resampled to satellite resolution
  bradbury     30 cm  (Duke, Modesto CA, CC0)                 aerial orthoimagery
  jiang_pv08   80 cm  (Gaofen-2 / Beijing-2 satellite, CC BY) real satellite imagery
  clark        31 cm  (Maxar WorldView-3, Germany, CC BY labels) real satellite imagery, boxes
"""
import csv
import glob
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
from .paths import BASE
ROOT = BASE / "data" / "raw"


@dataclass
class Scene:
    name: str
    source: str
    split: str                     # train / test
    gsd: float                     # metres per pixel
    path: str = ""
    _image: np.ndarray = None
    _mask: np.ndarray = None
    loader: object = None          # callable returning (image, mask)
    meta: dict = field(default_factory=dict)

    def load(self):
        if self._image is None:
            self._image, self._mask = self.loader(self)
        return self._image, self._mask

    @property
    def image(self):
        return self.load()[0]

    @property
    def mask(self):
        return self.load()[1]

    def unload(self):
        self._image = self._mask = None

    def resampled(self, gsd):
        """Simulate a coarser sensor: area-average the image (anti-aliased) and the mask."""
        img, msk = self.load()
        if gsd <= self.gsd * 1.01:
            return img, msk
        s = self.gsd / gsd
        h, w = img.shape[:2]
        size = (max(8, int(round(w * s))), max(8, int(round(h * s))))
        im2 = np.array(Image.fromarray(img).resize(size, Image.BOX))
        m2 = np.array(Image.fromarray((msk * 255).astype(np.uint8)).resize(size, Image.BOX)) >= 128
        return im2, m2


# ---------------------------------------------------------------- Connecticut (SolarMapper)
def _load_ct(sc):
    img = np.array(Image.open(sc.path).convert("RGB"))
    m = np.array(Image.open(sc.path[:-4] + ".png"))
    if m.ndim == 3:
        m = m[..., 0]
    return img, m > 0


def connecticut():
    d = ROOT / "connecticut"
    split = {r["tile_name"]: r["training_split"] for r in csv.DictReader(open(d / "tile_assignments.csv"))}
    out = []
    for f in sorted(glob.glob(str(d / "tiles" / "*.jpg"))):
        name = os.path.basename(f)[:-4]
        sp = "test" if split.get(name, "train") in ("val", "valid", "validation", "test") else "train"
        out.append(Scene(name, "Connecticut", sp, 0.30, f, loader=_load_ct))
    return out


# ---------------------------------------------------------------- Bradbury (Modesto)
def _bradbury_polys():
    d = ROOT / "bradbury"
    info = {}
    for r in csv.DictReader(open(d / "polygonDataExceptVertices.csv")):
        info[r["polygon_id"]] = r["image_name"]
    polys = {}
    with open(d / "polygonVertices_PixelCoordinates.csv") as fh:
        rd = csv.reader(fh)
        next(rd)
        for row in rd:
            pid, n = row[0], int(float(row[1]))
            vals = [float(v) for v in row[2:2 + 2 * n] if v != ""]
            pts = list(zip(vals[0::2], vals[1::2]))
            if len(pts) >= 3 and pid in info:
                polys.setdefault(info[pid], []).append(pts)
    return polys


_POLYS = None


def _load_bradbury(sc):
    global _POLYS
    if _POLYS is None:
        _POLYS = _bradbury_polys()
    tile = sc.meta.get("tile", sc.name)
    img = np.array(Image.open(sc.path).convert("RGB"))
    m = Image.new("L", (img.shape[1], img.shape[0]), 0)
    dr = ImageDraw.Draw(m)
    for pts in _POLYS.get(tile, []):
        dr.polygon(pts, fill=1)
    m = np.array(m) > 0
    if "crop" in sc.meta:                    # 5000 x 5000 tiles are used as four 2500 x 2500 quarters
        y0, y1, x0, x1 = sc.meta["crop"]
        return img[y0:y1, x0:x1].copy(), m[y0:y1, x0:x1].copy()
    return img, m


def bradbury(city="modesto", test_frac=0.3):
    files = sorted(glob.glob(str(ROOT / "bradbury" / city / "*.tif")))
    out = []
    rng = np.random.default_rng(7)
    order = rng.permutation(len(files))
    n_test = int(round(len(files) * test_frac))
    test = set(order[:n_test].tolist())
    for i, f in enumerate(files):
        name = os.path.basename(f)[:-4]
        for qy in range(2):
            for qx in range(2):
                crop = (qy * 2500, (qy + 1) * 2500, qx * 2500, (qx + 1) * 2500)
                out.append(Scene(f"{name}_q{qy}{qx}", "Bradbury (Modesto)", "test" if i in test else "train", 0.30, f,
                                 loader=_load_bradbury, meta={"tile": name, "crop": crop}))
    return out


# ---------------------------------------------------------------- Jiang PV08 (Gaofen-2 / Beijing-2 satellite)
def _load_img_mask(sc):
    img = np.array(Image.open(sc.path).convert("RGB"))
    m = np.array(Image.open(sc.meta["mask"]))
    if m.ndim == 3:
        m = m[..., 0]
    return img, m > 0


def jiang_pv08(test_frac=0.3):
    base = ROOT / "jiang" / "extracted"
    imgs = [f for f in glob.glob(str(base / "**" / "*.*"), recursive=True)
            if f.lower().endswith((".bmp", ".png", ".jpg", ".tif")) and "label" not in f.lower()]
    out = []
    rng = np.random.default_rng(11)
    for f in sorted(imgs):
        stem = os.path.splitext(os.path.basename(f))[0]
        cands = [g for g in glob.glob(str(Path(f).parent / (stem + "_label.*")))]
        if not cands:
            continue
        sp = "test" if rng.random() < test_frac else "train"
        out.append(Scene(stem, "Jiang PV08 (Gaofen-2)", sp, 0.80, f, loader=_load_img_mask, meta={"mask": cands[0]}))
    return out


# ---------------------------------------------------------------- Clark (Maxar WorldView-3, 31 cm), box labels
def _load_clark(sc):
    img = np.array(Image.open(sc.path).convert("RGB"))
    h, w = img.shape[:2]
    m = np.zeros((h, w), bool)
    lab = sc.meta.get("label")
    if lab and os.path.exists(lab):
        for line in open(lab):
            p = line.split()
            if len(p) >= 5:
                cx, cy, bw, bh = (float(v) for v in p[1:5])
                x0, x1 = int((cx - bw / 2) * w), int((cx + bw / 2) * w)
                y0, y1 = int((cy - bh / 2) * h), int((cy + bh / 2) * h)
                m[max(0, y0):y1, max(0, x0):x1] = True
    return img, m


def clark(test_tile=3, chip=416):
    """Clark & Pacifici chips are centred on panels, so neighbouring chips overlap and repeat the same panels.
    To avoid leakage: split by satellite TILE (test_tile is never trained on) and keep only chips that do not
    overlap one another within a tile."""
    import re
    base = ROOT / "clark"
    imgs = [f for f in glob.glob(str(base / "**" / "*native*.tif"), recursive=True)]
    labs = {os.path.splitext(os.path.basename(f))[0]: f
            for f in glob.glob(str(base / "**" / "*native*.txt"), recursive=True)}
    pat = re.compile(r"native_(\d+)__x0_(\d+)_y0_(\d+)_dxdy_(\d+)")
    chosen = {}
    out = []
    for f in sorted(imgs):
        stem = os.path.splitext(os.path.basename(f))[0]
        m = pat.search(stem)
        if not m or stem not in labs:
            continue
        tile, x0, y0, size = (int(v) for v in m.groups())
        boxes = chosen.setdefault(tile, [])
        if any(abs(x0 - bx) < size and abs(y0 - by) < size for bx, by in boxes):
            continue                                       # overlaps a chip we already kept
        boxes.append((x0, y0))
        out.append(Scene(stem, "Clark (WorldView-3)", "test" if tile == test_tile else "train", 0.31, f,
                         loader=_load_clark, meta={"label": labs[stem], "tile": tile}))
    return out


DATASETS = {"connecticut": connecticut, "bradbury": bradbury, "jiang_pv08": jiang_pv08, "clark": clark}


def available():
    out = {}
    for k, fn in DATASETS.items():
        try:
            s = fn()
        except Exception:
            s = []
        if s:
            out[k] = s
    return out

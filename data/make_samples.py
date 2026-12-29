"""Picks the small dataset samples in data/samples/ from the full downloads:  python data/make_samples.py"""
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from solarscope import data as D

OUT = HERE / "samples"
rng = np.random.default_rng(1)


def pick(scenes, n):
    return [scenes[i] for i in sorted(rng.choice(len(scenes), n, replace=False))]


def save(folder, name, img, mask):
    d = OUT / folder
    d.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(d / f"{name}.jpg", quality=92)
    Image.fromarray(mask.astype(np.uint8) * 255).save(d / f"{name}_mask.png", optimize=True)
    return img, mask


def modesto(n=12, size=800):
    out = []
    for s in pick(D.bradbury(), 40):
        img, m = s.load()
        ys, xs = np.nonzero(m)
        if not len(ys):
            continue
        k = rng.integers(len(ys))
        y, x = (int(np.clip(v - size // 2, 0, img.shape[0] - size)) for v in (ys[k], xs[k]))
        out.append(save("modesto", f"{s.name}_x{x}_y{y}", img[y:y + size, x:x + size], m[y:y + size, x:x + size]))
        if len(out) == n:
            return out


def jiang(n=20):
    all_ = D.jiang_pv08()
    out = []
    for kind in ("PV08_Ground", "PV08_Rooftop"):
        out += [save("jiang_pv08", s.name + "_" + kind[5:].lower(), *s.load()) for s in pick([s for s in all_ if kind in s.path], n)]
    return out


def worldview(n=24):
    d = OUT / "worldview3"
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for s in pick(D.clark(), n):
        img, m = s.load()
        Image.fromarray(img).save(d / f"{s.name}.jpg", quality=92)
        shutil.copy(s.meta["label"], d / f"{s.name}.txt")
        out.append((img, m))
    return out


def sheet(rows, path, w=300, n=6):
    """One row per dataset: photos with the labelled panels tinted amber."""
    im = Image.new("RGB", (n * (w + 8) - 8, len(rows) * (w + 8) - 8), "white")
    for r, row in enumerate(rows):
        row = sorted(row, key=lambda p: -p[1].mean())[1:1 + n]
        for c, (a, m) in enumerate(row):
            o = a.astype(np.float32)
            o[m] = .6 * o[m] + .4 * np.array([255, 178, 26])
            im.paste(Image.fromarray(o.astype(np.uint8)).resize((w, w), Image.LANCZOS), (c * (w + 8), r * (w + 8)))
    im.save(path, quality=88)


if __name__ == "__main__":
    ct = [s.load() for s in D.connecticut()]
    sheet([ct, modesto(), jiang(), worldview()], HERE / "samples.jpg")

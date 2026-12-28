"""Bengaluru panel outlines and who checked them.

The first outlines were AI-drafted. A person opens each photo in the Labels screen, accepts, redraws, deletes or adds
outlines, and marks the photo as checked. Drafts are never overwritten: checked outlines go to <photo>.reviewed.json,
and training uses that file as soon as the photo is marked as checked.
"""
import io
import json
import os
import subprocess
import sys
import time

from PIL import Image

from .paths import BASE

DIR = BASE / "data" / "raw" / "rvce"
AREAS = {"rvce": ("RVCE campus", "rvce_campus.png", "labels.json", "test"),
         "ecity": ("Electronic City", "train/ecity.png", "train/ecity.json", "train"),
         "peenya": ("Peenya", "train/peenya.png", "train/peenya.json", "train"),
         "whitefield": ("Whitefield", "train/whitefield.png", "train/whitefield.json", "train")}
STATES = ("draft", "accepted", "drawn")


def _paths(area):
    if area not in AREAS:
        raise ValueError(f"Unknown photo: {area}")
    _, im, lb, _ = AREAS[area]
    return DIR / im, DIR / lb, (DIR / lb).with_suffix(".reviewed.json")


def load(area):
    im, draft, done = _paths(area)
    with Image.open(im) as p:
        w, h = p.size
    if done.exists():
        d = json.loads(done.read_text(encoding="utf-8"))
    else:
        r = json.loads(draft.read_text(encoding="utf-8"))
        boxes = [[[a, b], [c, b], [c, e], [a, e]] for a, b, c, e in r.get("boxes", [])]
        d = {"checked": False, "by": "", "shapes": [{"points": p, "state": "draft"} for p in r.get("polygons", []) + boxes]}
    return {"area": area, "name": AREAS[area][0], "split": AREAS[area][3], "width": w, "height": h, **d}


def save(area, body):
    _, _, done = _paths(area)
    im = load(area)
    shapes = []
    for s in body["shapes"]:
        pts = [[round(min(max(float(x), 0), im["width"]), 1), round(min(max(float(y), 0), im["height"]), 1)]
               for x, y in s["points"]]
        if len(pts) >= 3 and s["state"] in STATES:
            shapes.append({"points": pts, "state": s["state"]})
    by = str(body.get("by", "")).strip()[:80]
    left = sum(s["state"] == "draft" for s in shapes)
    if body.get("checked"):
        if not by:
            raise ValueError("Type the name of the person who checked this photo.")
        if left:
            raise ValueError(f"{left} drafted outlines still need a decision: accept, redraw or delete them.")
    d = {"checked": bool(body.get("checked")), "by": by, "saved": time.strftime("%Y-%m-%d %H:%M"), "shapes": shapes}
    tmp = done.with_suffix(".tmp")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    os.replace(tmp, done)
    return load(area)


def status():
    out = []
    for a in AREAS:
        if not _paths(a)[0].exists():
            continue
        d = load(a)
        n = len(d["shapes"])
        out.append({"area": a, "name": d["name"], "split": d["split"], "checked": d["checked"], "by": d["by"], "shapes": n,
                    "left": sum(s["state"] == "draft" for s in d["shapes"])})
    return out


def credit():
    """How to describe these labels truthfully, wherever they are quoted."""
    s = status()
    if not s:
        return "Bengaluru outlines are not on this computer."
    done = [a for a in s if a["checked"]]
    if len(done) == len(s):
        return "Outlines AI-drafted, then checked and corrected by the project team."
    return f"Outlines AI-drafted; {len(done)} of {len(s)} photos checked by the project team so far."


_photos = {}


def photo(area):
    if area not in _photos:
        b = io.BytesIO()
        Image.open(_paths(area)[0]).convert("RGB").save(b, "JPEG", quality=90)
        _photos[area] = b.getvalue()
    return _photos[area]


def training_file(path):
    """The label file training should use: the checked one if a person finished it, else the draft."""
    from pathlib import Path
    r = Path(path).with_suffix(".reviewed.json")
    if r.exists() and json.loads(r.read_text(encoding="utf-8")).get("checked"):
        return str(r)
    return str(path)


def retrain(say):
    """Trains both stages again on the current labels. The old models are kept as *.before.pkl."""
    left = [a["name"] for a in status() if not a["checked"]]
    if left:
        raise ValueError("Check every photo first. Still to do: " + ", ".join(left) + ".")
    say("Training both forests on the checked labels (about 4 minutes)")
    if getattr(sys, "frozen", False):
        raise ValueError("Retraining needs the Python version: start SolarScope with run.bat, then press Retrain.")
    r = subprocess.run([sys.executable.replace("pythonw", "python"), "-m", "solarscope.retrain"], cwd=str(BASE),
                       capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise ValueError("Training stopped: " + (r.stderr.strip().splitlines() or ["unknown reason"])[-1])
    from . import scan, server
    scan.shape_stage.cache_clear()
    server.research.cache_clear()
    return json.loads((BASE / "results" / "shape_rvce.json").read_text(encoding="utf-8"))

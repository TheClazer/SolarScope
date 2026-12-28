"""Explore: detect panels anywhere on Earth and look back in time.

Imagery comes from Esri World Imagery Wayback, the archive of every published version of Esri's satellite
basemap (2014 onwards). Tiles are cached on disk under cache/ (kept out of git), so a place that was opened once
works offline. The Bengaluru detector (Random Forest, 0.30 m) is used everywhere.
"""
import io
import json
import math
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .paths import BASE

CACHE = BASE / "cache" / "wayback"
CONFIG_URL = "https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json"
TILE_URL = ("https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/"
            "MapServer/tile/{r}/{z}/{y}/{x}")
TILEMAP_URL = "https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tilemap/{r}/{z}/{y}/{x}"
UA = {"User-Agent": "SolarScope/1.0 (student project)"}
ATTRIBUTION = "Imagery: Esri World Imagery Wayback (Esri, Maxar, Earthstar Geographics, and the GIS User Community)"
Z = 19
GSD = 0.30                 # every scan is resampled to the detector's ground size
SIZE_M = 300               # scanned square, metres
SOURCE, MODEL = "rvce", "Random Forest"

PRESETS = [   # (name, lat, lon) — each opened and checked before shipping
    ("RVCE campus", 12.9231, 77.5000),
    ("Peenya", 13.0285, 77.5197),
    ("Electronic City", 12.8452, 77.6602),
]
MIN_AREA_M2 = 40           # smaller blobs are mostly false alarms (on labelled RVCE: object F1 0.17 -> 0.43)
MARGIN_M = 18              # extra border fetched around old photos so they can be shifted into alignment


# ------------------------------------------------------------------ http + cache
def _get(url, timeout=20, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError:
            raise
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(1.0 * (k + 1))


def _cached_json(path, url, max_age_days=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and (max_age_days is None or time.time() - path.stat().st_mtime < max_age_days * 86400):
        return json.loads(path.read_text())
    try:
        d = json.loads(_get(url))
    except Exception:
        if path.exists():                      # offline: use what we have
            return json.loads(path.read_text())
        raise
    path.write_text(json.dumps(d))
    return d


def releases():
    """All Wayback releases as a list of (release_date 'YYYY-MM-DD', release_id, metadata_url), oldest first."""
    cfg = _cached_json(CACHE / "config.json", CONFIG_URL, max_age_days=30)
    out = []
    for k, v in cfg.items():
        m = re.search(r"(\d{4}-\d{2}-\d{2})", v["itemTitle"])
        if m:
            out.append((m.group(1), int(k), v.get("metadataLayerUrl")))
    return sorted(out)


def tile_bytes(release, x, y, z=Z, tries=1):
    """One map tile as JPEG bytes from the disk cache or Esri, or None if this release has no tile there."""
    p = CACHE / "tiles" / str(release) / str(z) / str(y) / f"{x}.jpg"
    if p.exists():
        return p.read_bytes() or None
    try:
        b = _get(TILE_URL.format(r=release, z=z, y=y, x=x), tries=tries)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        b = b""
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_suffix(f".{threading.get_ident()}.tmp")       # map and scans may fetch the same tile at once
    t.write_bytes(b)
    try:
        t.replace(p)
    except PermissionError:                                  # someone is reading the finished copy
        t.unlink(missing_ok=True)
    return b or None


def tile(release, x, y, z=Z):
    """One 256x256 tile as an RGB array, or None if this release has no tile there."""
    b = tile_bytes(release, x, y, z, tries=6)
    return None if b is None else np.array(Image.open(io.BytesIO(b)).convert("RGB"))


def source_release(release, x, y, z=Z):
    """The release whose imagery `release` actually serves at this tile (Wayback re-serves older captures)."""
    d = _cached_json(CACHE / "tilemap" / str(release) / str(z) / str(y) / f"{x}.json",
                     TILEMAP_URL.format(r=release, z=z, y=y, x=x))
    if not d.get("data") or not d["data"][0]:
        return None
    return int(d.get("select", [release])[0])


def capture_date(metadata_url, lat, lon):
    """Acquisition date of the photo at this point, from the release's metadata layer ('YYYY-MM-DD' or None)."""
    if not metadata_url:
        return None
    for layer in (4, 5, 3):                    # 30 cm, 60 cm, 15 cm metadata
        q = urllib.parse.urlencode({"geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "inSR": 4326,
                                    "spatialRel": "esriSpatialRelIntersects", "outFields": "SRC_DATE,SRC_RES",
                                    "returnGeometry": "false", "f": "json"})
        key = re.sub(r"\W", "_", metadata_url.split("/services/")[-1])
        try:
            d = _cached_json(CACHE / "meta" / f"{key}_{layer}_{lat:.5f}_{lon:.5f}.json", f"{metadata_url}/{layer}/query?{q}")
        except Exception:
            return None
        f = d.get("features") or []
        if f:
            s = str(f[0]["attributes"].get("SRC_DATE") or "")
            if len(s) == 8:
                return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return None


# ------------------------------------------------------------------ geography
def lonlat_to_xy(lat, lon, z=Z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def tile_gsd(lat, z=Z):
    return 156543.03392 * math.cos(math.radians(lat)) / 2 ** z


def parse_place(text):
    """'12.92, 77.50' -> (lat, lon); otherwise look the name up (OpenStreetMap Nominatim)."""
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*$", text)
    if m:
        lat, lon = float(m.group(1)), float(m.group(2))
        if abs(lat) <= 85 and abs(lon) <= 180:
            return lat, lon, f"{lat:.5f}, {lon:.5f}"
        raise ValueError("Latitude must be within ±85 and longitude within ±180.")
    low = re.sub(r"[^a-z ]", "", text.lower())
    for name, lat, lon in PRESETS:
        if low.strip() == name.lower() or (name == "RVCE campus" and ("rvce" in low or "rv college" in low
                                                                       or "r v college" in low)):
            return lat, lon, name
    tries = [text]
    spaced = re.sub(r"([A-Za-z])([A-Za-z])", r" ", text)       # "RV College" -> "R V College"
    first = text.split(",")[0]
    for t in (re.sub(r"([A-Za-z])([A-Za-z])", r" ", first), spaced, first):
        if t not in tries:
            tries.append(t)
    for k, t in enumerate(tries):
        if k:
            time.sleep(1.0)                        # Nominatim usage policy: at most one request per second
        q = urllib.parse.urlencode({"q": t, "format": "json", "limit": 1})
        d = json.loads(_get(f"https://nominatim.openstreetmap.org/search?{q}"))
        if d:
            return float(d[0]["lat"]), float(d[0]["lon"]), d[0]["name"] or d[0]["display_name"].split(",")[0]
    raise ValueError(f"No place called “{text}” was found. Try a nearby landmark or type latitude, longitude.")


def mosaic(lat, lon, release, size_m=SIZE_M, report=None):
    """A size_m x size_m square centred on (lat, lon), resampled to GSD. None if the release has no z19 imagery."""
    g = tile_gsd(lat)
    cx, cy = lonlat_to_xy(lat, lon)
    half = size_m / 2 / g / 256                 # half-width in tiles
    x0, x1 = int(math.floor(cx - half)), int(math.floor(cx + half))
    y0, y1 = int(math.floor(cy - half)), int(math.floor(cy + half))
    n = (x1 - x0 + 1) * (y1 - y0 + 1)
    big = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256, 3), np.uint8)
    from concurrent.futures import ThreadPoolExecutor
    coords = [(tx, ty) for ty in range(y0, y1 + 1) for tx in range(x0, x1 + 1)]
    with ThreadPoolExecutor(6) as pool:
        for k, ((tx, ty), t) in enumerate(zip(coords, pool.map(lambda c: tile(release, *c), coords))):
            if t is None:
                return None
            big[(ty - y0) * 256:(ty - y0 + 1) * 256, (tx - x0) * 256:(tx - x0 + 1) * 256] = t
            if report:
                report(k + 1, n)
    px = size_m / g
    ox, oy = (cx - x0) * 256 - px / 2, (cy - y0) * 256 - px / 2
    crop = big[int(oy):int(oy + px), int(ox):int(ox + px)]
    side = int(round(size_m / GSD))
    return np.array(Image.fromarray(crop).resize((side, side), Image.BOX if g < GSD else Image.BICUBIC))


# ------------------------------------------------------------------ detection
_DET = None


def detector():
    global _DET
    if _DET is None:
        from .engine import train_detector
        _DET = train_detector(SOURCE, MODEL, GSD)
    return _DET


def facing(gray, mask, lat):
    """Which way an array faces. Panel rows give a strong grey-level gradient across the rows; the facing side
    is the equator-pointing end of that axis (overhead photos cannot see tilt, so this is inferred).
    Returns (bearing_deg, compass, coherence) or None."""
    core = ndi.binary_erosion(mask, iterations=2)
    if core.sum() < 30:
        return None
    g = ndi.gaussian_filter(gray, 0.8)
    gy, gx = ndi.sobel(g, 0), ndi.sobel(g, 1)
    jxx, jyy, jxy = (gx * gx)[core].sum(), (gy * gy)[core].sum(), (gx * gy)[core].sum()
    coh = math.hypot(jxx - jyy, 2 * jxy) / (jxx + jyy + 1e-9)
    theta = math.degrees(0.5 * math.atan2(2 * jxy, jxx - jyy))   # image angle: 0 = east, 90 = south (y down)
    target = 180 if lat >= 0 else 0
    bearings = [(90 + theta) % 360, (270 + theta) % 360]
    b = min(bearings, key=lambda a: min(abs(a - target), 360 - abs(a - target)))
    names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return b, names[int((b + 22.5) // 45) % 8], coh


def scan(img, lat):
    """Detect panels in one photo. Returns dict(analysis, mask, installs) with small blobs removed and a
    facing direction on each installation."""
    from .engine import Analysis
    from .detect import group_labels
    a = Analysis(img, None, GSD, detector())
    lab, n = group_labels(a.pred, GSD)
    gray = img.astype(np.float32).mean(2)
    installs, mask = [], np.zeros(a.pred.shape, bool)
    for ins in a.installs:
        if ins["area_m2"] < MIN_AREA_M2:
            continue
        x0, y0, x1, y1 = ins["bbox"]
        m = np.zeros_like(mask)
        m[y0:y1, x0:x1] = lab[y0:y1, x0:x1] == ins["id"]
        f = facing(gray, m, lat)
        ins = dict(ins, mask_bbox=(x0, y0, x1, y1), facing=f if f and f[2] >= 0.3 else None)
        mask |= m
        installs.append(ins)
    return {"analysis": a, "mask": mask, "installs": installs}


# ------------------------------------------------------------------ time machine
def _edges(img):
    g = ndi.gaussian_filter(img.astype(np.float32).mean(2), 1.5)
    return np.hypot(ndi.sobel(g, 0), ndi.sobel(g, 1))


def _norm(e):
    return (e - e.mean()) / (e.std() + 1e-6)


def _shrink(e, k):
    h, w = e.shape[0] // k * k, e.shape[1] // k * k
    return e[:h, :w].reshape(h // k, k, w // k, k).mean((1, 3))


def _align(ref, big, m):
    """(dy, dx) in [-m, m] such that big[m-dy : m-dy+side, m-dx : m-dx+side] best matches ref.
    Exhaustive search of edge-map correlation (coarse at 1/4 size, then refined), which is far more reliable
    than phase correlation when buildings lean differently between satellite passes."""
    side = ref.shape[0]
    er, eb = _edges(ref), _edges(big)
    k = 4
    R, B, mk = _norm(_shrink(er, k)), _shrink(eb, k), m // k
    sk = R.shape[0]
    best = (-9.0, 0, 0)
    for a in range(-mk, mk + 1):
        for b in range(-mk, mk + 1):
            w = B[mk - a:mk - a + sk, mk - b:mk - b + sk]
            best = max(best, (float((R * _norm(w)).mean()), a * k, b * k))
    R = _norm(er)
    _, a0, b0 = best
    best = (-9.0, a0, b0)
    for a in range(max(-m, a0 - k), min(m, a0 + k) + 1):
        for b in range(max(-m, b0 - k), min(m, b0 + k) + 1):
            w = eb[m - a:m - a + side, m - b:m - b + side]
            best = max(best, (float((R * _norm(w)).mean()), a, b))
    return best[1], best[2]


def snapshots(lat, lon):
    """Distinct photos of this spot through time, oldest first: one per capture date.
    Each: {release, release_date, captured}."""
    cx, cy = lonlat_to_xy(lat, lon)
    tx, ty = int(cx), int(cy)
    by_year = {}
    for d, r, meta in releases():                 # newest release of each year
        by_year[d[:4]] = (d, r, meta)
    seen_src, seen_date, out = set(), set(), []
    for yr in sorted(by_year):
        d, r, meta = by_year[yr]
        try:
            src = source_release(r, tx, ty)
        except Exception:
            src = r
        if src is None or src in seen_src or tile(r, tx, ty) is None:   # no sharp (zoom 19) imagery that year
            continue
        seen_src.add(src)
        cap = capture_date(meta, lat, lon)
        if cap and cap in seen_date:
            continue
        seen_date.add(cap)
        out.append({"release": r, "release_date": d, "captured": cap})
    return out


def place_dir(lat, lon):
    return CACHE / "places" / f"{lat:.5f}_{lon:.5f}"


def history(lat, lon, report=None):
    """Every distinct photo of this spot, aligned to the newest. Returns list of dicts with 'image', newest last.
    Cached per place, so a place opened once works offline."""
    d = place_dir(lat, lon)
    f = d / "history.npz"
    if f.exists():
        z = np.load(f, allow_pickle=False)
        meta = json.loads((d / "history.json").read_text())
        return [dict(m, image=z[f"f{i}"]) for i, m in enumerate(meta)]
    snaps = snapshots(lat, lon)
    if not snaps:
        return []
    side = int(round(SIZE_M / GSD))
    M = int(round(MARGIN_M / GSD))
    frames = []
    for i, s in enumerate(reversed(snaps)):       # newest first: it is the reference
        if report:
            report(i, len(snaps), s["captured"] or s["release_date"])
        big = mosaic(lat, lon, s["release"], size_m=SIZE_M + 2 * MARGIN_M)
        if big is None:
            continue
        if not frames:
            img = big[M:M + side, M:M + side]
        else:
            dy, dx = _align(frames[0]["image"], big, M)
            img = big[M - dy:M - dy + side, M - dx:M - dx + side]
        frames.append(dict(s, image=np.ascontiguousarray(img)))
    frames = frames[::-1]
    d.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(f, **{f"f{i}": fr["image"] for i, fr in enumerate(frames)})
    (d / "history.json").write_text(json.dumps([{k: v for k, v in fr.items() if k != "image"} for fr in frames]))
    return frames


def newest(lat, lon):
    """Today's photo of the spot (latest release), not aligned to anything."""
    r = releases()[-1]
    img = mosaic(lat, lon, r[1])
    if img is None:
        raise ValueError("Esri has no sharp (30 cm) satellite photo of this spot. Try a city or town.")
    return img, {"release": r[1], "release_date": r[0], "captured": capture_date(r[2], lat, lon)}

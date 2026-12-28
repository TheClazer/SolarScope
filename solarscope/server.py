"""The app's engine room: a small HTTP server on this computer only. The window (web/) asks, Python answers.

    python -m solarscope.server            prints the address, for working on the interface in a browser
"""
import io
import json
import mimetypes
import secrets
import sys
import threading
import traceback
import urllib.error
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import numpy as np
from PIL import Image

from . import explore as X
from . import clusterlab, labels, landscape, livelab
from .paths import BASE

WEB = BASE / "web" / "dist"
TYPES = {".js": "text/javascript", ".css": "text/css", ".html": "text/html; charset=utf-8", ".woff2": "font/woff2",
         ".svg": "image/svg+xml"}


def picture(a, kind="JPEG"):
    b = io.BytesIO()
    Image.fromarray(a).save(b, kind, **({"quality": 90} if kind == "JPEG" else {"compress_level": 1}))
    return b.getvalue(), "image/jpeg" if kind == "JPEG" else "image/png"


def plain(o):
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


class Engine:
    """State behind the window: the scans opened so far and one heavy job at a time."""

    def __init__(self):
        self.scans, self.jobs, self.frames = {}, {}, {}
        self.heavy = threading.Lock()
        self.n = 0

    def job(self, fn):
        self.n += 1
        j = {"id": str(self.n), "say": "Starting", "done": False, "error": None, "result": None}
        self.jobs[j["id"]] = j
        for old in list(self.jobs)[:-20]:
            del self.jobs[old]

        def run():
            try:
                with self.heavy:
                    j["result"] = fn(lambda t: j.update(say=t))
            except (ValueError, ConnectionError, FileNotFoundError) as e:
                j["error"] = str(e)
            except (urllib.error.URLError, OSError):
                traceback.print_exc()
                j["error"] = "The satellite photo service did not answer. Check the internet connection and try again."
            except Exception as e:
                traceback.print_exc()
                j["error"] = f"Something went wrong while scanning ({type(e).__name__}). Try again."
            j["done"] = True
        threading.Thread(target=run, daemon=True).start()
        return {"job": j["id"]}

    # ---- places and scans
    def scan(self, q):
        def work(say):
            from .scan import open_place
            lat, lon, name = q.get("lat"), q.get("lon"), q.get("name", "")
            if lat is None:
                say("Finding the place")
                lat, lon, name = X.parse_place(q["text"])
            lat, lon = float(lat), float(lon)
            if not (-85 < lat < 85 and -180 <= lon <= 180):
                raise ValueError("That point is not on the map. Latitude runs from -85 to 85, longitude from -180 to 180.")
            key = f"{lat:.5f}_{lon:.5f}"
            if key not in self.scans:
                self.scans[key] = open_place(lat, lon, name, say)
                for old in list(self.scans)[:-4]:            # each open scan holds ~100 MB of clue maps
                    del self.scans[old]
            return {"key": key, **self.scans[key].summary()}
        return self.job(work)

    def history(self, key):
        s = self.scans[key]

        def work(say):
            fr = X.history(s.lat, s.lon, report=lambda i, n, d: say(f"Fetching the {d[:4]} photo ({i + 1} of {n})"))
            self.frames[key] = [f["image"] for f in fr]
            for old in list(self.frames)[:-4]:
                del self.frames[old]
            return [{"i": i, "date": f["captured"] or f["release_date"]} for i, f in enumerate(fr)]
        return self.job(work)

    def fix(self, key, q):
        s = self.scans[key]
        for b in q["blobs"]:
            if q["keep"] is None:
                s.fixed.pop(int(b), None)
            else:
                s.fixed[int(b)] = bool(q["keep"])
        s.build()
        return {"key": key, **s.summary()}

    def cut(self, key, q):
        s = self.scans[key]
        s.cut = float(np.clip(q["cut"], 0.02, 0.98))
        s.build()
        return {"key": key, **s.summary()}


@lru_cache(None)
def research():
    def load(n):
        p = BASE / "results" / f"{n}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    from .facts import facts
    from .features import GROUPS, NAMES
    e1, e2, e4 = load("e1_connecticut"), load("e2_connecticut"), load("e4_connecticut")
    keep = lambda r: {k: r["pooled"].get(k) for k in ("precision", "recall", "f1", "obj_recall", "obj_precision", "obj_f1")}
    f = facts()
    return {
        "models": {k: keep(v) for k, v in e1["models"].items()}, "tiles": e1["n_test_tiles"],
        "resolution": {"gsd": e2["gsds"], "retrained": f["ct_retrained_f1"], "reused": f["ct_fine_f1"],
                       "found": f["ct_retrained_obj_recall"], "small": f["ct_small_recall"], "large": f["ct_large_recall"]},
        "clues": {"names": NAMES, "groups": GROUPS, "importance": e4["by_gsd"]["0.3"]["importance"],
                  "all": e4["by_gsd"]["0.3"]["all_features_f1"], "without": e4["by_gsd"]["0.3"]["drop_group"]},
        "within": f["within_f1"], "transfer": f["transfer_f1"], "kmeans": f["kmeans_best_f1"],
        "shape": {k: load(f"shape_{k}") for k in ("connecticut", "rvce")}, "labels": labels.status(), "live_models": livelab.MODELS}


@lru_cache(None)
def place_picture(i):
    _, lat, lon = X.PRESETS[i]
    if not (X.place_dir(lat, lon) / "history.npz").exists():
        raise ValueError("No saved photo of this place.")
    a = X.history(lat, lon)[-1]["image"]
    return picture(np.array(Image.fromarray(a[200:800, 100:900]).resize((400, 300), Image.LANCZOS)))[0]


class Handler(BaseHTTPRequestHandler):
    engine, token, dev = None, "", False
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, body, kind="application/json", code=200, cache=False, cookie=False):
        if not isinstance(body, bytes):
            body = json.dumps(body, default=plain).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=31536000, immutable" if cache else "no-store")
        if cookie:
            self.send_header("Set-Cookie", f"solar={self.token}; HttpOnly; SameSite=Strict; Path=/")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, query):
        """Only this app's own window may ask: right host name (no DNS rebinding) and the start-up token."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host not in ("127.0.0.1", "localhost"):
            return False
        cookies = [c.strip() for c in (self.headers.get("Cookie") or "").split(";")]
        return self.dev or f"solar={self.token}" in cookies or query.get("k", [""])[0] == self.token

    def handle_any(self, body=None):
        u = urlsplit(self.path)
        q, parts = parse_qs(u.query), [unquote(p) for p in u.path.strip("/").split("/")]
        if not self.allowed(q):
            return self.send({"error": "Open SolarScope from its own window."}, code=403)
        try:
            if parts[0] == "api":
                return self.api(parts[1:], q, body)
            if parts[0] == "tiles":
                return self.tile(*parts[1:])
            p = (WEB / u.path.lstrip("/")).resolve()
            if u.path == "/" or not p.is_file() or WEB.resolve() not in p.parents:
                p = WEB / "index.html"
            return self.send(p.read_bytes(), TYPES.get(p.suffix) or mimetypes.guess_type(p.name)[0] or "application/octet-stream",
                             cache="assets" in p.parts, cookie=p.name == "index.html")
        except KeyError:
            self.send({"error": "That scan is no longer open. Scan the place again."}, code=404)
        except (ValueError, FileNotFoundError) as e:
            self.send({"error": str(e)}, code=400)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass
        except Exception as e:
            traceback.print_exc()
            self.send({"error": f"Something went wrong ({type(e).__name__})."}, code=500)

    def tile(self, z, x, y):
        """Background map, through the same disk cache as the scans, so places seen once also work offline."""
        try:
            t = X.tile_bytes(latest(), int(x), int(y), int(z))
        except Exception:
            t = None
        self.send(t or b"", "image/jpeg", 200 if t else 404, cache=bool(t))

    def api(self, p, q, body):
        E = self.engine
        if p[0] == "start":
            return self.send({"presets": [{"name": n, "lat": a, "lon": o} for n, a, o in X.PRESETS]})
        if p[0] == "place":                                   # small picture of a saved place, for the start screen
            return self.send(place_picture(int(p[1])), "image/jpeg", cache=True)
        if p[0] == "research":
            return self.send(research())
        if p[0] == "job":
            return self.send(E.jobs[p[1]])
        if p[0] == "train" and body is not None:
            return self.send(livelab.train(**{k: body[k] for k in ("model", "depth", "trees", "examples", "clues", "criterion") if k in body}))
        if p[0] == "search" and body is not None:
            return self.send(landscape.run(**{k: body[k] for k in ("method", "start", "step", "seed") if k in body}))
        if p[0] == "cluster" and body is not None:
            return self.send(clusterlab.run(**{k: body[k] for k in ("k", "method", "seed") if k in body}))
        if p[0] == "cluster":
            if p[1] == "photo":
                return self.send(*picture(clusterlab.photo()[0]), cache=True)
            return self.send(*picture(clusterlab.picture(int(p[2]), p[1], int(p[3]), int(p[4]))), cache=True)
        if p[0] == "labels":
            if len(p) == 1:
                return self.send(labels.status())
            if len(p) == 3 and p[2] == "photo":
                return self.send(labels.photo(p[1]), "image/jpeg", cache=True)
            if body is not None:
                research.cache_clear()
                return self.send(labels.save(p[1], body))
            return self.send(labels.load(p[1]))
        if p[0] == "retrain" and body is not None:
            return self.send(E.job(labels.retrain))
        if p[0] == "scan" and len(p) == 1 and body is not None:
            return self.send(E.scan(body))
        if p[0] == "scan":
            s = E.scans[p[1]]
            if p[2] == "photo":
                return self.send(*picture(s.image), cache=True)
            if p[2] == "layer":
                return self.send(*picture(s.layer(p[3])[..., :3]), cache=True)
            if p[2] == "pixel":
                n = s.image.shape[0] - 1
                return self.send(s.pixel(*(int(np.clip(int(q[k][0]), 0, n)) for k in "xy")))
            if p[2] == "history" and len(p) == 3:
                return self.send(E.history(p[1]))
            if p[2] == "history":
                return self.send(*picture(E.frames[p[1]][int(p[3])]), cache=True)
            if p[2] == "thumb":
                a = E.frames[p[1]][int(p[3])]
                x, y, w = (int(float(q[k][0])) for k in "xyw")
                w = int(np.clip(w, 40, a.shape[0]))
                x, y = int(np.clip(x, 0, a.shape[1] - w)), int(np.clip(y, 0, a.shape[0] - w))
                im = Image.fromarray(a[y:y + w, x:x + w]).resize((240, 240), Image.LANCZOS)
                return self.send(*picture(np.array(im)), cache=True)
            if body is not None and p[2] in ("fix", "cut"):
                with E.heavy:
                    return self.send(getattr(E, p[2])(p[1], body))
        self.send({"error": "Not found"}, code=404)

    def do_GET(self):
        self.handle_any()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 5_000_000:
            return self.send({"error": "Too much data."}, code=413)
        raw = self.rfile.read(n)
        if "json" not in (self.headers.get("Content-Type") or ""):    # plain cross-site forms cannot send JSON
            return self.send({"error": "Send JSON."}, code=415)
        try:
            body = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            return self.send({"error": "That was not valid JSON."}, code=400)
        self.handle_any(body)


@lru_cache(None)
def latest():
    return X.releases()[-1][1]


def start(port=0, dev=False):
    """Starts the server on a free port and returns (server, address to open)."""
    h = type("H", (Handler,), {"engine": Engine(), "token": secrets.token_urlsafe(24), "dev": dev})
    srv = ThreadingHTTPServer(("127.0.0.1", port), h)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/?k={h.token}"


if __name__ == "__main__":
    _, url = start(int(sys.argv[1]) if len(sys.argv) > 1 else 8765, dev=True)
    print(url.split("?")[0], flush=True)
    threading.Event().wait()

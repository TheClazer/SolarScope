"""Quick checks (a few seconds):  python -m unittest discover tests"""
import json
import shutil
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from solarscope import labels, livelab, server
from solarscope import shape as S
from solarscope.scan import outline


def inside(ring, h, w):
    from PIL import Image, ImageDraw
    k = 8                                                  # draw large, sample pixel centres
    im = Image.new("1", (w * k, h * k))
    ImageDraw.Draw(im).polygon([(x * k, y * k) for x, y in ring], fill=1)
    return np.array(im)[k // 2::k, k // 2::k]


class Shapes(unittest.TestCase):
    def test_outline_matches_mask(self):
        yy, xx = np.mgrid[:60, :80]
        for m in (((yy > 10) & (yy < 40) & (xx > 5) & (xx < 70)), (np.hypot(yy - 30, xx - 40) < 22), yy + xx < 40):
            r = outline(m, tol=0)
            self.assertEqual(r[0], r[-1])
            self.assertTrue((inside(r, 60, 80) == m).all())
        self.assertLess(len(outline(np.hypot(yy - 30, xx - 40) < 22)), 40)

    def test_outline_single_pixel(self):
        m = np.zeros((3, 3), bool)
        m[1, 1] = True
        self.assertGreaterEqual(len(outline(m)), 4)

    def test_tidy_rows_and_truth(self):
        rng = np.random.default_rng(0)
        img = rng.integers(90, 120, (120, 160, 3)).astype(np.uint8)
        img[20:60, 20:70] = np.where((np.arange(40) % 6 < 3)[:, None, None], 30, 80)        # rows
        img[20:60, 90:140] = rng.integers(10, 100, (40, 50, 3))                             # noise
        m = np.zeros((120, 160), bool)
        m[20:60, 20:70] = m[20:60, 90:140] = True
        lab, F = S.blobs(img, m.astype(np.float32), .3, m)
        self.assertEqual(F.shape, (2, len(S.SHAPE_FEATURES)))
        self.assertTrue(np.isfinite(F).all())
        k = S.SHAPE_FEATURES.index("Tidy rows")
        self.assertGreater(F[lab[40, 40] - 1, k], F[lab[40, 110] - 1, k] + .3)
        t = np.zeros_like(m)
        t[20:60, 20:70] = True
        self.assertEqual(S.truth(lab, 2, t).sum(), 1)
        self.assertEqual(S.keep(lab, np.array([1., 0.]), .5).sum(), (lab == 1).sum())
        self.assertEqual(S.blobs(img, m * 0., .3, m & False)[1].shape[0], 0)


class LiveTraining(unittest.TestCase):
    def test_deep_tree_overfits_and_forest_does_better(self):
        t, f = (livelab.train(m, 20, 30, 400) for m in ("Decision Tree", "Random Forest"))
        self.assertGreater(t["train"]["f1"], .99)
        self.assertLess(t["check"]["f1"], .9)
        self.assertGreater(f["check"]["f1"], t["check"]["f1"] + .04)

    def test_curve_agrees_with_a_tree_trained_at_that_depth(self):
        from solarscope.ml.base import make_model
        (Xf, yf), _, (Xc, yc) = livelab.pixels()
        a = make_model("Decision Tree", {"max_depth": 5, "min_samples_leaf": 1}).fit(Xf[:2000], yf[:2000])
        self.assertAlmostEqual(livelab.scores(a.predict_proba(Xc)[:, 1], yc)["f1"],
                               livelab.train("Decision Tree", 5, 1, 2000)["check"]["f1"], places=2)

    def test_two_clues_give_a_map(self):
        r = livelab.train("KNN", 5, 5, 500, ["Brightness", "Blueness"])
        self.assertEqual(len(r["map"]["p"]), r["map"]["n"] ** 2)


@unittest.skipUnless((labels.DIR / "train" / "whitefield.png").exists(), "Bengaluru photos are not on this computer")
class Labels(unittest.TestCase):
    def setUp(self):
        self.old, self.tmp = labels.DIR, Path(tempfile.mkdtemp())
        (self.tmp / "train").mkdir()
        for f in ("whitefield.png", "whitefield.json"):
            shutil.copy(self.old / "train" / f, self.tmp / "train" / f)
        labels.DIR = self.tmp

    def tearDown(self):
        labels.DIR = self.old
        shutil.rmtree(self.tmp)

    def test_review(self):
        draft = self.tmp / "train" / "whitefield.json"
        before = draft.read_bytes()
        d = labels.load("whitefield")
        with self.assertRaises(ValueError):                 # undecided outlines
            labels.save("whitefield", {"shapes": d["shapes"], "by": "A", "checked": True})
        for s in d["shapes"]:
            s["state"] = "accepted"
        with self.assertRaises(ValueError):                 # nobody's name
            labels.save("whitefield", {"shapes": d["shapes"], "by": " ", "checked": True})
        labels.save("whitefield", {"shapes": d["shapes"], "by": "A", "checked": False})
        self.assertEqual(labels.training_file(draft), str(draft))
        self.assertTrue(labels.save("whitefield", {"shapes": d["shapes"], "by": "A", "checked": True})["checked"])
        self.assertNotEqual(labels.training_file(draft), str(draft))
        self.assertEqual(draft.read_bytes(), before)

        from solarscope.data import _mask_from_labels
        a = _mask_from_labels((d["width"], d["height"]), draft)
        self.assertGreater(a.sum(), 1000)
        with self.assertRaises(ValueError):
            labels.load("../secret")


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv, cls.url = server.start()
        cls.base = cls.url.split("/?")[0]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def get(self, path, code=200, **headers):
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, headers=headers), timeout=10) as r:
                self.assertEqual(r.status, code)
                return r.read()
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, code, e.read())

    def test_only_our_window_gets_in(self):
        k = self.url.split("k=")[1]
        self.get("/api/start", 403)
        self.get(f"/api/start?k={k}x", 403)
        self.get(f"/api/start?k={k}", 403, Host="evil.example")
        self.assertIn("presets", json.loads(self.get(f"/api/start?k={k}")))
        self.assertIn(b"<div id=", self.get("/", Cookie=f"solar={k}"))

    def test_files_outside_the_web_folder_stay_private(self):
        c = {"Cookie": "solar=" + self.url.split("k=")[1]}
        for p in ("/../../run.py", "/..%2f..%2frun.py", "/%2e%2e/%2e%2e/run.py"):
            self.assertNotIn(b"QApplication", self.get(p, 200, **c) or b"")
        self.get("/api/scan/none/photo", 404, **c)

    def test_results_load(self):
        r = json.loads(self.get("/api/research", Cookie="solar=" + self.url.split("k=")[1]))
        self.assertEqual(len(r["clues"]["names"]), 20)


if __name__ == "__main__":
    unittest.main()

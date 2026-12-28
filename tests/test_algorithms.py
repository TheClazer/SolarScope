"""Checks on search, clustering and array completion:  python -m unittest discover tests"""
import unittest

import numpy as np

from solarscope import shape as S
from solarscope.ml.search import hill_climb, random_restart, simulated_annealing
from solarscope.ml.unsupervised import BisectingKMeans, KMeans


class Search(unittest.TestCase):
    hills = np.array([0, 1, 2, 3, 2, 1, 0, 1, 3, 5, 7, 9, 7, 5])          # local top at 3, best at 11

    def test_hill_climbing_stops_at_the_nearest_top(self):
        self.assertEqual(hill_climb(self.hills.__getitem__, 0, 14)[-1], 3)

    def test_restarts_reach_the_best(self):
        ends = [p[-1] for p in random_restart(self.hills.__getitem__, 14, restarts=12)]
        self.assertIn(11, ends)

    def test_annealing_can_leave_a_local_top(self):
        f = (self.hills / 9).__getitem__
        self.assertTrue(any(simulated_annealing(f, 3, 14, t0=.5, seed=s)[-1] == 11 for s in range(10)))


class Clustering(unittest.TestCase):
    def test_both_methods_separate_clear_groups(self):
        r = np.random.default_rng(0)
        X, y = np.vstack([r.normal(c, .1, (40, 2)) for c in ((0, 0), (5, 0), (0, 5))]), np.repeat([0, 1, 2], 40)
        for m in (KMeans(3, seed=0), BisectingKMeans(3, seed=0)):
            lab = m.fit(X).predict(X)
            self.assertEqual(len({(a, b) for a, b in zip(lab, y)}), 3, type(m).__name__)


class WholeArrays(unittest.TestCase):
    """Two dark panels 2 m apart on a pale roof, and a third far away. Only the first is voted a panel."""

    def setUp(self):
        self.img = np.full((160, 200, 3), 200, np.uint8)
        self.mask = np.zeros((160, 200), bool)
        for x in (20, 58, 150):
            self.img[40:60, x:x + 30] = (40, 50, 80)
            self.mask[40:60, x:x + 30] = True
        self.prob = np.where(self.mask, .9, .02).astype(np.float32)
        self.lab, self.F = S.blobs(self.img, self.prob, .3, self.mask)

    def test_only_a_close_look_alike_is_kept(self):
        k, _ = S.finish(self.img, self.prob, self.lab, self.F, np.array([.8, .15, .15]), .3, .3)
        self.assertEqual(k.tolist(), [True, True, False])

    def test_the_persons_no_wins(self):
        k, m = S.finish(self.img, self.prob, self.lab, self.F, np.array([.8, .15, .15]), .3, .3, {1: False})
        self.assertFalse(k[1] or m[self.lab == 2].any())

    def test_a_part_grows_to_the_whole_panel_and_not_the_roof(self):
        part = self.mask & (np.arange(200) < 45)
        whole = S.complete(self.img, self.prob, part, .3)
        self.assertGreater(whole[40:60, 20:48].mean(), .95)
        self.assertFalse(whole[self.img[..., 0] == 200].mean() > .01)


if __name__ == "__main__":
    unittest.main()

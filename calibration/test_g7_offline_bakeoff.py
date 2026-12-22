#!/usr/bin/env python3
"""Tests for the G7 Stage 0 offline bake-off (calibration/g7_offline_bakeoff.py)."""

import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import g7_offline_bakeoff as bakeoff  # noqa: E402

LABELS = ("alpha", "beta", "gamma")


def _row(rid, top, correct, labels=LABELS, gold=None):
    rest = (1.0 - top) / (len(labels) - 1)
    probs = {lab: rest for lab in labels}
    probs[labels[0]] = top
    return {
        "id": rid,
        "gold": gold or labels[0],
        "correct": correct,
        "record": {"probabilities": probs},
    }


class HelperTests(unittest.TestCase):
    def test_logit_sigmoid_roundtrip_and_clipping(self):
        for p in (0.05, 0.5, 0.9, 0.999):
            self.assertAlmostEqual(bakeoff.sigmoid(bakeoff.logit(p)), p, places=12)
        self.assertEqual(bakeoff.sigmoid(0.0), 0.5)
        self.assertAlmostEqual(bakeoff.logit(0.0), bakeoff.logit(1e-12), places=12)
        self.assertAlmostEqual(bakeoff.logit(1.0), bakeoff.logit(1.0 - 1e-12), places=12)

    def test_has_collision(self):
        self.assertFalse(bakeoff.has_collision(["alpha", "beta", "gamma"]))
        self.assertTrue(bakeoff.has_collision(["book", "buy", "cancel"]))

    def test_check_subset_is_deterministic_and_stratified(self):
        rows = []
        for lab in LABELS:
            for i in range(40):
                rows.append(_row(f"{lab}-r{i:02d}", 0.8, True, gold=lab))
        shuffled = list(reversed(rows))
        got = bakeoff.check_subset(shuffled, list(LABELS))
        self.assertEqual(len(got), 36)
        for lab in LABELS:
            picked = [r["id"] for r in got if r["gold"] == lab]
            expected = [f"{lab}-r{idx:02d}"
                        for idx in (0, 3, 6, 10, 13, 16, 20, 23, 26, 30, 33, 36)]
            self.assertEqual(picked, expected)
        self.assertEqual([r["id"] for r in got],
                         [r["id"] for r in bakeoff.check_subset(rows, list(LABELS))])

    def test_check_subset_refuses_short_label(self):
        rows = [_row(f"{lab}-r{i:02d}", 0.8, True, gold=lab)
                for lab in LABELS for i in range(11 if lab == "beta" else 40)]
        with self.assertRaises(SystemExit):
            bakeoff.check_subset(rows, list(LABELS))


class FitTests(unittest.TestCase):
    def test_fit_platt_grid_extremes(self):
        all_correct = [_row(f"r{i}", 0.9, True) for i in range(12)]
        a, b = bakeoff.fit_platt(all_correct)
        self.assertEqual((a, b), (1.2, 2.0))
        all_wrong = [_row(f"r{i}", 0.9, False) for i in range(12)]
        a, b = bakeoff.fit_platt(all_wrong)
        self.assertEqual((a, b), (0.02, -2.0))
        self.assertEqual(bakeoff.fit_platt(all_correct), bakeoff.fit_platt(all_correct))

    def test_fit_temperature_direction(self):
        correct = [_row(f"r{i}", 0.9, True) for i in range(12)]
        wrong = [_row(f"r{i}", 0.9, False) for i in range(12)]
        self.assertEqual(bakeoff.fit_temperature(correct), 0.5)
        self.assertEqual(bakeoff.fit_temperature(wrong), 10.0)

    def test_apply_temperature_matches_formula(self):
        r = _row("r0", 0.9, True)
        self.assertGreater(bakeoff.apply_temperature(r, 0.5), 0.9)
        self.assertLess(bakeoff.apply_temperature(r, 10.0), 0.9)
        self.assertAlmostEqual(bakeoff.apply_temperature(r, 1.0), 0.9, places=12)

    def test_map_adaptation_huge_tau_keeps_prior(self):
        prior = (0.4, 0.0)
        check = [_row(f"r{i}", 0.8, i % 2 == 0) for i in range(36)]
        self.assertEqual(bakeoff.adapt_platt_map(check, prior, (1e9, 1e9)), prior)

    def test_apply_platt_shrink_identities(self):
        rows = [_row("r0", 0.8, True), _row("r1", 0.3, False)]
        raw = [bakeoff.top_probability(r["record"]) for r in rows]
        self.assertEqual(bakeoff.apply_platt(rows, 0.5, 0.2, lam=0.0), raw)
        full = bakeoff.apply_platt(rows, 0.5, 0.2, lam=1.0)
        for r, c in zip(rows, full):
            want = bakeoff.sigmoid(0.5 * bakeoff.logit(bakeoff.top_probability(r["record"])) + 0.2)
            self.assertAlmostEqual(c, want, places=12)

    def test_choose_lambda_regret_minimax_and_tie(self):
        curves = {
            "v1": [1.0 - 0.1 * i for i in range(11)],
            "v2": [0.5 + 0.1 * i for i in range(11)],
        }
        targets = {"v1": (0.7, 0.8), "v2": (0.8, 0.9)}
        lam, regret = bakeoff.choose_lambda_regret(curves, targets)
        self.assertEqual(lam, 0.3)
        self.assertAlmostEqual(regret, 0.0, places=12)
        flat = {k: [0.1] * 11 for k in ("v1", "v2")}
        flat_targets = {k: (0.1, 0.1) for k in ("v1", "v2")}
        self.assertEqual(bakeoff.choose_lambda_regret(flat, flat_targets), (0.0, 0.0))

    def test_choose_lambda_mean_and_tie(self):
        curves = {
            "v1": [1.0, 0.8, 0.6, 0.4, 0.2, 0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
            "v2": [0.0, 0.2, 0.4, 0.6, 0.8, 1.0, 0.8, 0.6, 0.4, 0.2, 0.0],
        }
        # Equal-weight mean is 0.5 at every lambda -> smallest lambda wins.
        self.assertEqual(bakeoff.choose_lambda_mean(curves), (0.0, 0.5))
        curves["v2"] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.4, 0.6, 0.8, 1.0, 1.0]
        lam, mean = bakeoff.choose_lambda_mean(curves)
        self.assertEqual(lam, 0.5)
        self.assertAlmostEqual(mean, 0.0, places=12)


if __name__ == "__main__":
    unittest.main()

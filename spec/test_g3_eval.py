#!/usr/bin/env python3
"""Tests for the G3 evaluator (umpire-side).

Run:
    python3 spec/test_g3_eval.py
    python3 -m unittest discover -s spec -p 'test_g3_eval.py'

What is tested, and why each test exists:
  1. the metric and interval machinery agrees with the SHIPPED implementation
     (`spec/transfer_eval.py`) on the existing W9 arms, and reproduces the published A1 numbers
     (reports/RR-W9TRANSFER-20261101.md) — so the new evaluator's numbers are the same numbers,
     computed through the same code path, with a different DECISION RULE;
  2. the ratified equivalence rule's boundaries (PASS / FAIL / INCONCLUSIVE), including the
     per-set guard and the "all K sets" condition;
  3. the card's log-loss formula, hand-computed;
  4. the cross-fitting construction: no fold model is fitted on its own fold, and the
     cross-fitted prediction is the mean of the leave-one-fold-out maps;
  5. the three modes, byte-stability, and the drift refusal;
  6. that a manifest without the capture stage is refused (the evaluator may not score a corpus
     whose capture is not pinned).
"""

import json
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "spec"))

import g3_eval  # noqa: E402

sys.path.insert(0, str(ROOT / "calibration"))
try:
    import calibration_tools as cal  # noqa: E402
except Exception:  # pragma: no cover
    cal = None


def _synthetic_tree(root: pathlib.Path, sets: int = 5, fit: int = 20, heldout: int = 10) -> pathlib.Path:
    """A minimal umpire-shaped tree: spec/, calibration/, and a synthetic g3 corpus + capture."""
    (root / "spec").mkdir(parents=True, exist_ok=True)
    (root / "calibration" / "g3").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "spec" / "calibration_tools.py", root / "spec" / "calibration_tools.py")
    shutil.copy2(ROOT / "spec" / "ledger_tools.py", root / "spec" / "ledger_tools.py")
    shutil.copy2(ROOT / "spec" / "g3_eval.py", root / "spec" / "g3_eval.py")

    # a synthetic artifact: isotonic points that map every x to 0.5
    artifact = {"method": "isotonic/1", "data_version": "cal-v1:testfixture",
                "isotonic": {"points": [[0.0, 0.5], [1.0, 0.5]]}}
    (root / "calibration" / "umpire-cal-v3.json").write_text(
        json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    rng = random.Random(7)
    manifest_sets = []
    for s in range(sets):
        sid = f"set-{s + 1:02d}"
        d = root / "calibration" / "g3" / sid
        d.mkdir(parents=True, exist_ok=True)
        labels = ["alpha", "beta"]
        corpus_rows, raw_rows = [], []
        idx = 0
        for split, count in (("train", fit), ("test", heldout)):
            for _ in range(count):
                idx += 1
                rid = f"{sid}-r{idx:04d}"
                gold = labels[idx % 2]
                corpus_rows.append({"id": rid, "state": {"text": "Message: hello"},
                                    "message": "hello", "labels": labels, "gold": gold, "split": split})
                probs = {lab: 0.2 for lab in labels}
                probs[gold] = 0.8
                raw_rows.append({"id": rid, "split": split, "gold": gold,
                                 "correct": bool(rng.random() > 0.3),
                                 "record": {"key": gold, "probabilities": probs}})
        (d / "corpus.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in corpus_rows),
                                        encoding="utf-8")
        (d / "raw.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in raw_rows),
                                     encoding="utf-8")
        (d / "capture.meta.json").write_text(json.dumps({"schema": "fixture"}, indent=2) + "\n",
                                             encoding="utf-8")
        (d / "policy.md").write_text(f"# {sid}\n", encoding="utf-8")
        (d / "split.json").write_text(json.dumps({"per_set_seed": 100 + s}, indent=2) + "\n", encoding="utf-8")
        entry = {"id": sid, "labels": labels, "population": "synthetic",
                 "independence": "blind-single-author"}
        for key, name in (("corpus", "corpus.jsonl"), ("split", "split.json"), ("policy", "policy.md"),
                          ("capture", "capture.meta.json"), ("raw", "raw.jsonl")):
            p = d / name
            entry[key] = {"path": str(p.relative_to(root)), "sha256": g3_eval.sha256_file(p)}
        manifest_sets.append(entry)

    manifest = {
        "schema": "umpire-g3-corpus/0.1", "stage": "capture", "k": len(manifest_sets),
        "artifact": {"path": "calibration/umpire-cal-v3.json",
                     "sha256": g3_eval.sha256_file(root / "calibration" / "umpire-cal-v3.json")},
        "apply_path": {"path": "spec/calibration_tools.py",
                       "sha256": g3_eval.sha256_file(root / "spec" / "calibration_tools.py")},
        "apply_path_deps": [{"path": "spec/ledger_tools.py",
                             "sha256": g3_eval.sha256_file(root / "spec" / "ledger_tools.py")}],
        "evaluator": {"path": "spec/g3_eval.py",
                      "sha256": g3_eval.sha256_file(root / "spec" / "g3_eval.py")},
        "sets": manifest_sets,
    }
    (root / "calibration" / "g3" / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return root


class TestAgainstTheShippedImplementation(unittest.TestCase):
    """The new evaluator's numbers must be the shipped implementation's numbers."""

    def test_metrics_and_interval_match_transfer_eval(self):
        transfer_path = ROOT / "spec" / "transfer_eval.py"
        raw_v3 = ROOT / "calibration" / "raw-v3.jsonl"
        arm = ROOT / "calibration" / "transfer" / "a1.raw.jsonl"
        provenance = ROOT / "calibration" / "transfer" / "provenance.json"
        if not (transfer_path.exists() and raw_v3.exists() and arm.exists() and provenance.exists()):
            self.skipTest("W9 transfer capture not present in this checkout")
        sys.path.insert(0, str(ROOT / "spec"))
        import transfer_eval  # noqa: E402

        res = transfer_eval.compute()
        a1 = res["sets"]["test"]["arms"]["a1"]
        published = {"ece": (0.0558, 0.1239, 0.0682, [-0.0190, 0.1230]),
                     "brier": (0.1517, 0.1454, -0.0063, [-0.0362, 0.0224]),
                     "accuracy": (0.7333, 0.8222, 0.0889, [0.0222, 0.1556])}
        for name, (a0, arm_v, delta, ci) in published.items():
            self.assertAlmostEqual(a1["a0"][name], a0, places=4, msg=f"{name} A0")
            self.assertAlmostEqual(a1["arm"][name], arm_v, places=4, msg=f"{name} arm")
            self.assertAlmostEqual(a1["delta"][name]["delta"], delta, places=4, msg=f"{name} delta")
            self.assertEqual([round(x, 4) for x in a1["delta"][name]["ci95"]], ci, msg=f"{name} ci95")

        # same rows, same code path: g3_eval's metrics and bootstrap agree with transfer_eval's
        a0_rows, arm_rows = transfer_eval.load_pairs("a1", ["a1"])
        points = json.loads((ROOT / "calibration" / "umpire-cal-v3.json").read_text(encoding="utf-8")) \
            ["isotonic"]["points"]
        a0_conf = transfer_eval.calibrate(a0_rows, points)
        arm_conf = transfer_eval.calibrate(arm_rows, points)
        a0_y = [bool(r["correct"]) for r in a0_rows]
        arm_y = [bool(r["correct"]) for r in arm_rows]
        mine = g3_eval.metrics(arm_conf, [1.0 if y else 0.0 for y in arm_y])
        theirs = transfer_eval.summarise(arm_rows, arm_conf, arm_y)
        self.assertAlmostEqual(mine["ece"], theirs["ece"], places=12)
        self.assertAlmostEqual(mine["brier"], theirs["brier"], places=12)
        self.assertAlmostEqual(mine["accuracy"], theirs["accuracy"], places=12)
        boots = g3_eval.paired_bootstrap(a0_conf, [1.0 if y else 0.0 for y in a0_y],
                                         arm_conf, [1.0 if y else 0.0 for y in arm_y],
                                         lambda c, y: g3_eval.ece(c, y, bins=g3_eval.ECE_BINS))
        self.assertEqual([round(x, 4) for x in g3_eval.percentile_ci(boots)],
                         [round(x, 4) for x in a1["delta"]["ece"]["ci95"]])


class TestDecisionRule(unittest.TestCase):
    """The ratified equivalence rule (card 6.1)."""

    @staticmethod
    def _set(delta=0.0, raw_delta=0.0, raw_ci=(0.0, 0.0), status="evaluated"):
        return {"id": "s", "status": status,
                "delta_vs_t_i": {"brier": {"delta": delta, "ci95": [delta - 0.01, delta + 0.01]}},
                "delta_vs_raw": {"brier": {"delta": raw_delta, "ci95": list(raw_ci)}}}

    @staticmethod
    def _agg(lo, hi, n=5):
        return {"brier": {"delta": (lo + hi) / 2, "ci95": [lo, hi], "n_sets": n}}

    def test_pass(self):
        sets = [self._set(raw_ci=(-0.01, 0.01)) for _ in range(5)]
        self.assertEqual(g3_eval.verdict_for("brier", self._agg(-0.01, 0.01), sets), "PASS")

    def test_fail_on_aggregate_lower_bound(self):
        sets = [self._set(raw_ci=(-0.01, 0.01)) for _ in range(5)]
        self.assertEqual(g3_eval.verdict_for("brier", self._agg(0.03, 0.05), sets), "FAIL")

    def test_fail_on_worse_than_raw(self):
        sets = [self._set(raw_ci=(0.03, 0.05)) for _ in range(5)]
        self.assertEqual(g3_eval.verdict_for("brier", self._agg(-0.01, 0.01), sets), "FAIL")

    def test_inconclusive_when_the_interval_straddles(self):
        sets = [self._set(raw_ci=(-0.01, 0.01)) for _ in range(5)]
        self.assertEqual(g3_eval.verdict_for("brier", self._agg(-0.01, 0.03), sets), "INCONCLUSIVE")

    def test_inconclusive_on_the_per_set_guard(self):
        sets = [self._set(delta=0.05, raw_ci=(-0.01, 0.01)) for _ in range(5)]
        self.assertEqual(g3_eval.verdict_for("brier", self._agg(-0.01, 0.01), sets), "INCONCLUSIVE")

    def test_inconclusive_below_five_sets(self):
        sets = [self._set(raw_ci=(-0.01, 0.01)) for _ in range(4)]
        self.assertEqual(g3_eval.verdict_for("brier", self._agg(-0.01, 0.01), sets), "INCONCLUSIVE")

    def test_inconclusive_when_a_set_is_not_evaluable(self):
        sets = [self._set(raw_ci=(-0.01, 0.01)) for _ in range(4)]
        sets.append(self._set(status="not evaluable (>2% excluded rows)"))
        self.assertEqual(g3_eval.verdict_for("brier", self._agg(-0.01, 0.01), sets), "INCONCLUSIVE")

    def test_inconclusive_is_not_a_pass(self):
        sets = [self._set(raw_ci=(-0.01, 0.01)) for _ in range(5)]
        self.assertNotEqual(g3_eval.verdict_for("brier", self._agg(-0.01, 0.03), sets), "PASS")


class TestFormulas(unittest.TestCase):

    def test_logloss_matches_the_card_formula(self):
        # card 4.1: -mean[ y ln c + (1-y) ln(1-c) ], c clipped to [1e-6, 1-1e-6]
        import math
        conf, corr = [0.9, 0.2], [1.0, 0.0]
        expected = -(math.log(0.9) + math.log(1 - 0.2)) / 2
        self.assertAlmostEqual(g3_eval.logloss(conf, corr), expected, places=12)

    def test_logloss_clips(self):
        self.assertTrue(g3_eval.logloss([0.0], [0.0]) < 1e6)   # clipped, not an infinity
        # c is clipped to 1-1e-6, so a perfectly correct row still costs -ln(1-1e-6) ~ 1e-6
        self.assertAlmostEqual(g3_eval.logloss([1.0], [1.0]), 1e-6, places=9)

    def test_ece_uses_ten_bins(self):
        self.assertEqual(g3_eval.ECE_BINS, 10)
        # four occupied 10-bins, each with 5 rows: |mean(y) - mean(c)| = 0.05, 0.85, 0.85, 0.05
        # at weight 5/20 each -> ECE = 0.25 * 1.8 = 0.45
        conf = [0.05] * 5 + [0.15] * 5 + [0.85] * 5 + [0.95] * 5
        corr = [0.0] * 5 + [1.0] * 5 + [0.0] * 5 + [1.0] * 5
        self.assertAlmostEqual(g3_eval.metrics(conf, corr)["ece"], 0.45, places=12)
        # the 10-bin definition differs from a 2-bin one on this input (0.40), so the bin count is in force
        two_bin = g3_eval.ece(conf, corr, bins=2)
        self.assertNotAlmostEqual(two_bin, g3_eval.metrics(conf, corr)["ece"], places=6)


class TestCrossFitting(unittest.TestCase):

    def test_no_fold_model_uses_its_own_fold(self):
        rng = random.Random(3)
        fit_rows, held_rows = [], []
        for i in range(20):
            fit_rows.append({"id": f"f{i}", "correct": bool(i % 3),
                              "record": {"probabilities": {"a": 0.1 + i * 0.03, "b": 0.9 - i * 0.03}}})
        for i in range(5):
            held_rows.append({"id": f"h{i}", "correct": True,
                              "record": {"probabilities": {"a": 0.5, "b": 0.5}}})
        preds = g3_eval.cross_fitted_confidences(fit_rows, held_rows, seed=42)
        self.assertEqual(len(preds), 5)
        for p in preds:
            self.assertGreaterEqual(p, 0.0)
            self.assertLessEqual(p, 1.0)
        # recompute independently: the mean of the leave-one-fold-out maps
        order = list(range(len(fit_rows)))
        random.Random("42:folds").shuffle(order)
        folds = {i: pos % g3_eval.CROSS_FIT_FOLDS for pos, i in enumerate(order)}
        per_fold = []
        for f in range(g3_eval.CROSS_FIT_FOLDS):
            pairs = [(g3_eval.top_probability(fit_rows[i]["record"]),
                      1.0 if fit_rows[i]["correct"] else 0.0)
                     for i in order if folds[i] != f]
            points = cal.isotonic_fit(pairs)
            per_fold.append([cal.isotonic_apply(points, g3_eval.top_probability(h["record"]))
                             for h in held_rows])
        expected = [sum(col) / len(col) for col in zip(*per_fold)]
        for got, exp in zip(preds, expected):
            self.assertAlmostEqual(got, exp, places=12)


class TestModesAndDrift(unittest.TestCase):

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="g3-eval-test-"))
        self.tree = _synthetic_tree(self.tmp / "repo")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.tree / "spec" / "g3_eval.py"), *args],
                              capture_output=True, text=True)

    def test_report_is_byte_stable(self):
        a, b = self._run("report"), self._run("report")
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        self.assertIn("VERDICT (primary brier)", a.stdout)

    def test_write_then_check(self):
        verdict = self.tree / "calibration" / "g3" / "verdict.json"
        w = self._run("write", str(verdict))
        self.assertEqual(w.returncode, 0, w.stderr)
        c = self._run("check", str(verdict))
        self.assertEqual(c.returncode, 0, c.stderr)
        self.assertIn("reproduce", c.stdout)

    def test_check_reports_drift(self):
        verdict = self.tree / "calibration" / "g3" / "verdict.json"
        self.assertEqual(self._run("write", str(verdict)).returncode, 0)
        data = json.loads(verdict.read_text(encoding="utf-8"))
        data["verdict"] = "PASS" if data["verdict"] != "PASS" else "FAIL"
        verdict.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        c = self._run("check", str(verdict))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)

    def test_refuses_when_an_input_hash_drifted(self):
        raw = self.tree / "calibration" / "g3" / "set-01" / "raw.jsonl"
        raw.write_text(raw.read_text(encoding="utf-8") + '{"id":"x"}\n', encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DRIFT", r.stderr)

    def test_refuses_a_manifest_without_the_capture_stage(self):
        manifest_path = self.tree / "calibration" / "g3" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for s in manifest["sets"]:
            s.pop("capture", None)
            s.pop("raw", None)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("capture stage", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)

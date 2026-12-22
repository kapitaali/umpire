#!/usr/bin/env python3
"""Tests for the G7 pilot screen (calibration/g7_screen.py)."""

import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "spec"))

import g7_screen  # noqa: E402
import g7_eval  # noqa: E402

PINS = {
    "test-pin": {
        "model": "test-pin",
        "weights_hash": "sha256:weights",
        "prompt_template_sha256": "sha256:template",
        "runner": {"binary_sha256": "sha256:runner"},
        "gguf": {"sha256": "sha256:gguf"},
    }
}


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def _probs(labels, top):
    rest = (1.0 - top) / (len(labels) - 1) if len(labels) > 1 else 0.0
    probs = {lab: rest for lab in labels}
    probs[labels[0]] = top
    return probs


def _make_tree(root: pathlib.Path, *, n: int = 60, acc_rows: int = 48,
               labels=None, top: float = 0.8):
    labels = list(labels or ["alpha", "bravo", "charlie"])
    (root / "calibration").mkdir(parents=True)
    (root / "harness").mkdir(parents=True)
    shutil.copy2(HERE / "g7_screen.py", root / "calibration" / "g7_screen.py")
    (root / "harness" / "pins.json").write_text(json.dumps(PINS, indent=2) + "\n",
                                               encoding="utf-8")
    d = root / "calibration" / "g7" / "pilot" / "test-01"
    d.mkdir(parents=True)
    pilot, raw = [], []
    for i in range(n):
        rid = f"p{i:02d}"
        gold = labels[i % len(labels)]
        pilot.append({"id": rid, "state": {"text": "Message: pilot"},
                      "message": f"pilot message {i}", "labels": labels, "gold": gold,
                      "split": "test", "set_id": "test-01"})
        probs = _probs(labels, top)
        correct = i < acc_rows
        key = gold if correct else labels[(i + 1) % len(labels)]
        raw.append({"id": rid, "split": "test", "gold": gold, "correct": correct,
                    "record": {"key": key, "probabilities": probs}})
    _write_jsonl(d / "pilot.jsonl", pilot)
    _write_jsonl(d / "pilot.raw.jsonl", raw)
    meta = {
        "schema": "umpire-calibration-capture/0.1",
        "corpus": {"path": "calibration/g7/pilot/test-01/pilot.jsonl",
                   "sha256": "sha256:" + _sha(d / "pilot.jsonl"), "examples": n},
        "pin": {"id": "test-pin", "weights_hash": "sha256:weights",
                "prompt_template_sha256": "sha256:template",
                "runner_binary_sha256": "sha256:runner", "gguf_sha256": "sha256:gguf"},
        "seed": 7,
        "capture": {"complete": True, "captured": n,
                    "host_sha256": "sha256:1e769fcd99223f5a"},
        "hashes": {"raw_sha256": "sha256:" + _sha(d / "pilot.raw.jsonl")},
    }
    (d / "pilot.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return d


class BandAndRuleTests(unittest.TestCase):
    def test_test_band_is_inclusive(self):
        self.assertTrue(g7_screen.eligibility("test", 0.65, 0.10, 0)[0])
        self.assertFalse(g7_screen.eligibility("test", 0.649999, 0.10, 0)[0])
        self.assertTrue(g7_screen.eligibility("test", 0.97, 0.10, 0)[0])
        self.assertFalse(g7_screen.eligibility("test", 0.970001, 0.10, 0)[0])
        self.assertTrue(g7_screen.eligibility("test", 0.90, 0.02, 0)[0])
        self.assertFalse(g7_screen.eligibility("test", 0.90, 0.019999, 0)[0])
        self.assertTrue(g7_screen.eligibility("test", 0.90, 0.28, 0)[0])
        self.assertFalse(g7_screen.eligibility("test", 0.90, 0.280001, 0)[0])

    def test_fit_strata_boundaries_and_priority(self):
        # easy: acc in [0.90,0.98), low <= 6; strict upper on low and accuracy
        self.assertEqual(g7_screen.fit_stratum(0.90, 0)["stratum"], "easy")
        self.assertEqual(g7_screen.fit_stratum(0.90, 6)["stratum"], "easy")
        self.assertIsNone(g7_screen.fit_stratum(0.90, 7)["stratum"])
        self.assertEqual(g7_screen.fit_stratum(0.979999, 0)["stratum"], "easy")
        self.assertIsNone(g7_screen.fit_stratum(0.98, 0)["stratum"])
        # mid: acc in [0.80,0.90)
        self.assertEqual(g7_screen.fit_stratum(0.80, 0)["stratum"], "mid")
        self.assertEqual(g7_screen.fit_stratum(0.899999, 0)["stratum"], "mid")
        self.assertIsNone(g7_screen.fit_stratum(0.90, 7)["stratum"])
        # hard/mixed: [0.65,0.80) or [0.72,0.88) & low >= 12
        self.assertEqual(g7_screen.fit_stratum(0.65, 0)["stratum"], "hard_mixed")
        self.assertEqual(g7_screen.fit_stratum(0.799999, 0)["stratum"], "hard_mixed")
        self.assertIsNone(g7_screen.fit_stratum(0.649999, 60)["stratum"])
        self.assertEqual(g7_screen.fit_stratum(0.88, 12)["stratum"], "mid")
        self.assertIsNone(g7_screen.fit_stratum(0.98, 0)["stratum"])
        # overlap mid + hard_mixed -> priority hard_mixed > mid
        overlap = g7_screen.fit_stratum(0.85, 12)
        self.assertEqual(overlap["matched"], ["hard_mixed", "mid"])
        self.assertEqual(overlap["stratum"], "hard_mixed")
        near = g7_screen.fit_stratum(0.85, 11)
        self.assertEqual(near["matched"], ["mid"])
        self.assertEqual(near["stratum"], "mid")

    def test_validation_regimes_boundaries(self):
        self.assertEqual(g7_screen.validation_regime(0.90, 0.02, 0)["regime"], "easy")
        self.assertEqual(g7_screen.validation_regime(0.979999, 0.08, 0)["regime"], "easy")
        self.assertIsNone(g7_screen.validation_regime(0.98, 0.05, 0)["regime"])
        self.assertIsNone(g7_screen.validation_regime(0.90, 0.019999, 0)["regime"])
        self.assertIsNone(g7_screen.validation_regime(0.90, 0.080001, 0)["regime"])
        self.assertEqual(g7_screen.validation_regime(0.750001, 0.5, 6)["regime"],
                         "confident_mid")
        self.assertIsNone(g7_screen.validation_regime(0.75, 0.5, 6)["regime"])
        self.assertIsNone(g7_screen.validation_regime(0.80, 0.5, 7)["regime"])
        self.assertEqual(g7_screen.validation_regime(0.700001, 0.5, 15)["regime"], "mixed")
        self.assertIsNone(g7_screen.validation_regime(0.70, 0.5, 15)["regime"])
        self.assertIsNone(g7_screen.validation_regime(0.80, 0.5, 14)["regime"])
        self.assertEqual(g7_screen.validation_regime(0.899999, 0.5, 60)["regime"], "mixed")

    def test_overconfidence_tag_is_descriptive_only(self):
        rec = g7_screen.overconfidence_tag([0.83] * 60, 0.80)
        self.assertEqual(rec["tag"], "overconfident")
        self.assertFalse(rec["applied_as_floor"])
        self.assertAlmostEqual(rec["mean_top_minus_accuracy"], 0.03, places=6)
        low = g7_screen.overconfidence_tag([0.82] * 60, 0.80)
        self.assertEqual(low["tag"], "not_overconfident")
        # a high-accuracy test candidate with no overconfidence is eligible
        ok, _ = g7_screen.eligibility("test", 0.93, 0.05, 0)
        self.assertTrue(ok)

    def test_screen_rules_and_helpers_agree_with_evaluator(self):
        self.assertEqual(g7_screen.SCREEN_BANDS, g7_eval.SCREEN_BANDS)
        self.assertEqual(g7_screen.Q1_RULE, g7_eval.Q1_RULE)
        self.assertEqual(g7_screen.FIT_STRATA_PRIORITY, g7_eval.FIT_STRATA_PRIORITY)
        labels = ["book", "buy", "cancel"]
        self.assertEqual(g7_screen.initial_check(labels), g7_eval.initial_check(labels))
        for role in ("test", "fit", "validation"):
            for acc in (0.64, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.97, 0.98, 0.99):
                for br in (0.01, 0.02, 0.08, 0.16, 0.28, 0.31):
                    for low in (0, 6, 7, 12, 14, 15, 60):
                        self.assertEqual(
                            g7_screen.eligibility(role, acc, br, low)[0],
                            g7_eval.eligibility(role, acc, br, low)[0],
                            (role, acc, br, low))
                        if role == "fit":
                            self.assertEqual(g7_screen.fit_stratum(acc, low),
                                             g7_eval.fit_stratum(acc, low))
                        if role == "validation":
                            self.assertEqual(g7_screen.validation_regime(acc, br, low),
                                             g7_eval.validation_regime(acc, br, low))
        for tops, acc in (([0.8] * 60, 0.8), ([0.7] * 60, 0.6), ([0.95] * 60, 0.8)):
            self.assertEqual(g7_screen.overconfidence_tag(tops, acc),
                             g7_eval.overconfidence_tag(tops, acc))

    def test_q1_shared_initials_makes_ineligible(self):
        bad = g7_screen.initial_check(["book", "buy", "cancel"])
        self.assertFalse(bad["distinct"])
        self.assertEqual(bad["shared_initials"], {"b": ["book", "buy"]})
        ok, reason = g7_screen.eligibility("test", 0.9, 0.1, 0,
                                           False, bad["shared_initials"])
        self.assertFalse(ok)
        self.assertIn("Q1 shared first-character initials", reason)


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="g7-screen-test-"))
        self.tree = self.tmp / "repo"
        self.d = _make_tree(self.tree)
        self.screen = (self.tree / "calibration" / "g7" / "pilot" / "test-01"
                       / "screen.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run(
            [sys.executable, str(self.tree / "calibration" / "g7_screen.py"), *args],
            capture_output=True, text=True)

    def _write(self, role="test"):
        return self._run("write", str(self.screen), "--role", role,
                         "--pilot", str(self.d / "pilot.jsonl"),
                         "--capture", str(self.d / "pilot.raw.jsonl"),
                         "--meta", str(self.d / "pilot.meta.json"),
                         "--pins", str(self.tree / "harness" / "pins.json"))

    def test_write_stats_and_check_reproduces(self):
        w = self._write()
        self.assertEqual(w.returncode, 0, w.stderr)
        rec = json.loads(self.screen.read_text())
        self.assertEqual(rec["schema"], "umpire-g7-screen/0.1")
        self.assertEqual(rec["stats"]["n"], 60)
        self.assertEqual(rec["stats"]["accuracy"], 0.8)
        self.assertAlmostEqual(rec["stats"]["raw_brier"], 0.16, places=6)
        self.assertTrue(rec["eligible"])
        self.assertTrue(rec["q1"]["distinct"])
        self.assertIsNone(rec["fit_stratum"])
        self.assertIsNone(rec["validation_regime"])
        self.assertEqual(rec["overconfidence"]["tag"], "not_overconfident")
        c = self._run("check", str(self.screen))
        self.assertEqual(c.returncode, 0, c.stderr)
        self.assertIn("OK", c.stdout)

    def test_check_refuses_a_tampered_stat(self):
        self.assertEqual(self._write().returncode, 0)
        rec = json.loads(self.screen.read_text())
        rec["stats"]["accuracy"] = 0.123456
        self.screen.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
        c = self._run("check", str(self.screen))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)

    def test_incomplete_capture_is_ineligible(self):
        raw = [json.loads(line) for line in
               (self.d / "pilot.raw.jsonl").read_text().splitlines()]
        _write_jsonl(self.d / "pilot.raw.jsonl", raw[:-1])
        meta = json.loads((self.d / "pilot.meta.json").read_text())
        meta["hashes"]["raw_sha256"] = "sha256:" + _sha(self.d / "pilot.raw.jsonl")
        (self.d / "pilot.meta.json").write_text(json.dumps(meta, indent=2) + "\n",
                                               encoding="utf-8")
        w = self._write()
        self.assertEqual(w.returncode, 0, w.stderr)
        rec = json.loads(self.screen.read_text())
        self.assertFalse(rec["eligible"])
        self.assertIn("incomplete", rec["reason"])

    def test_pin_drift_is_refused(self):
        meta = json.loads((self.d / "pilot.meta.json").read_text())
        meta["pin"]["gguf_sha256"] = "sha256:not-the-pinned-gguf"
        (self.d / "pilot.meta.json").write_text(json.dumps(meta, indent=2) + "\n",
                                               encoding="utf-8")
        w = self._write()
        self.assertNotEqual(w.returncode, 0)
        self.assertIn("PIN DRIFT", w.stderr)

    def test_meta_hash_drift_is_refused(self):
        (self.d / "pilot.jsonl").write_text(
            (self.d / "pilot.jsonl").read_text() + '{"id":"extra"}\n', encoding="utf-8")
        w = self._write()
        self.assertNotEqual(w.returncode, 0)
        self.assertIn("DRIFT", w.stderr)

    def test_shared_initial_is_ineligible_q1(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = pathlib.Path(tmp) / "repo"
            d = _make_tree(tree, labels=["book", "buy", "cancel"])
            out = (tree / "calibration" / "g7" / "pilot" / "test-01"
                   / "screen.json")
            r = subprocess.run(
                [sys.executable, str(tree / "calibration" / "g7_screen.py"),
                 "write", str(out), "--role", "test",
                 "--pilot", str(d / "pilot.jsonl"),
                 "--capture", str(d / "pilot.raw.jsonl"),
                 "--meta", str(d / "pilot.meta.json"),
                 "--pins", str(tree / "harness" / "pins.json")],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads(out.read_text())
            self.assertFalse(rec["eligible"])
            self.assertFalse(rec["q1"]["distinct"])
            self.assertIn("Q1 shared first-character initials", rec["reason"])

    def test_fit_screen_uses_priority_and_records_stratum(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = pathlib.Path(tmp) / "repo"
            d = _make_tree(tree, acc_rows=51, top=0.9)  # 0.85 acc, overconfident -> hard_mixed
            out = tree / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            r = subprocess.run(
                [sys.executable, str(tree / "calibration" / "g7_screen.py"),
                 "write", str(out), "--role", "fit",
                 "--pilot", str(d / "pilot.jsonl"),
                 "--capture", str(d / "pilot.raw.jsonl"),
                 "--meta", str(d / "pilot.meta.json"),
                 "--pins", str(tree / "harness" / "pins.json")],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads(out.read_text())
            self.assertTrue(rec["eligible"], rec["reason"])
            self.assertEqual(rec["fit_stratum"]["matched"], ["hard_mixed", "mid"])
            self.assertEqual(rec["fit_stratum"]["stratum"], "hard_mixed")
            self.assertIsNone(rec["validation_regime"])
            self.assertEqual(rec["overconfidence"]["tag"], "overconfident")

    def test_validation_regimes_and_fields(self):
        cases = [
            (55, 0.97, "easy"),
            (48, 0.99, "confident_mid"),
            (48, 0.5, "mixed"),
        ]
        for acc_rows, top, expected in cases:
            with tempfile.TemporaryDirectory() as tmp:
                tree = pathlib.Path(tmp) / "repo"
                d = _make_tree(tree, acc_rows=acc_rows, top=top)
                out = (tree / "calibration" / "g7" / "pilot" / "test-01"
                       / "screen.json")
                r = subprocess.run(
                    [sys.executable, str(tree / "calibration" / "g7_screen.py"),
                     "write", str(out), "--role", "validation",
                     "--pilot", str(d / "pilot.jsonl"),
                     "--capture", str(d / "pilot.raw.jsonl"),
                     "--meta", str(d / "pilot.meta.json"),
                     "--pins", str(tree / "harness" / "pins.json")],
                    capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                rec = json.loads(out.read_text())
                self.assertTrue(rec["eligible"], (expected, rec["reason"]))
                self.assertEqual(rec["validation_regime"]["regime"], expected)
                self.assertIsNone(rec["fit_stratum"])

    def test_wrong_pilot_length_is_ineligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = pathlib.Path(tmp) / "repo"
            d = _make_tree(tree, n=59, acc_rows=47)
            out = tree / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            r = subprocess.run(
                [sys.executable, str(tree / "calibration" / "g7_screen.py"),
                 "write", str(out), "--role", "test",
                 "--pilot", str(d / "pilot.jsonl"),
                 "--capture", str(d / "pilot.raw.jsonl"),
                 "--meta", str(d / "pilot.meta.json"),
                 "--pins", str(tree / "harness" / "pins.json")],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads(out.read_text())
            self.assertFalse(rec["eligible"])
            self.assertIn("protocol requires exactly 60", rec["reason"])


if __name__ == "__main__":
    unittest.main()

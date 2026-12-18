#!/usr/bin/env python3
"""Tests for the G6 pilot screen (calibration/g6_screen.py), draft machinery."""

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

import g6_screen  # noqa: E402
import g6_eval  # noqa: E402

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


def _make_tree(root: pathlib.Path, *, n: int = 60, acc_rows: int = 54,
               labels=None, top: float = 0.8):
    labels = list(labels or ["alpha", "beta", "gamma"])
    (root / "calibration").mkdir(parents=True)
    (root / "harness").mkdir(parents=True)
    shutil.copy2(HERE / "g6_screen.py", root / "calibration" / "g6_screen.py")
    (root / "harness" / "pins.json").write_text(json.dumps(PINS, indent=2) + "\n", encoding="utf-8")
    d = root / "calibration" / "g6" / "pilot" / "test-01"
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
        "corpus": {"path": "calibration/g6/pilot/test-01/pilot.jsonl",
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


class BandTests(unittest.TestCase):
    def test_test_band_is_inclusive(self):
        self.assertTrue(g6_screen.eligibility("test", 0.55, 0.10)[0])
        self.assertFalse(g6_screen.eligibility("test", 0.549999, 0.10)[0])
        self.assertTrue(g6_screen.eligibility("test", 0.98, 0.10)[0])
        self.assertFalse(g6_screen.eligibility("test", 0.980001, 0.10)[0])
        self.assertTrue(g6_screen.eligibility("test", 0.90, 0.02)[0])
        self.assertFalse(g6_screen.eligibility("test", 0.90, 0.019999)[0])
        self.assertTrue(g6_screen.eligibility("test", 0.90, 0.30)[0])
        self.assertFalse(g6_screen.eligibility("test", 0.90, 0.300001)[0])

    def test_fit_band_is_strict(self):
        self.assertFalse(g6_screen.eligibility("fit", 0.80, 0.10)[0])
        self.assertTrue(g6_screen.eligibility("fit", 0.800001, 0.10)[0])
        self.assertFalse(g6_screen.eligibility("fit", 0.98, 0.10)[0])
        self.assertTrue(g6_screen.eligibility("fit", 0.979999, 0.10)[0])

    def test_validation_band_is_strict(self):
        self.assertFalse(g6_screen.eligibility("validation", 0.70, 0.10)[0])
        self.assertTrue(g6_screen.eligibility("validation", 0.700001, 0.10)[0])
        self.assertFalse(g6_screen.eligibility("validation", 0.98, 0.10)[0])
        self.assertTrue(g6_screen.eligibility("validation", 0.979999, 0.10)[0])

    def test_bands_agree_with_evaluator(self):
        self.assertEqual(g6_screen.SCREEN_BANDS, g6_eval.SCREEN_BANDS)
        for role in ("test", "fit", "validation"):
            for acc in (0.55, 0.7, 0.8, 0.9, 0.98, 0.5, 0.99):
                for br in (0.02, 0.1, 0.3, 0.01, 0.31):
                    self.assertEqual(g6_screen.eligibility(role, acc, br)[0],
                                     g6_eval.screen_bands_ok(role, acc, br)[0])


class Q1Q2Tests(unittest.TestCase):
    def test_q1_distinct_initials(self):
        ok = g6_screen.initial_check(["alpha", "beta", "gamma"])
        self.assertTrue(ok["distinct"])
        self.assertEqual(ok["initials"], ["a", "b", "g"])
        self.assertEqual(ok["shared_initials"], {})
        bad = g6_screen.initial_check(["book", "buy", "cancel"])
        self.assertFalse(bad["distinct"])
        self.assertEqual(bad["shared_initials"], {"b": ["book", "buy"]})

    def test_q1_shared_initials_makes_ineligible(self):
        ok, reason = g6_screen.eligibility("test", 0.9, 0.1, False,
                                           {"b": ["book", "buy"]})
        self.assertFalse(ok)
        self.assertIn("Q1 shared first-character initials", reason)

    def test_q2_integer_count_boundaries(self):
        def tops(low):
            return [0.5] * low + [0.95] * (60 - low)

        self.assertEqual(g6_screen.q2_regime(tops(0))["tag"], "confident")
        self.assertEqual(g6_screen.q2_regime(tops(6))["tag"], "confident")
        self.assertEqual(g6_screen.q2_regime(tops(7))["tag"], "unclassified")
        self.assertEqual(g6_screen.q2_regime(tops(14))["tag"], "unclassified")
        self.assertEqual(g6_screen.q2_regime(tops(15))["tag"], "mixed")
        self.assertEqual(g6_screen.q2_regime(tops(60))["tag"], "mixed")
        rec = g6_screen.q2_regime(tops(15))
        self.assertEqual(rec["low_confidence_rows"], 15)
        self.assertEqual(rec["confident_max"], 6)
        self.assertEqual(rec["mixed_min"], 15)
        self.assertEqual(rec["threshold"], 0.95)
        # strict < 0.95: 0.95 itself is not counted as low-confidence
        self.assertEqual(g6_screen.q2_regime([0.95] * 60)["low_confidence_rows"], 0)

    def test_q2_rule_and_constants_agree_with_evaluator(self):
        self.assertEqual(g6_screen.Q1_RULE, g6_eval.Q1_RULE)
        self.assertEqual(g6_screen.Q2_RULE, g6_eval.Q2_RULE)
        for low in (0, 6, 7, 14, 15, 60):
            tops = [0.5] * low + [0.95] * (60 - low)
            self.assertEqual(g6_screen.q2_regime(tops), g6_eval.q2_regime(tops))


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="g6-screen-test-"))
        self.tree = self.tmp / "repo"
        self.d = _make_tree(self.tree)
        self.screen = self.tree / "calibration" / "g6" / "pilot" / "test-01" / "screen.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.tree / "calibration" / "g6_screen.py"), *args],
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
        self.assertEqual(rec["schema"], "umpire-g6-screen/0.1")
        self.assertEqual(rec["stats"]["n"], 60)
        self.assertEqual(rec["stats"]["accuracy"], 0.9)
        self.assertAlmostEqual(rec["stats"]["raw_brier"], 0.1, places=6)
        self.assertTrue(rec["q1"]["distinct"])
        self.assertIsNone(rec["q2"])
        self.assertTrue(rec["eligible"])
        c = self._run("check", str(self.screen))
        self.assertEqual(c.returncode, 0, c.stderr)
        self.assertIn("OK", c.stdout)

    def test_check_refuses_a_tampered_stat(self):
        self.assertEqual(self._write().returncode, 0)
        rec = json.loads(self.screen.read_text())
        rec["stats"]["accuracy"] = 0.123456
        self.screen.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        c = self._run("check", str(self.screen))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)

    def test_incomplete_capture_is_ineligible(self):
        raw = [json.loads(l) for l in (self.d / "pilot.raw.jsonl").read_text().splitlines()]
        _write_jsonl(self.d / "pilot.raw.jsonl", raw[:-1])
        meta = json.loads((self.d / "pilot.meta.json").read_text())
        meta["hashes"]["raw_sha256"] = "sha256:" + _sha(self.d / "pilot.raw.jsonl")
        (self.d / "pilot.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        w = self._write()
        self.assertEqual(w.returncode, 0, w.stderr)
        rec = json.loads(self.screen.read_text())
        self.assertFalse(rec["eligible"])
        self.assertIn("incomplete", rec["reason"])

    def test_pin_drift_is_refused(self):
        meta = json.loads((self.d / "pilot.meta.json").read_text())
        meta["pin"]["gguf_sha256"] = "sha256:not-the-pinned-gguf"
        (self.d / "pilot.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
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
            out = tree / "calibration" / "g6" / "pilot" / "test-01" / "screen.json"
            r = subprocess.run([sys.executable, str(tree / "calibration" / "g6_screen.py"),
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
            self.assertEqual(rec["q1"]["shared_initials"], {"b": ["book", "buy"]})
            self.assertIn("Q1 shared first-character initials", rec["reason"])

    def test_validation_q2_tags_and_thresholds(self):
        for top, expected in ((0.99, "confident"), (0.5, "mixed")):
            with tempfile.TemporaryDirectory() as tmp:
                tree = pathlib.Path(tmp) / "repo"
                d = _make_tree(tree, top=top)
                out = tree / "calibration" / "g6" / "pilot" / "test-01" / "screen.json"
                r = subprocess.run([sys.executable, str(tree / "calibration" / "g6_screen.py"),
                                    "write", str(out), "--role", "validation",
                                    "--pilot", str(d / "pilot.jsonl"),
                                    "--capture", str(d / "pilot.raw.jsonl"),
                                    "--meta", str(d / "pilot.meta.json"),
                                    "--pins", str(tree / "harness" / "pins.json")],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                rec = json.loads(out.read_text())
                self.assertTrue(rec["eligible"], rec["reason"])
                self.assertEqual(rec["q2"]["tag"], expected)
                low = 0 if expected == "confident" else 60
                self.assertEqual(rec["q2"]["low_confidence_rows"], low)

    def test_wrong_pilot_length_is_ineligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = pathlib.Path(tmp) / "repo"
            d = _make_tree(tree, n=59, acc_rows=53)
            out = tree / "calibration" / "g6" / "pilot" / "test-01" / "screen.json"
            r = subprocess.run([sys.executable, str(tree / "calibration" / "g6_screen.py"),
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

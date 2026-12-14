#!/usr/bin/env python3
"""Tests for the G5 pilot screen (calibration/g5_screen.py)."""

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

import g5_screen  # noqa: E402
import g5_eval  # noqa: E402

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


def _make_tree(root: pathlib.Path, acc_rows: int = 9):
    (root / "calibration").mkdir(parents=True)
    (root / "harness").mkdir(parents=True)
    shutil.copy2(HERE / "g5_screen.py", root / "calibration" / "g5_screen.py")
    (root / "harness" / "pins.json").write_text(json.dumps(PINS, indent=2) + "\n", encoding="utf-8")
    d = root / "calibration" / "g5" / "pilot" / "test-01"
    d.mkdir(parents=True)
    labels = ["alpha", "beta"]
    pilot, raw = [], []
    for i in range(10):
        rid = f"p{i:02d}"
        gold = labels[i % 2]
        pilot.append({"id": rid, "state": {"text": "Message: pilot"},
                      "message": f"pilot message {i}", "labels": labels, "gold": gold,
                      "split": "test", "set_id": "test-01"})
        probs = {lab: 0.1 for lab in labels}
        probs[gold] = 0.8
        correct = i < acc_rows
        key = gold if correct else labels[(i + 1) % 2]
        raw.append({"id": rid, "split": "test", "gold": gold, "correct": correct,
                    "record": {"key": key, "probabilities": probs}})
    _write_jsonl(d / "pilot.jsonl", pilot)
    _write_jsonl(d / "pilot.raw.jsonl", raw)
    meta = {
        "schema": "umpire-calibration-capture/0.1",
        "corpus": {"path": "calibration/g5/pilot/test-01/pilot.jsonl",
                   "sha256": "sha256:" + _sha(d / "pilot.jsonl"), "examples": 10},
        "pin": {"id": "test-pin", "weights_hash": "sha256:weights",
                "prompt_template_sha256": "sha256:template",
                "runner_binary_sha256": "sha256:runner", "gguf_sha256": "sha256:gguf"},
        "seed": 7,
        "capture": {"complete": True, "captured": 10,
                    "host_sha256": "sha256:1e769fcd99223f5a"},
        "hashes": {"raw_sha256": "sha256:" + _sha(d / "pilot.raw.jsonl")},
    }
    (d / "pilot.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return d


class BandTests(unittest.TestCase):
    def test_test_band_is_inclusive(self):
        self.assertTrue(g5_screen.eligibility("test", 0.55, 0.10)[0])
        self.assertFalse(g5_screen.eligibility("test", 0.549999, 0.10)[0])
        self.assertTrue(g5_screen.eligibility("test", 0.98, 0.10)[0])
        self.assertFalse(g5_screen.eligibility("test", 0.980001, 0.10)[0])
        self.assertTrue(g5_screen.eligibility("test", 0.90, 0.02)[0])
        self.assertFalse(g5_screen.eligibility("test", 0.90, 0.019999)[0])
        self.assertTrue(g5_screen.eligibility("test", 0.90, 0.30)[0])
        self.assertFalse(g5_screen.eligibility("test", 0.90, 0.300001)[0])

    def test_fit_band_is_strict(self):
        self.assertFalse(g5_screen.eligibility("fit", 0.80, 0.10)[0])
        self.assertTrue(g5_screen.eligibility("fit", 0.800001, 0.10)[0])
        self.assertFalse(g5_screen.eligibility("fit", 0.98, 0.10)[0])
        self.assertTrue(g5_screen.eligibility("fit", 0.979999, 0.10)[0])

    def test_validation_band_is_strict(self):
        self.assertFalse(g5_screen.eligibility("validation", 0.70, 0.10)[0])
        self.assertTrue(g5_screen.eligibility("validation", 0.700001, 0.10)[0])
        self.assertFalse(g5_screen.eligibility("validation", 0.98, 0.10)[0])
        self.assertTrue(g5_screen.eligibility("validation", 0.979999, 0.10)[0])

    def test_bands_agree_with_evaluator(self):
        self.assertEqual(g5_screen.SCREEN_BANDS, g5_eval.SCREEN_BANDS)
        for role in ("test", "fit", "validation"):
            for acc in (0.55, 0.7, 0.8, 0.9, 0.98, 0.5, 0.99):
                for br in (0.02, 0.1, 0.3, 0.01, 0.31):
                    self.assertEqual(g5_screen.eligibility(role, acc, br)[0],
                                     g5_eval.screen_bands_ok(role, acc, br)[0])


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="g5-screen-test-"))
        self.tree = self.tmp / "repo"
        self.d = _make_tree(self.tree)
        self.screen = self.tree / "calibration" / "g5" / "pilot" / "test-01" / "screen.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.tree / "calibration" / "g5_screen.py"), *args],
                              capture_output=True, text=True)

    def _write(self):
        return self._run("write", str(self.screen), "--role", "test",
                         "--pilot", str(self.d / "pilot.jsonl"),
                         "--capture", str(self.d / "pilot.raw.jsonl"),
                         "--meta", str(self.d / "pilot.meta.json"),
                         "--pins", str(self.tree / "harness" / "pins.json"))

    def test_write_stats_and_check_reproduces(self):
        w = self._write()
        self.assertEqual(w.returncode, 0, w.stderr)
        rec = json.loads(self.screen.read_text())
        self.assertEqual(rec["schema"], "umpire-g5-screen/0.1")
        self.assertEqual(rec["stats"]["n"], 10)
        self.assertEqual(rec["stats"]["accuracy"], 0.9)
        self.assertAlmostEqual(rec["stats"]["raw_brier"], 0.1, places=6)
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


if __name__ == "__main__":
    unittest.main()

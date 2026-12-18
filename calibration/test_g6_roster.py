#!/usr/bin/env python3
"""Tests for the G6 roster selector (calibration/g6_roster.py), draft machinery."""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import g6_roster  # noqa: E402


def _screen(sid, role, eligible=True, accuracy=0.9, raw_brier=0.1,
            q2_tag=None, distinct=True):
    if not distinct:
        eligible = False
        reason = "ineligible: Q1 shared first-character initials ('b': 'book/buy')"
    elif not eligible:
        reason = "ineligible: accuracy 0.4 outside band"
    else:
        reason = "eligible: synthetic"
    q1 = {
        "rule": "Option A: every label has a pairwise-distinct first character",
        "labels": ["aa", "bb", "cc"] if distinct else ["book", "buy", "cancel"],
        "initials": ["a", "b", "c"] if distinct else ["b", "b", "c"],
        "distinct": distinct,
        "shared_initials": {} if distinct else {"b": ["book", "buy"]},
    }
    rec = {
        "schema": "umpire-g6-screen/0.1",
        "role": role,
        "set_id": sid,
        "stats": {"n": 60, "decoded": 60, "accuracy": accuracy, "raw_brier": raw_brier},
        "eligible": eligible,
        "reason": reason,
        "q1": q1,
        "q2": None,
    }
    if role == "validation":
        tag = q2_tag or "confident"
        low = 0 if tag == "confident" else (60 if tag == "mixed" else 25)
        rec["q2"] = {"tag": tag, "low_confidence_rows": low, "pilot_n": 60}
    return rec


def _tree(root, eligible_counts=(12, 6, 3), one_drop=None, shared_initial=None,
          val_tags=None):
    (root / "calibration" / "g6").mkdir(parents=True)
    shutil.copy2(HERE / "g6_roster.py", root / "calibration" / "g6_roster.py")
    val_tags = list(val_tags or ["confident", "mixed", "confident"])
    plan = [("test", "test", eligible_counts[0]),
            ("fit", "fit", eligible_counts[1]),
            ("val", "validation", eligible_counts[2])]
    for prefix, role, count in plan:
        for i in range(1, count + 1):
            sid = f"{prefix}-{i:02d}"
            eligible = one_drop != sid
            distinct = shared_initial != sid
            tag = val_tags[i - 1] if role == "validation" and i - 1 < len(val_tags) else None
            d = root / "calibration" / "g6" / "pilot" / sid
            d.mkdir(parents=True)
            (d / "screen.json").write_text(json.dumps(
                _screen(sid, role, eligible=eligible, distinct=distinct, q2_tag=tag)),
                encoding="utf-8")


class SelectTests(unittest.TestCase):
    def _records(self, root):
        saved = g6_roster.PILOT
        try:
            g6_roster.PILOT = root / "calibration" / "g6" / "pilot"
            return g6_roster.load_screens(g6_roster.PILOT)
        finally:
            g6_roster.PILOT = saved

    def test_selects_ascending_eligible_and_records_drops(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, one_drop="test-03")
            roster = g6_roster.select(self._records(root))
            self.assertEqual(roster["schema"], "umpire-g6-roster/0.1")
            self.assertEqual(len(roster["test"]), 8)
            self.assertEqual(len(roster["fit"]), 4)
            self.assertEqual(len(roster["validation"]), 2)
            self.assertEqual(roster["test"],
                             ["test-01", "test-02", "test-04", "test-05",
                              "test-06", "test-07", "test-08", "test-09"])
            dropped = {(d["role"], d["id"]): d for d in roster["dropped"]}
            self.assertIn(("test", "test-03"), dropped)
            self.assertIn("ineligible", dropped[("test", "test-03")]["reason"])
            self.assertIn(("test", "test-10"), dropped)
            self.assertIn("ascending set_id", dropped[("test", "test-10")]["reason"])
            for d in roster["dropped"]:
                self.assertIn("accuracy", d["stats"])
                self.assertIn("raw_brier", d["stats"])
            self.assertIn("test-03", roster["pilot_stats"])
            self.assertFalse(roster["pilot_stats"]["test-03"]["eligible"])

    def test_validation_covers_confident_and_mixed_regimes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, val_tags=["mixed", "confident", "confident"])
            roster = g6_roster.select(self._records(root))
            self.assertEqual(roster["validation"], ["val-01", "val-02"])
            self.assertEqual(roster["validation_regimes"],
                             {"val-01": "mixed", "val-02": "confident"})
            dropped = {(d["role"], d["id"]): d for d in roster["dropped"]}
            self.assertIn(("validation", "val-03"), dropped)
            self.assertIn("validation coverage rule", dropped[("validation", "val-03")]["reason"])
            self.assertEqual(dropped[("validation", "val-03")]["stats"]["q2_tag"], "confident")

    def test_validation_without_mixed_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, val_tags=["confident", "confident", "confident"])
            with self.assertRaises(SystemExit) as ctx:
                g6_roster.select(self._records(root))
            self.assertIn("confident", str(ctx.exception))
            self.assertIn("mixed", str(ctx.exception))

    def test_validation_without_confident_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, val_tags=["mixed", "mixed", "mixed"])
            with self.assertRaises(SystemExit) as ctx:
                g6_roster.select(self._records(root))
            self.assertIn("confident", str(ctx.exception))

    def test_shared_initial_candidate_is_dropped_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, shared_initial="test-03")
            roster = g6_roster.select(self._records(root))
            self.assertNotIn("test-03", roster["test"])
            dropped = {(d["role"], d["id"]): d for d in roster["dropped"]}
            self.assertIn(("test", "test-03"), dropped)
            self.assertIn("Q1 shared first-character initials", dropped[("test", "test-03")]["reason"])

    def test_insufficient_eligible_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, eligible_counts=(7, 6, 3))
            with self.assertRaises(SystemExit) as ctx:
                g6_roster.select(self._records(root))
            self.assertIn("need 8", str(ctx.exception))
            self.assertIn("fresh replacement", str(ctx.exception))

    def test_missing_screen_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            (root / "calibration" / "g6" / "pilot" / "test-01" / "screen.json").unlink()
            with self.assertRaises(SystemExit) as ctx:
                self._records(root)
            self.assertIn("missing screen record", str(ctx.exception))


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="g6-roster-test-")
        self.root = pathlib.Path(self.tmp)
        _tree(self.root)
        self.script = self.root / "calibration" / "g6_roster.py"
        self.roster = self.root / "calibration" / "g6" / "roster.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.script), *args],
                              capture_output=True, text=True)

    def test_report_write_check(self):
        r = self._run("report")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("test-01", r.stdout)
        self.assertIn("val-01=confident", r.stdout)
        self.assertIn("val-02=mixed", r.stdout)
        self.assertFalse(self.roster.exists())
        w = self._run("write", str(self.roster))
        self.assertEqual(w.returncode, 0, w.stderr)
        data = json.loads(self.roster.read_text(encoding="utf-8"))
        self.assertEqual(data["selection_rule"], g6_roster.SELECTION_RULE)
        self.assertEqual(data["slots"], {"fit": 4, "validation": 2, "test": 8})
        self.assertIn("dropped", data)
        c = self._run("check", str(self.roster))
        self.assertEqual(c.returncode, 0, c.stderr)
        self.assertIn("reproduces", c.stdout)

    def test_check_refuses_drift(self):
        self.assertEqual(self._run("write", str(self.roster)).returncode, 0)
        data = json.loads(self.roster.read_text(encoding="utf-8"))
        data["test"][0] = "test-12"
        self.roster.write_text(json.dumps(data), encoding="utf-8")
        c = self._run("check", str(self.roster))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)


if __name__ == "__main__":
    unittest.main()

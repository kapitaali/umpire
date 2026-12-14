#!/usr/bin/env python3
"""Tests for the G5 roster selector (calibration/g5_roster.py)."""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import g5_roster  # noqa: E402


def _screen(sid, role, eligible=True, accuracy=0.9, raw_brier=0.1):
    reason = "eligible: synthetic" if eligible else "ineligible: accuracy 0.4 outside band"
    return {
        "schema": "umpire-g5-screen/0.1",
        "role": role,
        "set_id": sid,
        "stats": {"n": 60, "decoded": 60, "accuracy": accuracy, "raw_brier": raw_brier},
        "eligible": eligible,
        "reason": reason,
    }


def _tree(root, eligible_counts=(12, 6, 3), one_drop=None):
    (root / "calibration" / "g5").mkdir(parents=True)
    shutil.copy2(HERE / "g5_roster.py", root / "calibration" / "g5_roster.py")
    plan = [("test", "test", eligible_counts[0]),
            ("fit", "fit", eligible_counts[1]),
            ("val", "validation", eligible_counts[2])]
    for prefix, role, count in plan:
        for i in range(1, count + 1):
            sid = f"{prefix}-{i:02d}"
            eligible = one_drop != sid
            d = root / "calibration" / "g5" / "pilot" / sid
            d.mkdir(parents=True)
            (d / "screen.json").write_text(json.dumps(
                _screen(sid, role, eligible=eligible)), encoding="utf-8")


class SelectTests(unittest.TestCase):
    def _records(self, root):
        saved = g5_roster.PILOT
        try:
            g5_roster.PILOT = root / "calibration" / "g5" / "pilot"
            return g5_roster.load_screens(g5_roster.PILOT)
        finally:
            g5_roster.PILOT = saved

    def test_selects_ascending_eligible_and_records_drops(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, one_drop="test-03")
            roster = g5_roster.select(self._records(root))
            self.assertEqual(roster["schema"], "umpire-g5-roster/0.1")
            self.assertEqual(len(roster["test"]), 8)
            self.assertEqual(len(roster["fit"]), 4)
            self.assertEqual(len(roster["validation"]), 1)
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

    def test_insufficient_eligible_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, eligible_counts=(7, 6, 3))
            with self.assertRaises(SystemExit) as ctx:
                g5_roster.select(self._records(root))
            self.assertIn("need 8", str(ctx.exception))
            self.assertIn("fresh replacement", str(ctx.exception))

    def test_missing_screen_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            (root / "calibration" / "g5" / "pilot" / "test-01" / "screen.json").unlink()
            with self.assertRaises(SystemExit) as ctx:
                self._records(root)
            self.assertIn("missing screen record", str(ctx.exception))


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="g5-roster-test-")
        self.root = pathlib.Path(self.tmp)
        _tree(self.root)
        self.script = self.root / "calibration" / "g5_roster.py"
        self.roster = self.root / "calibration" / "g5" / "roster.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.script), *args],
                              capture_output=True, text=True)

    def test_report_write_check(self):
        r = self._run("report")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("test-01", r.stdout)
        self.assertFalse(self.roster.exists())
        w = self._run("write", str(self.roster))
        self.assertEqual(w.returncode, 0, w.stderr)
        data = json.loads(self.roster.read_text(encoding="utf-8"))
        self.assertEqual(data["selection_rule"], g5_roster.SELECTION_RULE)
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

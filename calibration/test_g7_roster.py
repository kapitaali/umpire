#!/usr/bin/env python3
"""Tests for the G7 roster selector (calibration/g7_roster.py)."""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import g7_roster  # noqa: E402


def _screen(sid, role, eligible=True, accuracy=0.9, raw_brier=0.1,
            stratum=None, regime=None, distinct=True,
            over_tag="not_overconfident"):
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
        "schema": "umpire-g7-screen/0.1",
        "role": role,
        "set_id": sid,
        "stats": {"n": 60, "decoded": 60, "accuracy": accuracy, "raw_brier": raw_brier},
        "eligible": eligible,
        "reason": reason,
        "q1": q1,
        "fit_stratum": None,
        "validation_regime": None,
        "overconfidence": {
            "tag": over_tag, "applied_as_floor": False,
            "mean_top": 0.9, "accuracy": accuracy,
            "mean_top_minus_accuracy": round(0.9 - accuracy, 6),
        },
    }
    if role == "fit":
        rec["fit_stratum"] = {
            "rule": "synthetic", "priority": ["easy", "hard_mixed", "mid"],
            "threshold": 0.95, "pilot_n": 60, "low_confidence_rows": 0,
            "matched": [stratum or "mid"], "stratum": stratum or "mid",
        }
    if role == "validation":
        rec["validation_regime"] = {
            "rule": "synthetic", "regimes": ["easy", "confident_mid", "mixed"],
            "threshold": 0.95, "pilot_n": 60, "low_confidence_rows": 0,
            "matched": [regime or "confident_mid"], "regime": regime or "confident_mid",
        }
    return rec


def _write_screen(root, sid, role, **kw):
    d = root / "calibration" / "g7" / "pilot" / sid
    d.mkdir(parents=True, exist_ok=True)
    (d / "screen.json").write_text(json.dumps(_screen(sid, role, **kw), indent=2),
                                   encoding="utf-8")
    return d / "screen.json"


def _tree(root, test_count=12, fit_count=8, val_count=4, mutate=None):
    (root / "calibration" / "g7").mkdir(parents=True)
    shutil.copy2(HERE / "g7_roster.py", root / "calibration" / "g7_roster.py")
    strata = ["easy", "hard_mixed", "mid", "easy", "mid", "hard_mixed", "easy", "hard_mixed"]
    regimes = ["mixed", "easy", "confident_mid", "mixed", "easy", "confident_mid"]
    for i in range(1, fit_count + 1):
        sid = f"fit-{i:02d}"
        _write_screen(root, sid, "fit", stratum=strata[(i - 1) % len(strata)])
    for i in range(1, val_count + 1):
        sid = f"val-{i:02d}"
        _write_screen(root, sid, "validation", regime=regimes[(i - 1) % len(regimes)])
    for i in range(1, test_count + 1):
        _write_screen(root, f"test-{i:02d}", "test")
    if mutate:
        mutate(root)


def _records(root):
    saved = g7_roster.PILOT
    try:
        g7_roster.PILOT = root / "calibration" / "g7" / "pilot"
        return g7_roster.load_screens(g7_roster.PILOT)
    finally:
        g7_roster.PILOT = saved


class SelectTests(unittest.TestCase):
    def test_fit_takes_two_lowest_ids_per_stratum_and_records_drops(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            roster = g7_roster.select(_records(root))
            self.assertEqual(roster["schema"], "umpire-g7-roster/0.1")
            self.assertEqual(len(roster["test"]), 10)
            self.assertEqual(len(roster["fit"]), 6)
            self.assertEqual(len(roster["validation"]), 3)
            self.assertEqual(roster["fit"], ["fit-01", "fit-02", "fit-03",
                                             "fit-04", "fit-05", "fit-06"])
            self.assertEqual(roster["fit_strata"], {
                "fit-01": "easy", "fit-02": "hard_mixed", "fit-03": "mid",
                "fit-04": "easy", "fit-05": "mid", "fit-06": "hard_mixed",
            })
            dropped = {(d["role"], d["id"]): d for d in roster["dropped"]}
            self.assertIn(("fit", "fit-07"), dropped)
            self.assertIn("ascending set_id", dropped[("fit", "fit-07")]["reason"])
            self.assertIn("easy", dropped[("fit", "fit-07")]["reason"])
            self.assertIn(("fit", "fit-08"), dropped)
            for d in roster["dropped"]:
                self.assertIn("accuracy", d["stats"])
                self.assertIn("raw_brier", d["stats"])
            self.assertEqual(dropped[("fit", "fit-07")]["stats"]["fit_stratum"], "easy")

    def test_validation_takes_lowest_id_per_regime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            roster = g7_roster.select(_records(root))
            self.assertEqual(roster["validation"], ["val-01", "val-02", "val-03"])
            self.assertEqual(roster["validation_regimes"],
                             {"val-01": "mixed", "val-02": "easy", "val-03": "confident_mid"})
            dropped = {(d["role"], d["id"]): d for d in roster["dropped"]}
            self.assertIn(("validation", "val-04"), dropped)
            self.assertIn("ascending set_id", dropped[("validation", "val-04")]["reason"])
            self.assertEqual(dropped[("validation", "val-04")]["stats"]["validation_regime"],
                             "mixed")

    def test_test_takes_lowest_ten_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            roster = g7_roster.select(_records(root))
            self.assertEqual(roster["test"], [f"test-{i:02d}" for i in range(1, 11)])
            dropped = {(d["role"], d["id"]): d for d in roster["dropped"]}
            self.assertIn(("test", "test-11"), dropped)
            self.assertIn(("test", "test-12"), dropped)
            self.assertIn("test slots full (10)", dropped[("test", "test-11")]["reason"])

    def test_ineligible_candidates_are_dropped_with_screen_reason(self):
        def mutate(root):
            _write_screen(root, "test-03", "test", eligible=False)
            _write_screen(root, "fit-02", "fit", distinct=False)
            _write_screen(root, "val-04", "validation", eligible=False)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, mutate=mutate)
            roster = g7_roster.select(_records(root))
            self.assertNotIn("test-03", roster["test"])
            self.assertIn("test-11", roster["test"])
            dropped = {(d["role"], d["id"]): d for d in roster["dropped"]}
            self.assertIn("Q1 shared first-character initials",
                          dropped[("fit", "fit-02")]["reason"])
            self.assertIn("ineligible", dropped[("test", "test-03")]["reason"])
            self.assertIn("ineligible", dropped[("validation", "val-04")]["reason"])

    def test_pilot_stats_carry_f_only_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            roster = g7_roster.select(_records(root))
            ps = roster["pilot_stats"]
            self.assertEqual(ps["test-01"]["role"], "test")
            self.assertEqual(ps["test-01"]["overconfidence"], "not_overconfident")
            self.assertEqual(ps["fit-01"]["fit_stratum"], "easy")
            self.assertEqual(ps["val-01"]["validation_regime"], "mixed")

    def test_missing_fit_stratum_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, fit_count=4)
            with self.assertRaises(SystemExit) as ctx:
                g7_roster.select(_records(root))
            self.assertIn("fit stratum", str(ctx.exception))
            self.assertIn("fresh replacement", str(ctx.exception))

    def test_missing_validation_regime_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            for name in ("val-01", "val-02", "val-03", "val-04"):
                _write_screen(root, name, "validation", regime="confident_mid")
            with self.assertRaises(SystemExit) as ctx:
                g7_roster.select(_records(root))
            self.assertIn("validation regime", str(ctx.exception))
            self.assertIn("fresh replacement", str(ctx.exception))

    def test_insufficient_test_candidates_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root, test_count=9)
            with self.assertRaises(SystemExit) as ctx:
                g7_roster.select(_records(root))
            self.assertIn("need 10", str(ctx.exception))

    def test_missing_screen_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            (root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json").unlink()
            with self.assertRaises(SystemExit) as ctx:
                _records(root)
            self.assertIn("missing screen record", str(ctx.exception))

    def test_wrong_schema_or_set_id_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            path = root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            rec = json.loads(path.read_text())
            rec["schema"] = "umpire-g6-screen/0.1"
            path.write_text(json.dumps(rec), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                _records(root)
            self.assertIn("schema", str(ctx.exception))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            path = root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            rec = json.loads(path.read_text())
            rec["set_id"] = "test-99"
            path.write_text(json.dumps(rec), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                _records(root)
            self.assertIn("does not match directory", str(ctx.exception))

    def test_eligible_fit_without_stratum_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            path = root / "calibration" / "g7" / "pilot" / "fit-01" / "screen.json"
            rec = json.loads(path.read_text())
            rec["fit_stratum"] = None
            path.write_text(json.dumps(rec), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                _records(root)
            self.assertIn("missing its fit stratum", str(ctx.exception))

    def test_cross_role_fields_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            path = root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            rec = json.loads(path.read_text())
            rec["validation_regime"] = {"regime": "easy"}
            path.write_text(json.dumps(rec), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                _records(root)
            self.assertIn("carries fit_stratum/validation_regime", str(ctx.exception))

    def test_eligible_without_overconfidence_tag_dies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _tree(root)
            path = root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            rec = json.loads(path.read_text())
            rec["overconfidence"] = None
            path.write_text(json.dumps(rec), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                _records(root)
            self.assertIn("overconfidence", str(ctx.exception))


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="g7-roster-test-"))
        _tree(self.tmp)
        self.script = self.tmp / "calibration" / "g7_roster.py"
        self.roster = self.tmp / "calibration" / "g7" / "roster.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.script), *args],
                              capture_output=True, text=True)

    def test_report_write_check(self):
        r = self._run("report")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("test-01", r.stdout)
        self.assertIn("fit-01=easy", r.stdout)
        self.assertIn("val-01=mixed", r.stdout)
        self.assertFalse(self.roster.exists())
        w = self._run("write", str(self.roster))
        self.assertEqual(w.returncode, 0, w.stderr)
        data = json.loads(self.roster.read_text(encoding="utf-8"))
        self.assertEqual(data["selection_rule"], g7_roster.SELECTION_RULE)
        self.assertEqual(data["slots"], {"fit": 6, "validation": 3, "test": 10})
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

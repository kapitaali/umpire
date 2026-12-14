#!/usr/bin/env python3
"""Tests for the G5 corpus builder (calibration/make_corpus_g5.py)."""

import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import make_corpus_g5 as g5build  # noqa: E402


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_candidate(root, section, sid, labels, row_text=None, pilot_text=None,
                     screen_eligible=True, write_files=True):
    d = root / "calibration" / "g5" / section / sid
    d.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(2):
        for lab in labels:
            rows.append({"id": f"r{i}{lab}", "text": row_text or f"{sid} corpus row {i} {lab}",
                         "gold": lab})
    pilot = []
    for i in range(60):
        lab = labels[i % len(labels)]
        pilot.append({"id": f"p{i:02d}", "text": pilot_text or f"{sid} pilot row {i} {lab}",
                      "gold": lab})
    spec = {
        "set_id": sid,
        "set_index": 0,
        "labels": labels,
        "rows": rows,
        "pilot_rows": pilot,
        "guide_text": "Choose one of: " + ", ".join(labels) + ". Message: ",
        "policy_text": "synthetic",
        "population": "synthetic",
        "population_note": "synthetic",
        "known_limitations": ["synthetic"],
        "independence": "blind-single-author",
        "blind_to_artifact_output": True,
        "authored_by": "author",
        "reviewed_by": "reviewer",
        "attested_on": "2026-12-14",
        "authored_on": "2026-12-14",
    }
    (d / "authoring.json").write_text(json.dumps(spec), encoding="utf-8")
    if not write_files:
        return
    (d / "corpus.jsonl").write_text("{}\n", encoding="utf-8")
    (d / "split.json").write_text("{}\n", encoding="utf-8")
    (d / "policy.md").write_text(f"# {sid}\n", encoding="utf-8")
    pdir = root / "calibration" / "g5" / "pilot" / sid
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / "pilot.jsonl").write_text("{}\n", encoding="utf-8")
    (pdir / "pilot.raw.jsonl").write_text("{}\n", encoding="utf-8")
    (pdir / "pilot.meta.json").write_text("{}\n", encoding="utf-8")
    screen = {
        "schema": "umpire-g5-screen/0.1",
        "role": section,
        "set_id": sid,
        "stats": {"n": 60, "decoded": 60, "accuracy": 0.9, "raw_brier": 0.1},
        "eligible": screen_eligible,
        "reason": "eligible: synthetic" if screen_eligible else "ineligible: synthetic",
        "pilot_corpus": {"path": f"calibration/g5/pilot/{sid}/pilot.jsonl",
                         "sha256": _sha(pdir / "pilot.jsonl")},
        "pilot_capture": {"path": f"calibration/g5/pilot/{sid}/pilot.raw.jsonl",
                          "sha256": _sha(pdir / "pilot.raw.jsonl")},
        "capture_meta": {"path": f"calibration/g5/pilot/{sid}/pilot.meta.json",
                         "sha256": _sha(pdir / "pilot.meta.json")},
    }
    (pdir / "screen.json").write_text(json.dumps(screen), encoding="utf-8")


def _make_tree(root, mutate=None):
    (root / "spec").mkdir(parents=True)
    for name in ("calibration_tools.py", "ledger_tools.py", "g5_eval.py"):
        (root / "spec" / name).write_text("# pinned\n", encoding="utf-8")
    (root / "calibration" / "g5").mkdir(parents=True, exist_ok=True)
    (root / "calibration" / "umpire-cal-v3.json").write_text("{}\n", encoding="utf-8")
    (root / "calibration" / "g5_screen.py").write_text("# pinned\n", encoding="utf-8")
    (root / "calibration" / "g5" / "roster.json").write_text(json.dumps({
        "schema": "umpire-g5-roster/0.1",
        "selection_rule": "synthetic",
        "fit": [f"fit-{i:02d}" for i in range(1, 5)],
        "validation": ["val-01"],
        "test": [f"test-{i:02d}" for i in range(1, 9)],
        "dropped": [{"id": "test-99", "role": "test",
                      "reason": "pilot ineligible: synthetic",
                      "stats": {"accuracy": 0.5, "raw_brier": 0.3}}],
    }), encoding="utf-8")
    for i in range(1, 5):
        _write_candidate(root, "fit", f"fit-{i:02d}", [f"fit{i}a", f"fit{i}b"])
    _write_candidate(root, "validation", "val-01", ["vala", "valb"])
    for i in range(1, 9):
        _write_candidate(root, "test", f"test-{i:02d}", [f"test{i}a", f"test{i}b"])
    _write_candidate(root, "test", "test-99", ["dropa", "dropb"], write_files=False)
    if mutate:
        mutate(root)


def _finalize(root, stage="freeze"):
    patched = {
        "ROOT": root,
        "G5": root / "calibration" / "g5",
        "ARTIFACT": root / "calibration" / "umpire-cal-v3.json",
        "APPLY_PATH": root / "spec" / "calibration_tools.py",
        "APPLY_DEPS": [root / "spec" / "ledger_tools.py"],
        "EVALUATOR": root / "spec" / "g5_eval.py",
        "SCREEN_TOOL": root / "calibration" / "g5_screen.py",
        "ROSTER": root / "calibration" / "g5" / "roster.json",
    }
    saved = {k: getattr(g5build, k) for k in patched}
    try:
        for k, v in patched.items():
            setattr(g5build, k, v)
        g5build.finalize(stage, 6000, 450)
    finally:
        for k, v in saved.items():
            setattr(g5build, k, v)
    return json.loads((root / "calibration" / "g5" / "manifest.json").read_text())


class FinalizeTests(unittest.TestCase):
    def test_manifest_sections_screen_tool_roster_and_pilot_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root)
            manifest = _finalize(root)
            self.assertEqual(manifest["schema"], "umpire-g5-corpus/0.1")
            self.assertEqual(len(manifest["fit"]), 4)
            self.assertEqual(len(manifest["validation"]), 1)
            self.assertEqual(len(manifest["test"]), 8)
            self.assertEqual(manifest["screen_tool"]["path"], "calibration/g5_screen.py")
            self.assertEqual(manifest["roster"]["path"], "calibration/g5/roster.json")
            for key in ("pilot", "pilot_capture", "pilot_meta", "screen"):
                self.assertIn(key, manifest["test"][0])
            self.assertNotIn("capture", manifest["test"][0])  # freeze stage
            checks = (root / "calibration" / "g5" / "checksums.sha256").read_text()
            self.assertIn("pilot.jsonl", checks)
            self.assertIn("screen.json", checks)
            self.assertIn("roster.json", checks)

    def test_capture_stage_adds_raw_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root)
            _finalize(root, "freeze")
            for section, sid in [("test", f"test-{i:02d}") for i in range(1, 9)]:
                d = root / "calibration" / "g5" / section / sid
                (d / "capture.meta.json").write_text("{}\n", encoding="utf-8")
                (d / "raw.jsonl").write_text("{}\n", encoding="utf-8")
            for sid in [f"fit-{i:02d}" for i in range(1, 5)] + ["val-01"]:
                section = "fit" if sid.startswith("fit") else "validation"
                d = root / "calibration" / "g5" / section / sid
                (d / "capture.meta.json").write_text("{}\n", encoding="utf-8")
                (d / "raw.jsonl").write_text("{}\n", encoding="utf-8")
            manifest = _finalize(root, "capture")
            self.assertIn("capture", manifest["test"][0])
            self.assertIn("raw", manifest["test"][0])

    def test_label_overlap_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01", ["fit1a", "test1b"])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("label disjointness", str(ctx.exception))

    def test_row_collision_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01", ["test1a", "test1b"],
                             row_text="shared row text")
            _write_candidate(root, "fit", "fit-01", ["fit1a", "fit1b"],
                             row_text="shared row text")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("row disjointness", str(ctx.exception))

    def test_pilot_corpus_text_collision_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01", ["test1a", "test1b"],
                             pilot_text="test-01 corpus row 0 test1a")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("row disjointness", str(ctx.exception))

    def test_missing_screen_dies(self):
        def mutate(root):
            (root / "calibration" / "g5" / "pilot" / "test-01" / "screen.json").unlink()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("screen.json", str(ctx.exception))

    def test_ineligible_screen_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01", ["test1a", "test1b"], screen_eligible=False)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("not screen-eligible", str(ctx.exception))

    def test_wrong_roster_count_dies(self):
        def mutate(root):
            roster_path = root / "calibration" / "g5" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["test"] = roster["test"][:7]
            roster["dropped"].append({"id": "test-08", "role": "test", "reason": "dropped",
                                      "stats": {"accuracy": 0.9, "raw_brier": 0.1}})
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("K=8", str(ctx.exception))


class AuthoringAndBuildTests(unittest.TestCase):
    def _authoring(self, root, n_pilot=60, pilot_collision=False):
        labels = ["alpha", "beta"]
        rows = []
        for i in range(3):
            for lab in labels:
                rows.append({"id": f"r{i}{lab}", "text": f"corpus message {i} {lab}", "gold": lab})
        pilot = []
        for i in range(n_pilot):
            lab = labels[i % 2]
            text = "corpus message 0 alpha" if (pilot_collision and i == 0) else f"pilot message {i} {lab}"
            pilot.append({"id": f"p{i:02d}", "text": text, "gold": lab})
        spec = {
            "set_id": "test-01",
            "set_index": 0,
            "labels": labels,
            "rows": rows,
            "pilot_rows": pilot,
            "guide_text": "Choose alpha or beta.\nMessage: ",
            "policy_text": "synthetic",
            "population": "synthetic",
            "population_note": "synthetic",
            "independence": "blind-single-author",
            "blind_to_artifact_output": True,
            "authored_by": "author",
            "reviewed_by": "reviewer",
            "attested_on": "2026-12-14",
            "authored_on": "2026-12-14",
        }
        d = root / "calibration" / "g5" / "test" / "test-01"
        d.mkdir(parents=True)
        path = d / "authoring.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        return path

    def test_load_authoring_requires_60_pilot_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, n_pilot=59)
            with self.assertRaises(SystemExit) as ctx:
                g5build.load_authoring(path)
            self.assertIn("60", str(ctx.exception))

    def test_load_authoring_rejects_pilot_corpus_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, pilot_collision=True)
            with self.assertRaises(SystemExit) as ctx:
                g5build.load_authoring(path)
            self.assertIn("collides", str(ctx.exception))

    def test_build_writes_pilot_and_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root)
            patched = {"ROOT": root, "G5": root / "calibration" / "g5"}
            saved = {k: getattr(g5build, k) for k in patched}
            try:
                for k, v in patched.items():
                    setattr(g5build, k, v)
                g5build.build(path, fit_ratio=2.0, min_heldout=1)
            finally:
                for k, v in saved.items():
                    setattr(g5build, k, v)
            d = path.parent
            pilot_path = root / "calibration" / "g5" / "pilot" / "test-01" / "pilot.jsonl"
            pilot = [json.loads(l) for l in pilot_path.read_text().splitlines()]
            self.assertEqual(len(pilot), 60)
            self.assertEqual({r["set_id"] for r in pilot}, {"test-01"})
            self.assertIn('"split": "test"', pilot_path.read_text())
            self.assertFalse((d / "pilot.jsonl").exists())
            checks = (d / "checksums.sha256").read_text()
            self.assertNotIn("pilot.jsonl", checks)
            self.assertEqual(len(checks.strip().splitlines()), 3)


if __name__ == "__main__":
    unittest.main()

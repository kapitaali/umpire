#!/usr/bin/env python3
"""Tests for the G6 corpus builder (calibration/make_corpus_g6.py), draft machinery."""

import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import make_corpus_g6 as g6build  # noqa: E402


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _labels(sid):
    tag = sid.replace("-", "")
    return [f"alpha{tag}", f"bravo{tag}", f"charlie{tag}"]


def _screen_q1(labels):
    by_initial = {}
    for lab in labels:
        by_initial.setdefault(lab[0], []).append(lab)
    shared = {ch: ls for ch, ls in sorted(by_initial.items()) if len(ls) > 1}
    return {
        "rule": "Option A: every label has a pairwise-distinct first character",
        "labels": list(labels),
        "initials": [lab[0] for lab in labels],
        "distinct": not shared,
        "shared_initials": shared,
    }


def _write_candidate(root, section, sid, labels=None, row_text=None, pilot_text=None,
                     screen_eligible=True, write_files=True, q2_tag=None):
    labels = list(labels or _labels(sid))
    d = root / "calibration" / "g6" / section / sid
    d.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(2):
        for lab in labels:
            rows.append({
                "id": f"r{i}{lab}",
                "text": row_text or f"{sid} corpus row {i} {lab}",
                "gold": lab,
            })
    pilot = []
    for i in range(60):
        lab = labels[i % len(labels)]
        pilot.append({
            "id": f"p{i:02d}",
            "text": pilot_text or f"{sid} pilot row {i} {lab}",
            "gold": lab,
        })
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
        "attested_on": "2026-12-18",
        "authored_on": "2026-12-18",
    }
    (d / "authoring.json").write_text(json.dumps(spec), encoding="utf-8")
    if not write_files:
        return
    (d / "corpus.jsonl").write_text("{}\n", encoding="utf-8")
    (d / "split.json").write_text("{}\n", encoding="utf-8")
    (d / "policy.md").write_text(f"# {sid}\n", encoding="utf-8")
    pdir = root / "calibration" / "g6" / "pilot" / sid
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / "pilot.jsonl").write_text("{}\n", encoding="utf-8")
    (pdir / "pilot.raw.jsonl").write_text("{}\n", encoding="utf-8")
    (pdir / "pilot.meta.json").write_text("{}\n", encoding="utf-8")
    q1 = _screen_q1(labels)
    if not q1["distinct"]:
        eligible = False
        reason = "ineligible: Q1 shared first-character initials"
    elif not screen_eligible:
        eligible = False
        reason = "ineligible: accuracy 0.4 outside band"
    else:
        eligible = True
        reason = "eligible: synthetic"
    q2 = None
    if section == "validation":
        tag = q2_tag or "confident"
        low = {"confident": 0, "mixed": 20, "unclassified": 10}[tag]
        q2 = {
            "rule": "pilot rows with raw top probability < 0.95: confident iff <= 6/60, "
                    "mixed iff >= 15/60",
            "threshold": 0.95,
            "pilot_n": 60,
            "low_confidence_rows": low,
            "confident_max": 6,
            "mixed_min": 15,
            "tag": tag,
        }
    screen = {
        "schema": "umpire-g6-screen/0.1",
        "role": section,
        "set_id": sid,
        "stats": {"n": 60, "decoded": 60, "accuracy": 0.9, "raw_brier": 0.1},
        "eligible": eligible,
        "reason": reason,
        "q1": q1,
        "q2": q2,
        "pilot_corpus": {"path": f"calibration/g6/pilot/{sid}/pilot.jsonl",
                         "sha256": _sha(pdir / "pilot.jsonl")},
        "pilot_capture": {"path": f"calibration/g6/pilot/{sid}/pilot.raw.jsonl",
                          "sha256": _sha(pdir / "pilot.raw.jsonl")},
        "capture_meta": {"path": f"calibration/g6/pilot/{sid}/pilot.meta.json",
                         "sha256": _sha(pdir / "pilot.meta.json")},
    }
    (pdir / "screen.json").write_text(json.dumps(screen), encoding="utf-8")


def _make_tree(root, mutate=None):
    (root / "spec").mkdir(parents=True)
    for name in ("calibration_tools.py", "ledger_tools.py", "g6_eval.py"):
        (root / "spec" / name).write_text("# pinned\n", encoding="utf-8")
    (root / "calibration" / "g6").mkdir(parents=True, exist_ok=True)
    (root / "calibration" / "umpire-cal-v3.json").write_text("{}\n", encoding="utf-8")
    (root / "calibration" / "g6_screen.py").write_text("# pinned\n", encoding="utf-8")
    (root / "calibration" / "g6" / "roster.json").write_text(json.dumps({
        "schema": "umpire-g6-roster/0.1",
        "selection_rule": "synthetic",
        "fit": [f"fit-{i:02d}" for i in range(1, 5)],
        "validation": ["val-01", "val-02"],
        "test": [f"test-{i:02d}" for i in range(1, 9)],
        "validation_regimes": {"val-01": "confident", "val-02": "mixed"},
        "dropped": [{"id": "test-99", "role": "test",
                     "reason": "pilot ineligible: synthetic",
                     "stats": {"accuracy": 0.5, "raw_brier": 0.3}}],
    }), encoding="utf-8")
    for i in range(1, 5):
        _write_candidate(root, "fit", f"fit-{i:02d}")
    _write_candidate(root, "validation", "val-01", q2_tag="confident")
    _write_candidate(root, "validation", "val-02", q2_tag="mixed")
    for i in range(1, 9):
        _write_candidate(root, "test", f"test-{i:02d}")
    _write_candidate(root, "test", "test-99", screen_eligible=False, write_files=False)
    if mutate:
        mutate(root)


def _finalize(root, stage="freeze"):
    patched = {
        "ROOT": root,
        "G6": root / "calibration" / "g6",
        "TEMPLATE": root / "calibration" / "g6" / "POLICY-TEMPLATE.md",
        "ARTIFACT": root / "calibration" / "umpire-cal-v3.json",
        "APPLY_PATH": root / "spec" / "calibration_tools.py",
        "APPLY_DEPS": [root / "spec" / "ledger_tools.py"],
        "EVALUATOR": root / "spec" / "g6_eval.py",
        "SCREEN_TOOL": root / "calibration" / "g6_screen.py",
        "ROSTER": root / "calibration" / "g6" / "roster.json",
    }
    saved = {k: getattr(g6build, k) for k in patched}
    try:
        for k, v in patched.items():
            setattr(g6build, k, v)
        g6build.finalize(stage, 7200, 450)
    finally:
        for k, v in saved.items():
            setattr(g6build, k, v)
    return json.loads((root / "calibration" / "g6" / "manifest.json").read_text())


class FinalizeTests(unittest.TestCase):
    def test_manifest_sections_q2_tags_screen_tool_roster_and_pilot_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root)
            manifest = _finalize(root)
            self.assertEqual(manifest["schema"], "umpire-g6-corpus/0.1")
            self.assertEqual(manifest["k"], 8)
            self.assertEqual(manifest["k_fit"], 4)
            self.assertEqual(manifest["k_validation"], 2)
            self.assertEqual(len(manifest["fit"]), 4)
            self.assertEqual(len(manifest["validation"]), 2)
            self.assertEqual(len(manifest["test"]), 8)
            self.assertEqual(manifest["validation_regimes"],
                             {"val-01": "confident", "val-02": "mixed"})
            self.assertEqual({e["id"]: e["q2_regime"] for e in manifest["validation"]},
                             {"val-01": "confident", "val-02": "mixed"})
            self.assertEqual(manifest["screen_tool"]["path"], "calibration/g6_screen.py")
            self.assertEqual(manifest["roster"]["path"], "calibration/g6/roster.json")
            for key in ("pilot", "pilot_capture", "pilot_meta", "screen"):
                self.assertIn(key, manifest["test"][0])
            self.assertNotIn("capture", manifest["test"][0])  # freeze stage
            checks = (root / "calibration" / "g6" / "checksums.sha256").read_text()
            self.assertIn("pilot.jsonl", checks)
            self.assertIn("screen.json", checks)
            self.assertIn("roster.json", checks)

    def test_capture_stage_adds_raw_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root)
            _finalize(root, "freeze")
            selected = (
                [("fit", f"fit-{i:02d}") for i in range(1, 5)]
                + [("validation", "val-01"), ("validation", "val-02")]
                + [("test", f"test-{i:02d}") for i in range(1, 9)]
            )
            for section, sid in selected:
                d = root / "calibration" / "g6" / section / sid
                (d / "capture.meta.json").write_text("{}\n", encoding="utf-8")
                (d / "raw.jsonl").write_text("{}\n", encoding="utf-8")
            manifest = _finalize(root, "capture")
            self.assertIn("capture", manifest["test"][0])
            self.assertIn("raw", manifest["test"][0])

    def test_label_overlap_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01", labels=_labels("fit-01"))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("label disjointness", str(ctx.exception))

    def test_support_label_collision_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01", labels=["billing", "beta01", "gamma01"])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("support corpus vocabulary", str(ctx.exception))

    def test_non_three_label_vocabulary_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01", labels=["alpha01", "beta01"])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("exactly 3", str(ctx.exception))

    def test_row_collision_dies(self):
        def mutate(root):
            fit = json.loads((root / "calibration" / "g6" / "fit" / "fit-01"
                              / "authoring.json").read_text())
            path = root / "calibration" / "g6" / "test" / "test-01" / "authoring.json"
            spec = json.loads(path.read_text())
            spec["rows"][0]["text"] = fit["rows"][0]["text"]
            path.write_text(json.dumps(spec), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("row disjointness", str(ctx.exception))

    def test_pilot_corpus_text_collision_dies(self):
        def mutate(root):
            path = root / "calibration" / "g6" / "test" / "test-01" / "authoring.json"
            spec = json.loads(path.read_text())
            spec["pilot_rows"][0]["text"] = spec["rows"][0]["text"]
            path.write_text(json.dumps(spec), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("row disjointness", str(ctx.exception))

    def test_missing_screen_dies(self):
        def mutate(root):
            (root / "calibration" / "g6" / "pilot" / "test-01" / "screen.json").unlink()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("screen.json", str(ctx.exception))

    def test_ineligible_screen_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01", screen_eligible=False)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("not screen-eligible", str(ctx.exception))

    def test_selected_shared_initial_vocabulary_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-01",
                             labels=["book01", "buy01", "cancel01"])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("labels share first-character initials", str(ctx.exception))

    def test_dropped_shared_initial_candidate_is_recorded_not_fatal(self):
        def mutate(root):
            _write_candidate(root, "test", "test-99",
                             labels=["book99", "buy99", "cancel99"],
                             screen_eligible=False, write_files=False)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            manifest = _finalize(root)
            self.assertNotIn("test-99", [e["id"] for e in manifest["test"]])

    def test_validation_requires_two_domains(self):
        def mutate(root):
            roster_path = root / "calibration" / "g6" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["validation"] = ["val-01"]
            roster["dropped"].append({
                "id": "val-02", "role": "validation", "reason": "dropped",
                "stats": {"accuracy": 0.9, "raw_brier": 0.1, "q2_tag": "mixed"},
            })
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn(">= 2", str(ctx.exception))

    def test_validation_regime_coverage_required(self):
        def mutate(root):
            _write_candidate(root, "validation", "val-02", q2_tag="confident")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("Q2 validation roster must cover", str(ctx.exception))
            self.assertIn("mixed", str(ctx.exception))

    def test_validation_q2_pilot_n_must_be_60(self):
        def mutate(root):
            path = root / "calibration" / "g6" / "pilot" / "val-02" / "screen.json"
            screen = json.loads(path.read_text())
            screen["q2"]["pilot_n"] = 59
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("pilot_n", str(ctx.exception))

    def test_validation_missing_q2_dies(self):
        def mutate(root):
            path = root / "calibration" / "g6" / "pilot" / "val-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["q2"] = None
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("no valid Q2 regime tag", str(ctx.exception))

    def test_non_validation_screen_with_q2_dies(self):
        def mutate(root):
            path = root / "calibration" / "g6" / "pilot" / "test-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["q2"] = {"tag": "confident", "pilot_n": 60}
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("carries Q2 fields", str(ctx.exception))

    def test_wrong_roster_count_dies(self):
        def mutate(root):
            roster_path = root / "calibration" / "g6" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["test"] = roster["test"][:7]
            roster["dropped"].append({
                "id": "test-08", "role": "test", "reason": "dropped",
                "stats": {"accuracy": 0.9, "raw_brier": 0.1},
            })
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("K=8", str(ctx.exception))


class AuthoringAndBuildTests(unittest.TestCase):
    def _authoring(self, root, n_pilot=60, pilot_collision=False, labels=None,
                   sid="test-01", section="test"):
        labels = list(labels or ["alpha", "beta", "gamma"])
        rows = []
        for i in range(3):
            for lab in labels:
                rows.append({"id": f"r{i}{lab}", "text": f"corpus message {i} {lab}",
                             "gold": lab})
        pilot = []
        for i in range(n_pilot):
            lab = labels[i % len(labels)]
            text = ("corpus message 0 " + labels[0] if (pilot_collision and i == 0)
                    else f"pilot message {i} {lab}")
            pilot.append({"id": f"p{i:02d}", "text": text, "gold": lab})
        spec = {
            "set_id": sid,
            "set_index": 0,
            "labels": labels,
            "rows": rows,
            "pilot_rows": pilot,
            "guide_text": "Choose one of: " + ", ".join(labels) + ".\nMessage: ",
            "policy_text": "synthetic",
            "population": "synthetic",
            "population_note": "synthetic",
            "independence": "blind-single-author",
            "blind_to_artifact_output": True,
            "authored_by": "author",
            "reviewed_by": "reviewer",
            "attested_on": "2026-12-18",
            "authored_on": "2026-12-18",
        }
        d = root / "calibration" / "g6" / section / sid
        d.mkdir(parents=True)
        path = d / "authoring.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        return path

    def _build(self, root, path, min_heldout=1):
        patched = {
            "ROOT": root,
            "G6": root / "calibration" / "g6",
            "TEMPLATE": root / "calibration" / "g6" / "POLICY-TEMPLATE.md",
        }
        saved = {k: getattr(g6build, k) for k in patched}
        try:
            for k, v in patched.items():
                setattr(g6build, k, v)
            g6build.build(path, fit_ratio=2.0, min_heldout=min_heldout)
        finally:
            for k, v in saved.items():
                setattr(g6build, k, v)

    def test_load_authoring_requires_three_labels(self):
        for labels in (["alpha", "beta"], ["a1", "b1", "c1", "d1"]):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                path = self._authoring(root, labels=labels)
                with self.assertRaises(SystemExit) as ctx:
                    g6build.load_authoring(path)
                self.assertIn("exactly 3", str(ctx.exception))

    def test_load_authoring_rejects_support_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, labels=["billing", "beta", "gamma"])
            with self.assertRaises(SystemExit) as ctx:
                g6build.load_authoring(path)
            self.assertIn("support corpus vocabulary", str(ctx.exception))

    def test_shared_initial_vocabulary_is_loadable_for_screening(self):
        # Q1 is a screen eligibility gate: the candidate must still be authorable and
        # piloted so calibration/g6_screen.py can mark it ineligible and record the drop.
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, labels=["book", "buy", "cancel"])
            spec = g6build.load_authoring(path)
            self.assertEqual(spec["labels"], ["book", "buy", "cancel"])

    def test_load_authoring_requires_60_pilot_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, n_pilot=59)
            with self.assertRaises(SystemExit) as ctx:
                g6build.load_authoring(path)
            self.assertIn("60", str(ctx.exception))

    def test_load_authoring_rejects_pilot_corpus_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, pilot_collision=True)
            with self.assertRaises(SystemExit) as ctx:
                g6build.load_authoring(path)
            self.assertIn("collides", str(ctx.exception))

    def test_compose_guide_covers_three_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "authoring.json"
            guide = g6build.compose_guide(
                ["alpha", "beta", "gamma"],
                [{"text": "one", "label": "alpha"},
                 {"text": "two", "label": "beta"},
                 {"text": "three", "label": "gamma"}],
                path,
            )
            self.assertTrue(guide.endswith("Message: "))
            for lab in ("alpha", "beta", "gamma"):
                self.assertIn(f"-> {lab}", guide)

    def test_build_writes_pilot_and_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root)
            self._build(root, path)
            d = path.parent
            corpus = [json.loads(l) for l in (d / "corpus.jsonl").read_text().splitlines()]
            self.assertEqual(len(corpus), 9)
            self.assertEqual({r["split"] for r in corpus}, {"train", "test"})
            split = json.loads((d / "split.json").read_text())
            self.assertEqual(split["schema"], "umpire-g6-split/0.1")
            self.assertEqual(split["counts"], {"train": 6, "test": 3})
            pilot_path = root / "calibration" / "g6" / "pilot" / "test-01" / "pilot.jsonl"
            pilot = [json.loads(l) for l in pilot_path.read_text().splitlines()]
            self.assertEqual(len(pilot), 60)
            self.assertEqual({r["set_id"] for r in pilot}, {"test-01"})
            self.assertTrue(all(r["labels"] == ["alpha", "beta", "gamma"] for r in pilot))
            self.assertFalse((d / "pilot.jsonl").exists())
            checks = (d / "checksums.sha256").read_text()
            self.assertNotIn("pilot.jsonl", checks)
            self.assertEqual(len(checks.strip().splitlines()), 3)

    def test_build_enforces_heldout_floor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root)
            with self.assertRaises(SystemExit) as ctx:
                self._build(root, path, min_heldout=100)
            self.assertIn("floor 100", str(ctx.exception))

    def test_build_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root)
            self._build(root, path)
            first = (path.parent / "corpus.jsonl").read_bytes()
            first_pilot = (root / "calibration" / "g6" / "pilot" / "test-01" /
                           "pilot.jsonl").read_bytes()
            self._build(root, path)
            self.assertEqual((path.parent / "corpus.jsonl").read_bytes(), first)
            self.assertEqual((root / "calibration" / "g6" / "pilot" / "test-01" /
                              "pilot.jsonl").read_bytes(), first_pilot)


if __name__ == "__main__":
    unittest.main()

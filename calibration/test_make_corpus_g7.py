#!/usr/bin/env python3
"""Tests for the G7 corpus builder (calibration/make_corpus_g7.py).

Synthetic temp trees only. Exercises the ratified G7 corpus rules:
  * exact G7 sizes: fit 6x432 (all fit), validation 3x432 (288 fit + 144 held),
    test 10x864 (288 fit + 576 held), 60 dedicated pilot rows per candidate;
  * the frozen deterministic 36-row check subset (12 per label from the fit partition);
  * fit strata (2 each easy/mid/hard_mixed), validation regimes (one each
    easy/confident_mid/mixed), K=10 test sets;
  * disjoint label vocabularies (Q1 Option A distinct initials on selected sets),
    disjoint normalized row texts across all corpora and pilots;
  * manifest pins (artifact, apply path + deps, evaluator, screen tool, roster),
    screen-record field validation, dropped-candidate accounting, and capture stage.
"""

import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import make_corpus_g7 as g7build  # noqa: E402


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _labels(sid):
    # pairwise-distinct first characters and globally disjoint across sids
    return [f"a-{sid}-alias", f"b-{sid}-bridge", f"c-{sid}-carry"]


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


FIT_TAGS = {
    "fit-01": "easy", "fit-02": "easy",
    "fit-03": "mid", "fit-04": "mid",
    "fit-05": "hard_mixed", "fit-06": "hard_mixed",
}
VAL_TAGS = {"val-01": "easy", "val-02": "confident_mid", "val-03": "mixed"}


def _write_candidate(root, section, sid, labels=None, row_text=None, pilot_text=None,
                     screen_eligible=True, write_files=True, fit_tag=None, val_tag=None,
                     check_file=True):
    labels = list(labels or _labels(sid))
    d = root / "calibration" / "g7" / section / sid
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
        "attested_on": "2026-12-22",
        "authored_on": "2026-12-22",
    }
    (d / "authoring.json").write_text(json.dumps(spec), encoding="utf-8")
    if not write_files:
        return
    (d / "corpus.jsonl").write_text("{}\n", encoding="utf-8")
    (d / "split.json").write_text("{}\n", encoding="utf-8")
    (d / "policy.md").write_text(f"# {sid}\n", encoding="utf-8")
    if section in ("validation", "test") and check_file:
        (d / "check.json").write_text("{}\n", encoding="utf-8")
    pdir = root / "calibration" / "g7" / "pilot" / sid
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
    fit_obj = val_obj = None
    if section == "fit":
        tag = fit_tag or FIT_TAGS[sid]
        fit_obj = {
            "rule": "synthetic",
            "priority": ["easy", "hard_mixed", "mid"],
            "pilot_n": 60,
            "stratum": tag,
            "matched": [tag],
        }
    elif section == "validation":
        regime = val_tag or VAL_TAGS[sid]
        val_obj = {
            "rule": "synthetic",
            "pilot_n": 60,
            "regime": regime,
            "matched": [regime],
        }
    over = {
        "rule": "synthetic",
        "threshold": 0.03,
        "pilot_n": 60,
        "mean_top": 0.6,
        "accuracy": 0.5,
        "mean_top_minus_accuracy": 0.1,
        "tag": "overconfident",
        "applied_as_floor": False,
    }
    screen = {
        "schema": "umpire-g7-screen/0.1",
        "role": section,
        "set_id": sid,
        "stats": {"n": 60, "decoded": 60, "accuracy": 0.9, "raw_brier": 0.1},
        "eligible": eligible,
        "reason": reason,
        "q1": q1,
        "overconfidence": over,
        "fit_stratum": fit_obj,
        "validation_regime": val_obj,
        "pilot_corpus": {"path": f"calibration/g7/pilot/{sid}/pilot.jsonl",
                         "sha256": _sha(pdir / "pilot.jsonl")},
        "pilot_capture": {"path": f"calibration/g7/pilot/{sid}/pilot.raw.jsonl",
                          "sha256": _sha(pdir / "pilot.raw.jsonl")},
        "capture_meta": {"path": f"calibration/g7/pilot/{sid}/pilot.meta.json",
                         "sha256": _sha(pdir / "pilot.meta.json")},
    }
    (pdir / "screen.json").write_text(json.dumps(screen), encoding="utf-8")


def _selected():
    return (
        [("fit", f"fit-{i:02d}") for i in range(1, 7)]
        + [("validation", f"val-{i:02d}") for i in range(1, 4)]
        + [("test", f"test-{i:02d}") for i in range(1, 11)]
    )


def _make_tree(root, mutate=None):
    (root / "spec").mkdir(parents=True)
    for name in ("calibration_tools.py", "ledger_tools.py", "g7_eval.py"):
        (root / "spec" / name).write_text("# pinned\n", encoding="utf-8")
    (root / "calibration" / "g7").mkdir(parents=True, exist_ok=True)
    (root / "calibration" / "umpire-cal-v3.json").write_text("{}\n", encoding="utf-8")
    (root / "calibration" / "g7_screen.py").write_text("# pinned\n", encoding="utf-8")
    (root / "calibration" / "g7" / "roster.json").write_text(json.dumps({
        "schema": "umpire-g7-roster/0.1",
        "selection_rule": "synthetic",
        "fit": [f"fit-{i:02d}" for i in range(1, 7)],
        "validation": ["val-01", "val-02", "val-03"],
        "test": [f"test-{i:02d}" for i in range(1, 11)],
        "fit_strata": dict(FIT_TAGS),
        "validation_regimes": dict(VAL_TAGS),
        "dropped": [{"id": "test-99", "role": "test",
                     "reason": "pilot ineligible: synthetic",
                     "stats": {"accuracy": 0.5, "raw_brier": 0.3}}],
    }), encoding="utf-8")
    for sid, tag in FIT_TAGS.items():
        _write_candidate(root, "fit", sid, fit_tag=tag)
    for sid, tag in VAL_TAGS.items():
        _write_candidate(root, "validation", sid, val_tag=tag)
    for i in range(1, 11):
        _write_candidate(root, "test", f"test-{i:02d}")
    _write_candidate(root, "test", "test-99", screen_eligible=False, write_files=False)
    if mutate:
        mutate(root)


def _finalize(root, stage="freeze", cap=12528, per_corpus_cap=864):
    patched = {
        "ROOT": root,
        "G7": root / "calibration" / "g7",
        "ARTIFACT": root / "calibration" / "umpire-cal-v3.json",
        "APPLY_PATH": root / "spec" / "calibration_tools.py",
        "APPLY_DEPS": [root / "spec" / "ledger_tools.py"],
        "EVALUATOR": root / "spec" / "g7_eval.py",
        "SCREEN_TOOL": root / "calibration" / "g7_screen.py",
        "ROSTER": root / "calibration" / "g7" / "roster.json",
    }
    saved = {k: getattr(g7build, k) for k in patched}
    try:
        for k, v in patched.items():
            setattr(g7build, k, v)
        g7build.finalize(stage, cap, per_corpus_cap)
    finally:
        for k, v in saved.items():
            setattr(g7build, k, v)
    return json.loads((root / "calibration" / "g7" / "manifest.json").read_text())


def _write_capture(root, section, sid, complete=True):
    d = root / "calibration" / "g7" / section / sid
    corpus = d / "corpus.jsonl"
    raw = d / "raw.jsonl"
    raw.write_text("{}\n", encoding="utf-8")
    meta = {
        "schema": "umpire-g7-capture/0.1",
        "corpus": {"path": f"calibration/g7/{section}/{sid}/corpus.jsonl",
                   "sha256": _sha(corpus)},
        "hashes": {"raw_sha256": "sha256:" + _sha(raw)},
        "capture": {"complete": complete},
    }
    (d / "capture.meta.json").write_text(json.dumps(meta), encoding="utf-8")


class FinalizeTests(unittest.TestCase):
    def test_manifest_sections_roster_fit_strata_validation_regimes_and_pilot_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root)
            manifest = _finalize(root)
            self.assertEqual(manifest["schema"], "umpire-g7-corpus/0.1")
            self.assertEqual(manifest["k"], 10)
            self.assertEqual(manifest["k_fit"], 6)
            self.assertEqual(manifest["k_validation"], 3)
            self.assertEqual(len(manifest["fit"]), 6)
            self.assertEqual(len(manifest["validation"]), 3)
            self.assertEqual(len(manifest["test"]), 10)
            self.assertEqual(manifest["fit_strata"], FIT_TAGS)
            self.assertEqual(manifest["validation_regimes"], VAL_TAGS)
            self.assertEqual({e["id"]: e["fit_stratum"] for e in manifest["fit"]}, FIT_TAGS)
            self.assertEqual({e["id"]: e["validation_regime"] for e in manifest["validation"]},
                             VAL_TAGS)
            self.assertEqual(manifest["screen_tool"]["path"], "calibration/g7_screen.py")
            self.assertEqual(manifest["roster"]["path"], "calibration/g7/roster.json")
            self.assertEqual(manifest["budget"]["run_cap_decisions"], 12528)
            self.assertEqual(manifest["budget"]["per_corpus_cap_decisions"], 864)
            for key in ("pilot", "pilot_capture", "pilot_meta", "screen", "corpus",
                        "split", "policy"):
                self.assertIn(key, manifest["test"][0])
                self.assertIn(key, manifest["fit"][0])
            for e in manifest["test"] + manifest["validation"]:
                self.assertIn("check", e)
                self.assertTrue(e["check"]["path"].endswith("check.json"))
            for e in manifest["fit"]:
                self.assertNotIn("check", e)
            self.assertNotIn("capture", manifest["test"][0])  # freeze stage
            checks = (root / "calibration" / "g7" / "checksums.sha256").read_text()
            self.assertIn("check.json", checks)
            self.assertIn("pilot.jsonl", checks)
            self.assertIn("screen.json", checks)
            self.assertIn("roster.json", checks)
            self.assertIn("manifest.json", checks)

    def test_capture_stage_adds_raw_artifacts_with_checked_meta(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root)
            _finalize(root, "freeze")
            for section, sid in _selected():
                _write_capture(root, section, sid)
            manifest = _finalize(root, "capture")
            self.assertEqual(manifest["stage"], "capture")
            for e in manifest["test"][0:1] + manifest["fit"][0:1]:
                self.assertIn("capture", e)
                self.assertIn("raw", e)
                self.assertTrue(e["raw"]["path"].endswith("raw.jsonl"))
            checks = (root / "calibration" / "g7" / "checksums.sha256").read_text()
            self.assertIn("raw.jsonl", checks)
            self.assertIn("capture.meta.json", checks)

    def test_capture_stage_refuses_incomplete_meta(self):
        def mutate(root):
            pass
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            _finalize(root, "freeze")
            for section, sid in _selected():
                _write_capture(root, section, sid, complete=(sid != "test-01"))
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root, "capture")
            self.assertIn("capture is not complete", str(ctx.exception))

    def test_capture_stage_refuses_raw_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root)
            _finalize(root, "freeze")
            for section, sid in _selected():
                _write_capture(root, section, sid)
            d = root / "calibration" / "g7" / "fit" / "fit-01"
            (d / "raw.jsonl").write_text('{"tampered": true}\n', encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root, "capture")
            self.assertIn("raw hash does not match", str(ctx.exception))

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
            fit = json.loads((root / "calibration" / "g7" / "fit" / "fit-01"
                              / "authoring.json").read_text())
            path = (root / "calibration" / "g7" / "test" / "test-01"
                    / "authoring.json")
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
            path = root / "calibration" / "g7" / "test" / "test-01" / "authoring.json"
            spec = json.loads(path.read_text())
            spec["pilot_rows"][0]["text"] = spec["rows"][0]["text"]
            path.write_text(json.dumps(spec), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("row disjointness", str(ctx.exception))

    def test_pilot_collision_across_candidates_dies(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "test" / "test-01" / "authoring.json"
            other = root / "calibration" / "g7" / "fit" / "fit-01" / "authoring.json"
            spec = json.loads(path.read_text())
            fit = json.loads(other.read_text())
            spec["pilot_rows"][0]["text"] = fit["rows"][0]["text"]
            path.write_text(json.dumps(spec), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("row disjointness", str(ctx.exception))

    def test_missing_screen_dies(self):
        def mutate(root):
            (root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json").unlink()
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

    def test_wrong_roster_test_count_dies(self):
        def mutate(root):
            roster_path = root / "calibration" / "g7" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["test"] = roster["test"][:9]
            roster["dropped"].append({
                "id": "test-10", "role": "test", "reason": "dropped",
                "stats": {"accuracy": 0.9, "raw_brier": 0.1},
            })
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("K=10", str(ctx.exception))

    def test_wrong_roster_fit_count_dies(self):
        def mutate(root):
            roster_path = root / "calibration" / "g7" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["fit"] = roster["fit"][:5]
            del roster["fit_strata"]["fit-06"]
            roster["dropped"].append({
                "id": "fit-06", "role": "fit", "reason": "dropped",
                "stats": {"accuracy": 0.9, "raw_brier": 0.1},
            })
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("G7 requires 6", str(ctx.exception))

    def test_fit_stratum_counts_must_be_two_each(self):
        def mutate(root):
            roster_path = root / "calibration" / "g7" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["fit_strata"]["fit-06"] = "easy"
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("fit stratum 'easy' has 3 selected, need 2", str(ctx.exception))

    def test_validation_roster_regime_coverage_required(self):
        def mutate(root):
            roster_path = root / "calibration" / "g7" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["validation_regimes"]["val-03"] = "confident_mid"
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("validation roster must cover exactly one each", str(ctx.exception))

    def test_validation_screen_regime_must_match_roster(self):
        def mutate(root):
            _write_candidate(root, "validation", "val-03", val_tag="confident_mid")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("does not match roster 'mixed'", str(ctx.exception))

    def test_fit_screen_stratum_must_match_roster(self):
        def mutate(root):
            _write_candidate(root, "fit", "fit-01", fit_tag="mid")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("does not match roster 'easy'", str(ctx.exception))

    def test_fit_screen_pilot_n_must_be_60(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "pilot" / "fit-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["fit_stratum"]["pilot_n"] = 59
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("pilot_n is not 60", str(ctx.exception))

    def test_validation_screen_pilot_n_must_be_60(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "pilot" / "val-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["validation_regime"]["pilot_n"] = 60
            screen["validation_regime"]["pilot_n"] = 59
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("pilot_n is not 60", str(ctx.exception))

    def test_test_screen_carrying_fit_or_validation_fields_dies(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["fit_stratum"] = {"stratum": "easy", "pilot_n": 60}
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("carries fit/validation fields", str(ctx.exception))

    def test_validation_screen_carrying_fit_fields_dies(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "pilot" / "val-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["fit_stratum"] = {"stratum": "easy", "pilot_n": 60}
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("carries fit fields", str(ctx.exception))

    def test_fit_screen_carrying_validation_fields_dies(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "pilot" / "fit-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["validation_regime"] = {"regime": "easy", "pilot_n": 60}
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("carries validation fields", str(ctx.exception))

    def test_missing_check_subset_for_test_dies(self):
        def mutate(root):
            (root / "calibration" / "g7" / "test" / "test-01" / "check.json").unlink()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("36-row check subset", str(ctx.exception))

    def test_fit_domain_carrying_check_subset_dies(self):
        def mutate(root):
            (root / "calibration" / "g7" / "fit" / "fit-01" / "check.json").write_text(
                "{}\n", encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("fit domains must not carry a check subset", str(ctx.exception))

    def test_omitted_dropped_candidate_dies(self):
        def mutate(root):
            _write_candidate(root, "test", "test-98", write_files=False)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("dropped list omits candidate", str(ctx.exception))

    def test_unknown_dropped_candidate_dies(self):
        def mutate(root):
            roster_path = root / "calibration" / "g7" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["dropped"].append({
                "id": "fit-99", "role": "fit", "reason": "dropped",
                "stats": {"accuracy": 0.9, "raw_brier": 0.1},
            })
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("names unknown candidate", str(ctx.exception))

    def test_dropped_stats_are_required(self):
        def mutate(root):
            roster_path = root / "calibration" / "g7" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["dropped"][0]["stats"] = {"accuracy": 0.5}
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("raw_brier", str(ctx.exception))

    def test_screen_pilot_hash_mismatch_dies(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["pilot_corpus"]["sha256"] = "0" * 64
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("screen pilot_corpus hash does not match", str(ctx.exception))

    def test_screen_q1_fields_mismatch_dies(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["q1"]["initials"] = ["z", "y", "x"]
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("screen Q1 fields do not match", str(ctx.exception))

    def test_missing_overconfidence_tag_dies(self):
        def mutate(root):
            path = root / "calibration" / "g7" / "pilot" / "test-01" / "screen.json"
            screen = json.loads(path.read_text())
            screen["overconfidence"] = None
            path.write_text(json.dumps(screen), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("missing its descriptive overconfidence tag", str(ctx.exception))

    def test_selected_candidate_without_authoring_dies(self):
        def mutate(root):
            roster_path = root / "calibration" / "g7" / "roster.json"
            roster = json.loads(roster_path.read_text())
            roster["test"] = roster["test"][:9] + ["test-77"]
            roster_path.write_text(json.dumps(roster), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_tree(root, mutate)
            with self.assertRaises(SystemExit) as ctx:
                _finalize(root)
            self.assertIn("no authoring.json", str(ctx.exception))


class AuthoringAndBuildTests(unittest.TestCase):
    def _authoring(self, root, section="test", sid=None, n_pilot=60, pilot_collision=False,
                   labels=None, row_count=None, remove_row=False, per_label_override=None,
                   guide_text=None, guide_examples=None, **overrides):
        labels = list(labels or ["alpha", "bravo", "charlie"])
        sid = sid or {"fit": "fit-01", "validation": "val-01", "test": "test-01"}[section]
        per_label = g7build.ROWS_PER_LABEL[section]
        if per_label_override is not None:
            per_label = per_label_override
        rows = []
        for lab in labels:
            for i in range(per_label):
                rows.append({"id": f"{lab}-{i:03d}", "text": f"{sid} corpus {lab} {i}",
                             "gold": lab})
        if row_count is not None:
            rows = rows[:row_count]
        if remove_row:
            rows = rows[:-1]
        pilot = []
        for i in range(n_pilot):
            lab = labels[i % len(labels)]
            text = (rows[0]["text"] if (pilot_collision and i == 0 and rows)
                    else f"{sid} pilot {i} {lab}")
            pilot.append({"id": f"p{i:02d}", "text": text, "gold": lab})
        spec = {
            "set_id": sid,
            "set_index": 0,
            "labels": labels,
            "rows": rows,
            "pilot_rows": pilot,
            "guide_text": (guide_text if guide_text is not None else
                           "Choose one of: " + ", ".join(labels) + ".\nMessage: "),
            "policy_text": "synthetic",
            "population": "synthetic",
            "population_note": "synthetic",
            "independence": "blind-single-author",
            "blind_to_artifact_output": True,
            "authored_by": "author",
            "reviewed_by": "reviewer",
            "attested_on": "2026-12-22",
            "authored_on": "2026-12-22",
        }
        if guide_examples is not None:
            spec.pop("guide_text")
            spec["guide_examples"] = guide_examples
        spec.update(overrides)
        d = root / "calibration" / "g7" / section / sid
        d.mkdir(parents=True, exist_ok=True)
        path = d / "authoring.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        return path

    def _build(self, root, path):
        patched = {
            "ROOT": root,
            "G7": root / "calibration" / "g7",
            "ARTIFACT": root / "calibration" / "umpire-cal-v3.json",
            "APPLY_PATH": root / "spec" / "calibration_tools.py",
            "APPLY_DEPS": [root / "spec" / "ledger_tools.py"],
            "EVALUATOR": root / "spec" / "g7_eval.py",
            "SCREEN_TOOL": root / "calibration" / "g7_screen.py",
            "ROSTER": root / "calibration" / "g7" / "roster.json",
        }
        saved = {k: getattr(g7build, k) for k in patched}
        try:
            for k, v in patched.items():
                setattr(g7build, k, v)
            g7build.build(path)
        finally:
            for k, v in saved.items():
                setattr(g7build, k, v)

    def test_load_authoring_requires_three_labels(self):
        for labels in (["alpha", "bravo"], ["a1", "b1", "c1", "d1"]):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                path = self._authoring(root, labels=labels)
                with self.assertRaises(SystemExit) as ctx:
                    g7build.load_authoring(path)
                self.assertIn("exactly 3", str(ctx.exception))

    def test_load_authoring_rejects_support_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, labels=["billing", "bravo", "charlie"])
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("support corpus vocabulary", str(ctx.exception))

    def test_shared_initial_vocabulary_is_loadable_for_screening(self):
        # Q1 is a screen/finalize eligibility gate: a shared-initial candidate must
        # still be authorable and buildable so it can be piloted and recorded as dropped.
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, labels=["book", "buy", "cancel"])
            spec = g7build.load_authoring(path)
            self.assertEqual(spec["labels"], ["book", "buy", "cancel"])

    def test_load_authoring_requires_60_pilot_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, n_pilot=59)
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("60", str(ctx.exception))

    def test_load_authoring_rejects_pilot_corpus_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, pilot_collision=True)
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("collides", str(ctx.exception))

    def test_load_authoring_rejects_scaffold_variant_and_near_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root)
            data = json.loads(path.read_text())
            data["rows"][1]["text"] = data["rows"][0]["text"] + " (case 2)"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("scaffold variant suffix", str(ctx.exception))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root)
            data = json.loads(path.read_text())
            data["rows"][1]["text"] = data["rows"][0]["text"].upper() + "!"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("near-duplicate", str(ctx.exception))

    def test_load_authoring_requires_a4_fields_filled(self):
        for key, value in (("authored_by", "TBD"), ("reviewed_by", ""),
                           ("attested_on", None), ("authored_on", "tbd")):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                path = self._authoring(root, **{key: value})
                with self.assertRaises(SystemExit) as ctx:
                    g7build.load_authoring(path)
                self.assertIn("A4 field", str(ctx.exception))

    def test_load_authoring_requires_blind_independence_consistency(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, blind_to_artifact_output=False)
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("contradicts", str(ctx.exception))

    def test_load_authoring_requires_guide_to_name_labels_and_end_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, guide_text="Choose alpha or bravo. Message: ")
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("does not name the label", str(ctx.exception))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, guide_text="Choose alpha, bravo, charlie.")
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("end with 'Message: '", str(ctx.exception))

    def test_load_authoring_requires_exact_g7_row_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="test", remove_row=True)
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("requires exactly 864 corpus rows", str(ctx.exception))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="fit", remove_row=True)
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("requires exactly 432 corpus rows", str(ctx.exception))

    def test_load_authoring_requires_per_label_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="test")
            data = json.loads(path.read_text())
            # move one charlie row to alpha: total 864, counts 289/288/287
            for r in reversed(data["rows"]):
                if r["gold"] == "charlie":
                    r["gold"] = "alpha"
                    break
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("label 'alpha' has 289 corpus rows, expected 288", str(ctx.exception))

    def test_compose_guide_covers_three_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "authoring.json"
            guide = g7build.compose_guide(
                ["alpha", "bravo", "charlie"],
                [{"text": "one", "label": "alpha"},
                 {"text": "two", "label": "bravo"},
                 {"text": "three", "label": "charlie"}],
                path,
            )
            self.assertTrue(guide.endswith("Message: "))
            for lab in ("alpha", "bravo", "charlie"):
                self.assertIn(f"-> {lab}", guide)

    def test_guide_examples_are_composed_at_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            examples = [{"text": f"example {lab}", "label": lab}
                        for lab in ("alpha", "bravo", "charlie")]
            path = self._authoring(root, section="fit", guide_examples=examples)
            spec = g7build.load_authoring(path)
            self.assertTrue(spec["guide_text"].endswith("Message: "))
            self.assertIn("example bravo -> bravo", spec["guide_text"])

    def test_split_rows_exact_sizes_and_determinism(self):
        for section, rows_total, train, held, per_lab_train, per_lab_held in (
            ("fit", 432, 432, 0, 144, 0),
            ("validation", 432, 288, 144, 96, 48),
            ("test", 864, 288, 576, 96, 192),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                path = self._authoring(root, section=section)
                spec = g7build.load_authoring(path)
                assignment, counts, per_label, per_set_seed, root_seed, fit_ratio = \
                    g7build.split_rows(spec, section)
                self.assertEqual(counts, {"train": train, "test": held})
                self.assertEqual(len(assignment), rows_total)
                self.assertEqual(sum(1 for v in assignment.values() if v == "train"), train)
                self.assertEqual(sum(1 for v in assignment.values() if v == "test"), held)
                for lab in spec["labels"]:
                    self.assertEqual(per_label[lab], {"train": per_lab_train, "test": per_lab_held})
                self.assertEqual(root_seed, g7build.ROOT_SEED)
                self.assertEqual(per_set_seed, g7build.ROOT_SEED)
                self.assertEqual(fit_ratio, g7build.FIT_RATIO[section])
                # deterministic on a second call
                again = g7build.split_rows(spec, section)
                self.assertEqual(again[0], assignment)

    def test_build_check_subset_rule_12_per_label_sorted_by_id(self):
        labels = ["alpha", "bravo", "charlie"]
        rows = []
        for lab in labels:
            for i in range(144):
                rows.append({"id": f"{lab}-{i:03d}", "split": "train", "gold": lab})
        check = g7build.build_check_subset(rows, labels, "val-01")
        self.assertEqual(check["schema"], "umpire-g7-check/0.1")
        self.assertEqual(check["n"], 36)
        self.assertEqual(check["per_label"], 12)
        for lab in labels:
            expected = [f"{lab}-{i * 12:03d}" for i in range(12)]
            self.assertEqual(check["per_label_row_ids"][lab], expected)
        self.assertEqual(check["row_ids"], sorted(
            rid for ids in check["per_label_row_ids"].values() for rid in ids))

    def test_build_test_set_exact_splits_check_subset_and_pilot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="test")
            self._build(root, path)
            d = path.parent
            corpus = [json.loads(l) for l in (d / "corpus.jsonl").read_text().splitlines()]
            self.assertEqual(len(corpus), 864)
            self.assertEqual(sum(1 for r in corpus if r["split"] == "train"), 288)
            self.assertEqual(sum(1 for r in corpus if r["split"] == "test"), 576)
            for lab in ("alpha", "bravo", "charlie"):
                rows = [r for r in corpus if r["gold"] == lab]
                self.assertEqual(len(rows), 288)
                self.assertEqual(sum(1 for r in rows if r["split"] == "train"), 96)
                self.assertEqual(sum(1 for r in rows if r["split"] == "test"), 192)
            self.assertTrue(all(r["state"]["text"].endswith(r["message"]) for r in corpus))
            split = json.loads((d / "split.json").read_text())
            self.assertEqual(split["schema"], "umpire-g7-split/0.1")
            self.assertEqual(split["role"], "test")
            self.assertEqual(split["split_ratio"], "1:2 fit:held-out")
            self.assertEqual(split["counts"], {"train": 288, "test": 576})
            self.assertEqual(split["per_set_seed"], g7build.ROOT_SEED)
            for r in corpus:
                self.assertEqual(split["assignment"][r["id"]], r["split"])
            check = json.loads((d / "check.json").read_text())
            self.assertEqual(check["schema"], "umpire-g7-check/0.1")
            self.assertEqual(check["set_id"], "test-01")
            self.assertEqual(check["n"], 36)
            self.assertEqual(len(check["row_ids"]), 36)
            corpus_by_id = {r["id"]: r for r in corpus}
            for lab, ids in check["per_label_row_ids"].items():
                self.assertEqual(len(ids), 12)
                for rid in ids:
                    self.assertEqual(corpus_by_id[rid]["split"], "train")
                    self.assertEqual(corpus_by_id[rid]["gold"], lab)
            # 96 fit rows per label sorted by id; indices floor(i*96/12) = 8*i
            alpha_train = sorted(r["id"] for r in corpus
                                 if r["gold"] == "alpha" and r["split"] == "train")
            self.assertEqual(check["per_label_row_ids"]["alpha"],
                             [alpha_train[i * 8] for i in range(12)])
            pilot_path = root / "calibration" / "g7" / "pilot" / "test-01" / "pilot.jsonl"
            pilot = [json.loads(l) for l in pilot_path.read_text().splitlines()]
            self.assertEqual(len(pilot), 60)
            self.assertEqual({r["set_id"] for r in pilot}, {"test-01"})
            self.assertTrue(all(r["labels"] == ["alpha", "bravo", "charlie"] for r in pilot))
            self.assertFalse((d / "pilot.jsonl").exists())
            checks = (d / "checksums.sha256").read_text().strip().splitlines()
            self.assertEqual(len(checks), 4)
            names = [line.split("  ", 1)[1] for line in checks]
            self.assertEqual(names, [
                "calibration/g7/test/test-01/corpus.jsonl",
                "calibration/g7/test/test-01/split.json",
                "calibration/g7/test/test-01/policy.md",
                "calibration/g7/test/test-01/check.json",
            ])
            for line in checks:
                digest, rel = line.split("  ", 1)
                self.assertEqual(digest, _sha(root / rel))
            policy = (d / "policy.md").read_text()
            self.assertIn("Check subset: 36 rows (12 per label)", policy)

    def test_build_fit_domain_has_no_heldout_or_check_subset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="fit")
            self._build(root, path)
            d = path.parent
            corpus = [json.loads(l) for l in (d / "corpus.jsonl").read_text().splitlines()]
            self.assertEqual(len(corpus), 432)
            self.assertEqual({r["split"] for r in corpus}, {"train"})
            self.assertFalse((d / "check.json").exists())
            split = json.loads((d / "split.json").read_text())
            self.assertEqual(split["counts"], {"train": 432, "test": 0})
            self.assertIsNone(split["fit_ratio"])
            self.assertEqual(split["split_ratio"], "all-fit")
            checks = (d / "checksums.sha256").read_text().strip().splitlines()
            self.assertEqual(len(checks), 3)
            self.assertNotIn("check.json", (d / "checksums.sha256").read_text())
            self.assertIn("Check subset: none (fit domain)", (d / "policy.md").read_text())

    def test_build_validation_set_split_2_to_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="validation")
            self._build(root, path)
            d = path.parent
            split = json.loads((d / "split.json").read_text())
            self.assertEqual(split["split_ratio"], "2:1 fit:held-out")
            self.assertEqual(split["counts"], {"train": 288, "test": 144})
            for lab in ("alpha", "bravo", "charlie"):
                self.assertEqual(split["per_label"][lab], {"train": 96, "test": 48})
            check = json.loads((d / "check.json").read_text())
            self.assertEqual(check["n"], 36)
            self.assertIn("check.json",
                          (d / "checksums.sha256").read_text())

    def test_build_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="test")
            self._build(root, path)
            d = path.parent
            pilot = root / "calibration" / "g7" / "pilot" / "test-01" / "pilot.jsonl"
            first = {name: (d / name).read_bytes() for name in
                     ("corpus.jsonl", "split.json", "policy.md", "check.json",
                      "checksums.sha256")}
            first_pilot = pilot.read_bytes()
            self._build(root, path)
            for name, data in first.items():
                self.assertEqual((d / name).read_bytes(), data, name)
            self.assertEqual(pilot.read_bytes(), first_pilot)

    def test_build_removes_stale_check_and_pilot_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            # a test candidate built once then re-authored as fit in the same dir is
            # impossible by set_id/section layout; instead seed stale files directly
            path = self._authoring(root, section="fit")
            d = path.parent
            (d / "check.json").write_text("{}\n", encoding="utf-8")
            (d / "pilot.jsonl").write_text("{}\n", encoding="utf-8")
            self._build(root, path)
            self.assertFalse((d / "check.json").exists())
            self.assertFalse((d / "pilot.jsonl").exists())

    def test_build_rejects_wrong_row_count(self):
        for section, row_count, expected in (("test", 863, 864), ("validation", 431, 432)):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                path = self._authoring(root, section=section, row_count=row_count)
                with self.assertRaises(SystemExit) as ctx:
                    self._build(root, path)
                self.assertIn(f"exactly {expected} corpus rows", str(ctx.exception))

    def test_build_rejects_non_ascii_and_multiline_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="fit")
            data = json.loads(path.read_text())
            data["rows"][0]["text"] = data["rows"][0]["text"] + " café"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("not ASCII", str(ctx.exception))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            path = self._authoring(root, section="fit")
            data = json.loads(path.read_text())
            data["rows"][0]["text"] = data["rows"][0]["text"] + "\nsecond line"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                g7build.load_authoring(path)
            self.assertIn("multiline", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

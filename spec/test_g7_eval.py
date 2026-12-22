#!/usr/bin/env python3
"""Tests for the ratified G7 evaluator (spec/g7_eval.py), synthetic temp trees only.

Run:
    python3 spec/test_g7_eval.py
    python3 -m unittest discover -s spec -p 'test_g7_eval.py'

Covers the G7 contract of `design/W9-G7-PREREG.md` (RATIFIED 2026-12-22; Q1-Q5 and the
pre-capture amendment pinning fit-stratum overlap priority easy > hard_mixed > mid):
  * G7 screen rules (Q1 Option A, fit strata priority/boundaries, validation regimes,
    overconfidence tag rounding) and differential equality with calibration/g7_screen.py;
  * exact 36-row check-subset rule (12 per label from the fit partition, sorted ids);
  * G7 corpus manifest shape: 6 fit domains (2 each easy/mid/hard_mixed), 3 validation
    domains (easy/confident_mid/mixed), 10 test sets, pinned roster/screen-tool/evaluator/
    apply-path/artifact, 60-row pilots;
  * arm evaluation (M_platt36 headline, Z_platt/Z_temp, D_iso, A, scratch controls, F, T_i),
    shrunk-lambda boundaries, paired-bootstrap equality to the reference implementation;
  * decision rule PASS / FAIL / INCONCLUSIVE (aggregate margins, raw CI upper 0.00,
    +0.04 per-set point guard, per-set raw CI failure guard, incoherence handling) and
    the Brier-PASS/log-loss rules in verdict_statement;
  * report/write/check byte stability and drift refusals (pins, screen records, Q1,
    labels/rows disjointness, check subset, artifact version).
"""

import contextlib
import hashlib
import io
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

import g7_eval  # noqa: E402

sys.path.insert(0, str(ROOT / "calibration"))
try:
    import calibration_tools as cal  # noqa: E402
except Exception:  # pragma: no cover
    cal = None
try:
    import g7_screen  # noqa: E402
except Exception:  # pragma: no cover
    g7_screen = None

PINS = {
    "test-pin": {
        "model": "test-pin",
        "weights_hash": "sha256:weights",
        "prompt_template_sha256": "sha256:template",
        "runner": {"binary_sha256": "sha256:runner"},
        "gguf": {"sha256": "sha256:gguf"},
        "sampling": {"temperature": 0.0, "top_k": 0, "top_p": 1.0},
        "server": {"invocation": "test"},
    }
}

FIT_PROFILES = ("easy_fit", "easy_fit", "mid_fit", "mid_fit", "hard_fit", "hard_fit")
VAL_PROFILES = ("easy_val", "confident_mid_val", "mixed_val")


def _write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def _labels_for(sid):
    # pairwise-distinct first characters per vocabulary; globally disjoint across sets
    return [f"a-{sid}-alias", f"b-{sid}-bridge", f"c-{sid}-carry"]


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _probs(labels, top, top_label):
    rest = (1.0 - top) / (len(labels) - 1)
    return {lab: (top if lab == top_label else rest) for lab in labels}


def _pilot_profile(kind):
    # (n_correct, top_correct, top_wrong)
    return {
        "easy_fit": (54, 0.99, 0.99),
        "mid_fit": (51, 0.99, 0.99),
        "hard_fit": (45, 0.80, 0.80),
        "easy_val": (54, 0.99, 0.60),
        "confident_mid_val": (48, 0.99, 0.99),
        "mixed_val": (48, 0.80, 0.80),
        "test": (54, 0.80, 0.80),
    }[kind]


def _entry(root, section, sid, labels, n_train, n_test, rng, pins_path, pilot_kind):
    d = root / "calibration" / "g7" / section / sid
    d.mkdir(parents=True, exist_ok=True)
    pdir = root / "calibration" / "g7" / "pilot" / sid
    pdir.mkdir(parents=True, exist_ok=True)
    per_label_train = n_train // len(labels)
    per_label_test = n_test // len(labels)
    assert per_label_train * len(labels) == n_train
    assert per_label_test * len(labels) == n_test
    corpus_rows, raw_rows = [], []
    for split, count in (("train", per_label_train), ("test", per_label_test)):
        for li, lab in enumerate(labels):
            for i in range(count):
                rid = f"{sid}-{'f' if split == 'train' else 'h'}-{li}-{i:03d}"
                msg = f"{sid} {split} msg {li} {i}"
                corpus_rows.append({"id": rid, "state": {"text": "Message: " + msg},
                                    "message": msg, "labels": list(labels),
                                    "gold": lab, "split": split})
                correct = rng.random() < 0.78
                key = lab if correct else labels[(li + 1) % len(labels)]
                top = round(0.45 + 0.54 * rng.random(), 6)
                raw_rows.append({"id": rid, "split": split, "gold": lab,
                                 "correct": correct,
                                 "record": {"key": key, "probabilities": _probs(labels, top, key)}})
    _write_jsonl(d / "corpus.jsonl", corpus_rows)
    _write_jsonl(d / "raw.jsonl", raw_rows)
    (d / "capture.meta.json").write_text(json.dumps({"schema": "fixture"}, indent=2) + "\n",
                                         encoding="utf-8")
    (d / "policy.md").write_text(f"# {sid}\n", encoding="utf-8")
    seed = 100 + sum(ord(ch) for ch in sid)
    (d / "split.json").write_text(json.dumps({"per_set_seed": seed}, indent=2) + "\n",
                                  encoding="utf-8")

    # dedicated 60-row pilot: derived from the F-only rules in the prereg
    n_correct, top_ok, top_bad = _pilot_profile(pilot_kind)
    pilot_rows, pilot_raw = [], []
    for i in range(60):
        rid = f"{sid}-p{i:03d}"
        li = i % len(labels)
        lab = labels[li]
        msg = f"{sid} pilot msg {i}"
        pilot_rows.append({"id": rid, "state": {"text": "Message: " + msg}, "message": msg,
                           "labels": list(labels), "gold": lab, "split": "test",
                           "set_id": sid})
        correct = i < n_correct
        key = lab if correct else labels[(li + 1) % len(labels)]
        top = top_ok if correct else top_bad
        pilot_raw.append({"id": rid, "split": "test", "gold": lab, "correct": correct,
                          "record": {"key": key, "probabilities": _probs(labels, top, key)}})
    _write_jsonl(pdir / "pilot.jsonl", pilot_rows)
    _write_jsonl(pdir / "pilot.raw.jsonl", pilot_raw)
    pilot_meta = {
        "schema": "umpire-calibration-capture/0.1",
        "corpus": {"path": f"calibration/g7/pilot/{sid}/pilot.jsonl",
                   "sha256": "sha256:" + _sha(pdir / "pilot.jsonl"), "examples": 60},
        "pin": {"id": "test-pin", "weights_hash": "sha256:weights",
                "prompt_template_sha256": "sha256:template",
                "runner_binary_sha256": "sha256:runner", "gguf_sha256": "sha256:gguf"},
        "seed": 7,
        "capture": {"complete": True, "captured": 60,
                    "host_sha256": "sha256:1e769fcd99223f5a"},
        "hashes": {"raw_sha256": "sha256:" + _sha(pdir / "pilot.raw.jsonl")},
    }
    (pdir / "pilot.meta.json").write_text(json.dumps(pilot_meta, indent=2) + "\n",
                                          encoding="utf-8")
    screen = pdir / "screen.json"
    run = subprocess.run(
        [sys.executable, str(root / "calibration" / "g7_screen.py"), "write", str(screen),
         "--role", section, "--pilot", str(pdir / "pilot.jsonl"),
         "--capture", str(pdir / "pilot.raw.jsonl"),
         "--meta", str(pdir / "pilot.meta.json"),
         "--pins", str(pins_path)],
        capture_output=True, text=True)
    if run.returncode != 0:
        raise RuntimeError(f"screen fixture failed: {run.stdout}{run.stderr}")
    rec = json.loads(screen.read_text(encoding="utf-8"))
    if rec.get("eligible") is not True:
        raise RuntimeError(f"fixture pilot for {sid} ({pilot_kind}) is not eligible: "
                           f"{rec.get('reason')}")

    entry = {"id": sid, "role": section, "labels": labels, "population": "synthetic",
             "independence": "blind-single-author", "blind_to_artifact_output": True,
             "authored_by": "author", "reviewed_by": "reviewer",
             "attested_on": "2026-12-22", "authored_on": "2026-12-22"}
    for key, name in (("corpus", "corpus.jsonl"), ("split", "split.json"),
                      ("policy", "policy.md"), ("capture", "capture.meta.json"),
                      ("raw", "raw.jsonl")):
        p = d / name
        entry[key] = {"path": str(p.relative_to(root)), "sha256": _sha(p)}
    for key, name in (("pilot", "pilot.jsonl"), ("pilot_capture", "pilot.raw.jsonl"),
                      ("pilot_meta", "pilot.meta.json"), ("screen", "screen.json")):
        p = pdir / name
        entry[key] = {"path": str(p.relative_to(root)), "sha256": _sha(p)}
    if section in ("validation", "test"):
        per_label, all_ids = g7_eval.expected_check_subset(corpus_rows, labels, sid)
        check_obj = {
            "schema": "umpire-g7-check/0.1", "set_id": sid, "n": 36, "per_label": 12,
            "labels": list(labels), "indices_rule": "synthetic frozen rule",
            "per_label_row_ids": per_label, "row_ids": all_ids,
        }
        check_path = d / "check.json"
        check_path.write_text(json.dumps(check_obj, indent=2, sort_keys=True) + "\n",
                              encoding="utf-8")
        entry["check"] = {"path": str(check_path.relative_to(root)), "sha256": _sha(check_path)}
    if section == "fit":
        entry["fit_stratum"] = rec["fit_stratum"]["stratum"]
    elif section == "validation":
        entry["validation_regime"] = rec["validation_regime"]["regime"]
    return entry


def _synthetic_tree(root: pathlib.Path, val_profiles=VAL_PROFILES) -> pathlib.Path:
    (root / "spec").mkdir(parents=True, exist_ok=True)
    (root / "calibration" / "g7").mkdir(parents=True, exist_ok=True)
    (root / "harness").mkdir(parents=True, exist_ok=True)
    for name in ("calibration_tools.py", "ledger_tools.py", "g7_eval.py"):
        shutil.copy2(ROOT / "spec" / name, root / "spec" / name)
    shutil.copy2(ROOT / "calibration" / "g7_screen.py", root / "calibration" / "g7_screen.py")
    pins_path = root / "harness" / "pins.json"
    pins_path.write_text(json.dumps(PINS, indent=2) + "\n", encoding="utf-8")

    artifact = {
        "method": "isotonic/1",
        "data_version": g7_eval.EXPECTED_ARTIFACT_VERSION,
        "isotonic": {"points": [[0.0, 0.05], [0.5, 0.5], [0.8, 0.88], [1.0, 0.99]]},
    }
    artifact_path = root / "calibration" / "umpire-cal-v3.json"
    artifact_path.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")

    rng = random.Random(7)
    fit = []
    for i, kind in enumerate(FIT_PROFILES):
        sid = f"fit-{i + 1:02d}"
        fit.append(_entry(root, "fit", sid, _labels_for(sid), 36, 0, rng, pins_path, kind))
    validation = []
    for i, kind in enumerate(val_profiles):
        sid = f"val-{i + 1:02d}"
        validation.append(_entry(root, "validation", sid, _labels_for(sid), 36, 18, rng,
                                 pins_path, kind))
    test = []
    for i in range(10):
        sid = f"test-{i + 1:02d}"
        test.append(_entry(root, "test", sid, _labels_for(sid), 36, 18, rng, pins_path, "test"))

    roster = {
        "schema": "umpire-g7-roster/0.1",
        "selection_rule": "synthetic",
        "slots": {"fit": 6, "validation": 3, "test": 10},
        "fit": [e["id"] for e in fit],
        "validation": [e["id"] for e in validation],
        "test": [e["id"] for e in test],
        "fit_strata": {e["id"]: e["fit_stratum"] for e in fit},
        "validation_regimes": {e["id"]: e["validation_regime"] for e in validation},
        "dropped": [{"id": "test-99", "role": "test", "reason": "synthetic drop",
                     "stats": {"accuracy": 0.5, "raw_brier": 0.3}}],
        "pilot_stats": {},
    }
    roster_path = root / "calibration" / "g7" / "roster.json"
    roster_path.write_text(json.dumps(roster, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    manifest = {
        "schema": "umpire-g7-corpus/0.1",
        "stage": "capture",
        "k": len(test), "k_fit": len(fit), "k_validation": len(validation),
        "root_seed": 20261222,
        "fit_ratio": {"fit": None, "validation": 2.0, "test": 0.5},
        "split_ratio": {"fit": "all-fit", "validation": "2:1 fit:held-out",
                        "test": "1:2 fit:held-out"},
        "artifact": {"path": "calibration/umpire-cal-v3.json", "sha256": _sha(artifact_path)},
        "apply_path": {"path": "spec/calibration_tools.py",
                       "sha256": _sha(root / "spec" / "calibration_tools.py")},
        "apply_path_deps": [{"path": "spec/ledger_tools.py",
                             "sha256": _sha(root / "spec" / "ledger_tools.py")}],
        "evaluator": {"path": "spec/g7_eval.py",
                      "sha256": _sha(root / "spec" / "g7_eval.py")},
        "screen_tool": {"path": "calibration/g7_screen.py",
                        "sha256": _sha(root / "calibration" / "g7_screen.py")},
        "roster": {"path": "calibration/g7/roster.json", "sha256": _sha(roster_path)},
        "fit_strata": {e["id"]: e["fit_stratum"] for e in fit},
        "validation_regimes": {e["id"]: e["validation_regime"] for e in validation},
        "budget": {"per_corpus_cap_decisions": 864, "run_cap_decisions": 12528},
        "fit": fit, "validation": validation, "test": test,
    }
    (root / "calibration" / "g7" / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return root


def _run(tree, *args):
    return subprocess.run([sys.executable, str(tree / "spec" / "g7_eval.py"), *args],
                          capture_output=True, text=True)


class TestRulesAndMath(unittest.TestCase):
    def test_initial_check_option_a(self):
        ok = g7_eval.initial_check(["alpha", "bravo", "charlie"])
        self.assertTrue(ok["distinct"])
        self.assertEqual(ok["initials"], ["a", "b", "c"])
        bad = g7_eval.initial_check(["book", "buy", "cancel"])
        self.assertFalse(bad["distinct"])
        self.assertEqual(bad["shared_initials"], {"b": ["book", "buy"]})

    def test_fit_stratum_priority_and_boundaries(self):
        # overlap mid + hard_mixed -> priority hard_mixed > mid
        overlap = g7_eval.fit_stratum(0.85, 12)
        self.assertEqual(overlap["stratum"], "hard_mixed")
        self.assertEqual(overlap["matched"], ["hard_mixed", "mid"])
        # easy inclusive min, low-top max inclusive
        self.assertEqual(g7_eval.fit_stratum(0.90, 6)["stratum"], "easy")
        self.assertIsNone(g7_eval.fit_stratum(0.90, 7)["stratum"])
        # easy max exclusive
        self.assertIsNone(g7_eval.fit_stratum(0.98, 0)["stratum"])
        # mid inclusive min with low-top below the hard_mixed overlap threshold
        self.assertEqual(g7_eval.fit_stratum(0.80, 0)["stratum"], "mid")
        self.assertEqual(g7_eval.fit_stratum(0.80, 12)["stratum"], "hard_mixed")
        # hard_mixed first branch inclusive min, max exclusive
        self.assertEqual(g7_eval.fit_stratum(0.65, 60)["stratum"], "hard_mixed")
        self.assertEqual(g7_eval.fit_stratum(0.879, 12)["stratum"], "hard_mixed")
        self.assertIsNone(g7_eval.fit_stratum(0.50, 60)["stratum"])

    def test_validation_regime_boundaries(self):
        # easy: accuracy [0.90,0.98), raw Brier [0.02,0.08] inclusive
        self.assertEqual(g7_eval.validation_regime(0.90, 0.02, 0)["regime"], "easy")
        self.assertEqual(g7_eval.validation_regime(0.90, 0.08, 0)["regime"], "easy")
        self.assertIsNone(g7_eval.validation_regime(0.90, 0.080001, 0)["regime"])
        self.assertIsNone(g7_eval.validation_regime(0.98, 0.05, 0)["regime"])
        # confident_mid: accuracy (0.75,0.90), low-top <= 6/60
        self.assertEqual(g7_eval.validation_regime(0.80, 0.10, 6)["regime"], "confident_mid")
        self.assertIsNone(g7_eval.validation_regime(0.75, 0.10, 0)["regime"])
        self.assertIsNone(g7_eval.validation_regime(0.80, 0.10, 7)["regime"])
        # mixed: accuracy (0.70,0.90), low-top >= 15/60
        self.assertEqual(g7_eval.validation_regime(0.80, 0.10, 15)["regime"], "mixed")
        self.assertIsNone(g7_eval.validation_regime(0.80, 0.10, 14)["regime"])
        self.assertIsNone(g7_eval.validation_regime(0.70, 0.10, 15)["regime"])

    def test_overconfidence_tag_rounding_boundary(self):
        at = g7_eval.overconfidence_tag([0.03], 0.0)
        self.assertEqual(at["tag"], "overconfident")
        self.assertEqual(at["mean_top_minus_accuracy"], 0.03)
        below = g7_eval.overconfidence_tag([0.029999], 0.0)
        self.assertEqual(below["tag"], "not_overconfident")
        rounded = g7_eval.overconfidence_tag([0.0300004], 0.0)
        self.assertEqual(rounded["mean_top_minus_accuracy"], 0.03)
        self.assertEqual(rounded["tag"], "overconfident")
        self.assertFalse(at["applied_as_floor"])

    def test_screen_rule_functions_match_g7_screen(self):
        if g7_screen is None:
            self.skipTest("g7_screen unavailable")
        for acc in (0.5, 0.65, 0.75, 0.8, 0.85, 0.879, 0.90, 0.92, 0.98):
            for low in (0, 6, 7, 12, 14, 15, 60):
                self.assertEqual(g7_eval.fit_stratum(acc, low),
                                 g7_screen.fit_stratum(acc, low), (acc, low))
                self.assertEqual(g7_eval.eligibility("fit", acc, 0.1, low),
                                 g7_screen.eligibility("fit", acc, 0.1, low), (acc, low))
                for br in (0.02, 0.04, 0.08, 0.0801, 0.16):
                    self.assertEqual(g7_eval.validation_regime(acc, br, low),
                                     g7_screen.validation_regime(acc, br, low),
                                     (acc, br, low))
        for labels in (["alpha", "bravo", "charlie"], ["book", "buy", "cancel"]):
            self.assertEqual(g7_eval.initial_check(labels), g7_screen.initial_check(labels))
        tops = [0.99] * 54 + [0.60] * 6
        self.assertEqual(g7_eval.overconfidence_tag(tops, 0.9),
                         g7_screen.overconfidence_tag(tops, 0.9))

    def test_paired_bootstrap_fast_matches_reference(self):
        rng = random.Random(17)
        size = 40
        correct = [rng.random() > 0.35 for _ in range(size)]
        conf_a = [round(0.3 + 0.65 * rng.random(), 6) for _ in range(size)]
        conf_b = [round(0.3 + 0.65 * rng.random(), 6) for _ in range(size)]
        n = 200
        seed = 17
        draws = g7_eval.make_draws(size, n=n, seed=seed)
        prep_a = g7_eval.prep_vector(conf_a, correct)
        prep_b = g7_eval.prep_vector(conf_b, correct)
        for metric in ("brier", "logloss", "ece"):
            ref = g7_eval.percentile_ci(
                g7_eval.paired_bootstrap(conf_a, correct, conf_b, correct, metric,
                                         n=n, seed=seed), n=n)
            got = g7_eval.paired_ci_fast(prep_a, prep_b, metric, draws, size)
            self.assertEqual(got, ref, metric)

    def test_paired_bootstrap_size_one(self):
        a = g7_eval.prep_vector([0.8], [True])
        b = g7_eval.prep_vector([0.2], [True])
        draws = g7_eval.make_draws(1, n=10, seed=1)
        self.assertEqual(g7_eval.paired_ci_fast(a, b, "brier", draws, 1), [0.6, 0.6])
        self.assertEqual(g7_eval.paired_ci_fast(a, b, "logloss", draws, 1),
                         [round(g7_eval.logloss([0.2], [True]) - g7_eval.logloss([0.8], [True]), 6)] * 2)
        self.assertEqual(g7_eval.paired_ci_fast(a, b, "ece", draws, 1), [0.6, 0.6])

    def test_check_subset_rule(self):
        labels = ["alpha", "bravo", "charlie"]
        rows = []
        for lab in labels:
            for i in range(24):
                rows.append({"id": f"{lab}-{i:03d}", "split": "train", "gold": lab})
        per_label, ids = g7_eval.expected_check_subset(list(reversed(rows)), labels, "test-01")
        for lab in labels:
            self.assertEqual(per_label[lab], [f"{lab}-{i * 2:03d}" for i in range(12)])
        self.assertEqual(ids, sorted(r for ls in per_label.values() for r in ls))
        short = [{"id": "a-0", "split": "train", "gold": "alpha"}] * 11
        with self.assertRaises(SystemExit) as ctx:
            g7_eval.expected_check_subset(short, ["alpha"], "test-01")
        self.assertIn("only 11 fit rows", str(ctx.exception))

    def test_adapt_platt_map_grid_and_penalty(self):
        rng = random.Random(5)
        labels = ["alpha", "bravo", "charlie"]
        check = []
        for i in range(36):
            correct = rng.random() > 0.3
            key = labels[0] if correct else labels[1]
            check.append({"id": f"r{i}", "correct": correct,
                          "record": {"key": key, "probabilities":
                                     _probs(labels, 0.85, key)}})
        grid = g7_eval.check_sse_grid(check)
        a0, b0 = 0.6, -0.2
        a, b = g7_eval.adapt_platt_map(grid, (a0, b0), (0.5, 0.25))
        self.assertIn(a, g7_eval.A_MAP_GRID)
        self.assertIn(b, g7_eval.B_MAP_GRID)
        # manual argmin over the frozen grid equals the helper
        best = None
        for ia, aa in enumerate(g7_eval.A_MAP_GRID):
            for ib, bb in enumerate(g7_eval.B_MAP_GRID):
                val = grid[ia][ib] + 0.5 * (aa - a0) ** 2 + 0.25 * (bb - b0) ** 2
                if best is None or val < best[0] - g7_eval.FIT_TIE_TOL:
                    best = (val, aa, bb)
        self.assertEqual((a, b), (best[1], best[2]))


class TestVerdictRule(unittest.TestCase):
    CAND = "M_platt36"

    def _fixture(self, agg_ti_delta=0.0, agg_ti_ci=(-0.01, 0.02),
                 agg_raw_delta=-0.01, agg_raw_ci=(-0.02, 0.0),
                 set_ti_delta=None, set_raw_delta=None, set_raw_ci=None,
                 n_sets=10, status="evaluated", missing_ci=False):
        sets = []
        for i in range(n_sets):
            ti_d = set_ti_delta(i) if callable(set_ti_delta) else (
                set_ti_delta if set_ti_delta is not None else 0.0)
            raw_d = set_raw_delta(i) if callable(set_raw_delta) else (
                set_raw_delta if set_raw_delta is not None else 0.0)
            raw_ci = set_raw_ci(i) if callable(set_raw_ci) else (
                set_raw_ci if set_raw_ci is not None else [-0.02, 0.02])
            sets.append({
                "id": f"test-{i + 1:02d}",
                "status": status if not callable(status) else status(i),
                "candidates": {
                    self.CAND: {
                        "delta_vs_t_i": {"brier": {"delta": ti_d, "ci95": [-0.02, 0.02]}},
                        "delta_vs_raw": {"brier": {"delta": raw_d, "ci95": raw_ci}},
                    }
                },
            })
        aggregates = {
            self.CAND: {
                "brier": {
                    "vs_t_i": {"delta": agg_ti_delta,
                               "ci95": None if missing_ci else list(agg_ti_ci),
                               "n_sets": n_sets},
                    "vs_raw": {"delta": agg_raw_delta,
                               "ci95": None if missing_ci else list(agg_raw_ci),
                               "n_sets": n_sets},
                }
            }
        }
        return aggregates, sets

    def _verdict(self, **kw):
        agg, sets = self._fixture(**kw)
        return g7_eval.verdict_for("brier", agg, sets, self.CAND)

    def test_pass_at_exact_inclusive_boundaries(self):
        # aggregate vs T_i upper == 0.02, vs raw upper == 0.00, point guards == 0.04,
        # per-set raw CI lower == 0.04 (not strictly above -> not FAIL)
        got = self._verdict(agg_ti_ci=(-0.01, 0.02), agg_raw_ci=(-0.02, 0.0),
                            set_ti_delta=0.04, set_raw_delta=0.04,
                            set_raw_ci=[-0.01, 0.04])
        self.assertEqual(got, "PASS")

    def test_fail_when_vs_t_i_lower_exceeds_margin(self):
        self.assertEqual(self._verdict(agg_ti_ci=(0.0201, 0.03)), "FAIL")

    def test_fail_when_vs_raw_lower_exceeds_margin(self):
        self.assertEqual(self._verdict(agg_raw_ci=(0.0201, 0.03)), "FAIL")

    def test_fail_when_any_set_raw_ci_lower_exceeds_guard(self):
        def raw_ci(i):
            return (0.041, 0.06) if i == 4 else (-0.02, 0.02)
        self.assertEqual(self._verdict(set_raw_ci=raw_ci), "FAIL")

    def test_inconclusive_when_raw_ci_upper_above_zero(self):
        self.assertEqual(self._verdict(agg_raw_ci=(-0.02, 0.0001)), "INCONCLUSIVE")

    def test_inconclusive_when_t_i_ci_upper_above_margin(self):
        self.assertEqual(self._verdict(agg_ti_ci=(-0.01, 0.0201)), "INCONCLUSIVE")

    def test_inconclusive_when_per_set_t_i_point_exceeds_guard(self):
        def ti(i):
            return 0.0401 if i == 9 else 0.0
        self.assertEqual(self._verdict(set_ti_delta=ti), "INCONCLUSIVE")

    def test_inconclusive_when_per_set_raw_point_exceeds_guard(self):
        def raw(i):
            return 0.0401 if i == 0 else 0.0
        self.assertEqual(self._verdict(set_raw_delta=raw), "INCONCLUSIVE")

    def test_inconclusive_when_fewer_than_k_sets(self):
        self.assertEqual(self._verdict(n_sets=9), "INCONCLUSIVE")

    def test_inconclusive_when_any_set_not_evaluated(self):
        def status(i):
            return "evaluated" if i != 2 else "not evaluable (>2% excluded rows)"
        self.assertEqual(self._verdict(status=status), "INCONCLUSIVE")

    def test_inconclusive_when_ci_missing(self):
        self.assertEqual(self._verdict(missing_ci=True), "INCONCLUSIVE")

    def test_verdict_statement_brier_pass_never_unqualified_with_logloss(self):
        s = g7_eval.verdict_statement({"brier": "PASS", "logloss": "FAIL", "ece": "PASS"})
        self.assertIn("Brier PASS blocked by co-primary log-loss FAIL", s)
        self.assertIn("not a G7 PASS", s)
        s = g7_eval.verdict_statement({"brier": "PASS", "logloss": "INCONCLUSIVE",
                                       "ece": "PASS"})
        self.assertIn("Brier PASS / log-loss INCONCLUSIVE", s)
        self.assertIn("not an unqualified G7 PASS", s)
        s = g7_eval.verdict_statement({"brier": "PASS", "logloss": "PASS", "ece": "PASS"})
        self.assertEqual(s, "G7 Brier PASS with co-primary log-loss PASS (secondary ECE PASS)")
        s = g7_eval.verdict_statement({"brier": "FAIL", "logloss": "PASS", "ece": "FAIL"})
        self.assertEqual(s, "G7 Brier FAIL (co-primary log-loss PASS; secondary ECE FAIL)")
        s = g7_eval.verdict_statement({"brier": "INCONCLUSIVE", "logloss": "FAIL",
                                       "ece": "INCONCLUSIVE"})
        self.assertEqual(s, "G7 Brier INCONCLUSIVE (co-primary log-loss FAIL; secondary ECE INCONCLUSIVE)")


class TestSyntheticTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="g7-eval-test-")
        cls.base = pathlib.Path(cls._tmp.name)
        cls.tree = _synthetic_tree(cls.base / "repo")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def _copy_tree(self, name):
        dest = self.base / name
        shutil.copytree(self.tree, dest)
        return dest

    def test_load_manifest_shape_and_screen_validation(self):
        manifest = g7_eval.load_manifest(self.tree)
        self.assertEqual(manifest["k"], 10)
        self.assertEqual(manifest["k_fit"], 6)
        self.assertEqual(manifest["k_validation"], 3)
        self.assertEqual(manifest["_fit_strata"],
                         {"fit-01": "easy", "fit-02": "easy", "fit-03": "mid",
                          "fit-04": "mid", "fit-05": "hard_mixed",
                          "fit-06": "hard_mixed"})
        self.assertEqual(manifest["_validation_regimes"],
                         {"val-01": "easy", "val-02": "confident_mid",
                          "val-03": "mixed"})
        self.assertNotIn("check", manifest["fit"][0])
        self.assertIn("check", manifest["validation"][0])
        self.assertIn("check", manifest["test"][0])
        self.assertEqual(len(manifest["test"]), 10)

    def test_evaluate_set_arms_and_shrunk_boundaries(self):
        manifest = g7_eval.load_manifest(self.tree)
        artifact = json.loads((self.tree / manifest["artifact"]["path"]).read_text())
        points = artifact["isotonic"]["points"]
        pooled = []
        for entry in manifest["fit"]:
            raw = g7_eval.load_jsonl(self.tree / entry["raw"]["path"])
            corpus = {r["id"]: r for r in
                      g7_eval.load_jsonl(self.tree / entry["corpus"]["path"])}
            pooled.extend(r for r in raw if corpus[r["id"]]["split"] == "train")
        a0, b0 = g7_eval.fit_platt(pooled)
        temp_star = g7_eval.fit_temperature(pooled)
        fit_points = cal.isotonic_fit(
            [(g7_eval.top_probability(r["record"]), 1.0 if r["correct"] else 0.0)
             for r in pooled])
        entry = manifest["test"][0]
        rec = g7_eval.evaluate_set(
            self.tree, entry, points, fit_points, a0, b0, temp_star,
            {"Z_platt": 0.0, "Z_temp": 0.0, "D_iso": 0.0}, (0.5, 0.25))
        self.assertEqual(rec["status"], "evaluated")
        self.assertEqual(rec["attempted"], 54)
        self.assertEqual(rec["decoded"], 54)
        self.assertEqual(rec["excluded"], 0)
        self.assertEqual(rec["n_fit_rows"], 36)
        self.assertEqual(rec["n_heldout_rows"], 18)
        self.assertEqual(rec["n_check_rows"], 36)
        self.assertEqual(set(rec["candidates"]), set(g7_eval.CANDIDATE_ARMS))
        self.assertIn("delta_vs_scratch_m", rec["candidates"]["M_platt36"])
        self.assertNotIn("delta_vs_scratch_m", rec["candidates"]["Z_platt"])
        self.assertEqual(rec["selected_tau"], [0.5, 0.25])
        self.assertEqual(rec["selected_lambda"],
                         {"Z_platt": 0.0, "Z_temp": 0.0, "D_iso": 0.0})
        # lambda=0 shrinks every global arm back to raw F
        for arm in ("Z_platt", "Z_temp", "D_iso"):
            self.assertEqual(rec["arms"][arm], rec["arms"]["F"], arm)
        for cand in g7_eval.CANDIDATE_ARMS:
            for metric in g7_eval.METRICS:
                c = rec["candidates"][cand]
                self.assertAlmostEqual(
                    c["delta_vs_raw"][metric]["delta"],
                    rec["arms"][cand][metric] - rec["arms"]["F"][metric],
                    places=5)
                self.assertAlmostEqual(
                    c["delta_vs_t_i"][metric]["delta"],
                    rec["arms"][cand][metric] - rec["arms"]["T_i"][metric],
                    places=5)
                lo, hi = c["delta_vs_raw"][metric]["ci95"]
                self.assertLessEqual(lo, hi)
        m = rec["candidates"]["M_platt36"]["delta_vs_scratch_m"]
        for metric in g7_eval.METRICS:
            self.assertAlmostEqual(
                m[metric]["delta"],
                rec["arms"]["M_platt36"][metric] - rec["arms"]["scratch_platt36"][metric],
                places=5)

    def test_evaluate_set_excluded_and_missing_check_statuses(self):
        tree = self._copy_tree("statuses")
        manifest = g7_eval.load_manifest(tree)
        entry = manifest["test"][0]
        raw_path = tree / entry["raw"]["path"]
        rows = g7_eval.load_jsonl(raw_path)
        check_ids = set(json.loads((tree / entry["check"]["path"]).read_text())["row_ids"])
        points = [[0.0, 0.5], [1.0, 0.5]]
        self.assertEqual(len([r for r in rows if r["id"] in check_ids]), 36)

        # missing check row: 1/54 = 1.85% excluded <= 2% -> incomplete check subset status
        one_check = sorted(check_ids)[0]
        _write_jsonl(raw_path, [r for r in rows if r["id"] != one_check])
        rec = g7_eval.evaluate_set(tree, entry, points, points, 1.0, 0.0, 1.0,
                                    {"Z_platt": 0.0, "Z_temp": 0.0, "D_iso": 0.0},
                                    (0.5, 0.25))
        self.assertEqual(rec["status"], "not evaluable (incomplete 36-row check subset)")
        self.assertEqual(rec["excluded"], 1)

        # >2% excluded rows (2/54 = 3.7%) -> excluded status takes precedence
        keep = {r["id"] for r in rows[:2]}
        _write_jsonl(raw_path, [r for r in rows if r["id"] not in keep])
        rec2 = g7_eval.evaluate_set(tree, entry, points, points, 1.0, 0.0, 1.0,
                                     {"Z_platt": 0.0, "Z_temp": 0.0, "D_iso": 0.0},
                                     (0.5, 0.25))
        self.assertEqual(rec2["status"], "not evaluable (>2% excluded rows)")
        self.assertEqual(rec2["excluded"], 2)

    def test_check_subset_drift_is_refused(self):
        tree = self._copy_tree("checkdrift")
        manifest = g7_eval.load_manifest(tree)
        entry = manifest["test"][0]
        check_path = tree / entry["check"]["path"]
        check_obj = json.loads(check_path.read_text())
        check_obj["row_ids"] = list(reversed(check_obj["row_ids"]))
        check_path.write_text(json.dumps(check_obj, indent=2, sort_keys=True) + "\n",
                              encoding="utf-8")
        manifest_path = tree / "calibration" / "g7" / "manifest.json"
        raw_manifest = json.loads(manifest_path.read_text())
        raw_entry = raw_manifest["test"][0]
        raw_entry["check"]["sha256"] = _sha(check_path)
        manifest_path.write_text(json.dumps(raw_manifest, indent=2, sort_keys=True) + "\n",
                                 encoding="utf-8")
        with self.assertRaises(SystemExit) as ctx:
            g7_eval.load_set_inputs(tree, raw_entry)
        self.assertIn("check subset does not reproduce", str(ctx.exception))

    def test_report_is_byte_stable_and_headlines_M_platt36(self):
        a, b = _run(self.tree, "report"), _run(self.tree, "report")
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        out = a.stdout
        self.assertIn("fit roster: fit-01=easy, fit-02=easy, fit-03=mid, fit-04=mid, "
                      "fit-05=hard_mixed, fit-06=hard_mixed", out)
        self.assertIn("validation regimes: val-01=easy, val-02=confident_mid, "
                      "val-03=mixed", out)
        self.assertIn("validation selection (regret minimax over 3 domains", out)
        self.assertIn("M_platt36", out)
        self.assertIn("Z_platt", out)
        self.assertIn("Z_temp", out)
        self.assertIn("D_iso", out)
        self.assertIn("scratch_platt36", out)
        self.assertIn("VERDICT (headline candidate M_platt36, primary brier)", out)
        self.assertIn("STATEMENT:", out)

    def test_write_then_check(self):
        verdict = self.tree / "calibration" / "g7" / "verdict.json"
        w = _run(self.tree, "write", str(verdict))
        self.assertEqual(w.returncode, 0, w.stderr)
        data = json.loads(verdict.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], "umpire-g7-verdict/0.1")
        self.assertIn("RATIFIED 2026-12-22", data["design"])
        self.assertIn("easy > hard_mixed > mid", data["design"])
        self.assertEqual(data["headline_candidate"], "M_platt36")
        self.assertEqual(data["scratch_m_arm"], "scratch_platt36")
        self.assertEqual(data["primary"], "brier")
        self.assertEqual(data["co_primary"], "logloss")
        self.assertEqual(data["secondary"], "ece")
        c = data["constants"]
        self.assertEqual(c["margin"], 0.02)
        self.assertEqual(c["per_set_guard"], 0.04)
        self.assertEqual(c["raw_aggregate_ci_upper"], 0.00)
        self.assertEqual(c["expected_k_test"], 10)
        self.assertEqual(c["expected_k_fit"], 6)
        self.assertEqual(c["expected_k_validation"], 3)
        self.assertEqual(c["check_rows"], 36)
        self.assertEqual(c["check_per_label"], 12)
        self.assertEqual(c["fit_stratum_priority"], ["easy", "hard_mixed", "mid"])
        self.assertIn("screen_bands", c)
        self.assertEqual(data["fit_strata"],
                         {"fit-01": "easy", "fit-02": "easy", "fit-03": "mid",
                          "fit-04": "mid", "fit-05": "hard_mixed",
                          "fit-06": "hard_mixed"})
        self.assertEqual(data["validation_regimes"],
                         {"val-01": "easy", "val-02": "confident_mid",
                          "val-03": "mixed"})
        self.assertEqual(len(data["sets"]), 10)
        self.assertEqual(set(data["candidate_verdicts"]), set(g7_eval.CANDIDATE_ARMS))
        self.assertEqual(data["aggregate"], data["aggregates"]["M_platt36"])
        self.assertEqual(data["verdict"], data["candidate_verdicts"]["M_platt36"]["brier"])
        self.assertEqual(data["verdict_statement"],
                         g7_eval.verdict_statement(data["verdicts"]))
        self.assertIn("screened-regime only", data["claim_ceiling"])
        self.assertEqual(data["validation_selection"]["domain_order"],
                         ["val-01", "val-02", "val-03"])
        self.assertEqual(len(data["validation_selection"]["arms"]), 4)
        for arm in ("Z_platt", "Z_temp", "D_iso"):
            sel = data["validation_selection"]["arms"][arm]
            self.assertIn(sel["selected_lambda"], g7_eval.LAMBDA_GRID)
            self.assertEqual(len(sel["max_regret"]), len(g7_eval.LAMBDA_GRID))
        sel_m = data["validation_selection"]["arms"]["M_platt36"]
        self.assertEqual(len(sel_m["max_regret"]), len(g7_eval.TAU_GRID))
        self.assertIn(sel_m["selected_tau"], [[a, b] for a, b in g7_eval.TAU_GRID])
        chk = _run(self.tree, "check", str(verdict))
        self.assertEqual(chk.returncode, 0, chk.stderr)
        self.assertIn("reproduce", chk.stdout)

    def test_check_reports_verdict_drift_without_traceback(self):
        verdict = self.tree / "calibration" / "g7" / "verdict.json"
        if not verdict.exists():
            self.assertEqual(_run(self.tree, "write", str(verdict)).returncode, 0)
        data = json.loads(verdict.read_text(encoding="utf-8"))
        data["verdict"] = "PASS" if data["verdict"] != "PASS" else "FAIL"
        verdict.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
        c = _run(self.tree, "check", str(verdict))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)
        self.assertNotIn("Traceback", c.stderr)

    def test_check_reports_set_drift_without_traceback(self):
        verdict = self.tree / "calibration" / "g7" / "verdict.json"
        if not verdict.exists():
            self.assertEqual(_run(self.tree, "write", str(verdict)).returncode, 0)
        data = json.loads(verdict.read_text(encoding="utf-8"))
        data["sets"][0]["n_heldout_rows"] += 1
        verdict.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
        c = _run(self.tree, "check", str(verdict))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)
        self.assertIn("set", c.stderr)
        self.assertNotIn("Traceback", c.stderr)

    def test_check_missing_verdict_returns_2(self):
        missing = self.tree / "calibration" / "g7" / "missing-verdict.json"
        c = _run(self.tree, "check", str(missing))
        self.assertEqual(c.returncode, 2)
        self.assertIn("no committed verdict", c.stderr)


class TestDriftRefusals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="g7-eval-drift-")
        cls.base = pathlib.Path(cls._tmp.name)
        cls.tree = _synthetic_tree(cls.base / "repo")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def setUp(self):
        self._case_tmp = tempfile.TemporaryDirectory(prefix="g7-case-")
        self.tree = pathlib.Path(self._case_tmp.name) / "tree"
        shutil.copytree(type(self).tree, self.tree)

    def tearDown(self):
        self._case_tmp.cleanup()

    def _manifest(self):
        path = self.tree / "calibration" / "g7" / "manifest.json"
        return path, json.loads(path.read_text(encoding="utf-8"))

    def _write_manifest(self, path, manifest):
        path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")

    def _patch_screen(self, section, sid, mutate):
        path, manifest = self._manifest()
        entry = [e for e in manifest[section] if e["id"] == sid][0]
        screen_path = self.tree / entry["screen"]["path"]
        record = json.loads(screen_path.read_text(encoding="utf-8"))
        mutate(record)
        screen_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
        entry["screen"]["sha256"] = _sha(screen_path)
        self._write_manifest(path, manifest)

    def _assert_refused(self, needle):
        r = _run(self.tree, "report")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(needle, r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_refuses_when_an_input_hash_drifted(self):
        raw = self.tree / "calibration" / "g7" / "test" / "test-01" / "raw.jsonl"
        raw.write_text(raw.read_text(encoding="utf-8") + '{"id":"x"}\n', encoding="utf-8")
        self._assert_refused("DRIFT")

    def test_refuses_artifact_data_version_drift(self):
        artifact_path = self.tree / "calibration" / "umpire-cal-v3.json"
        artifact = json.loads(artifact_path.read_text())
        artifact["data_version"] = "cal-v1:0000000000000000"
        artifact_path.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n",
                                 encoding="utf-8")
        path, manifest = self._manifest()
        manifest["artifact"]["sha256"] = _sha(artifact_path)
        self._write_manifest(path, manifest)
        self._assert_refused("artifact data_version")

    def test_refuses_label_overlap_across_sections(self):
        path, manifest = self._manifest()
        fit_labels = list(manifest["fit"][0]["labels"])
        entry = manifest["test"][0]
        entry["labels"] = fit_labels
        screen_path = self.tree / entry["screen"]["path"]
        record = json.loads(screen_path.read_text(encoding="utf-8"))
        record["q1"] = g7_eval.initial_check(fit_labels)
        screen_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
        entry["screen"]["sha256"] = _sha(screen_path)
        self._write_manifest(path, manifest)
        self._assert_refused("DISJOINTNESS label")

    def test_refuses_row_collision_across_sections(self):
        path, manifest = self._manifest()
        fit_corpus = self.tree / manifest["fit"][0]["corpus"]["path"]
        fit_first = json.loads(fit_corpus.read_text().splitlines()[0])
        entry = manifest["test"][0]
        test_corpus = self.tree / entry["corpus"]["path"]
        rows = [json.loads(line) for line in test_corpus.read_text().splitlines()]
        rows[0]["message"] = fit_first["message"]
        _write_jsonl(test_corpus, rows)
        entry["corpus"]["sha256"] = _sha(test_corpus)
        self._write_manifest(path, manifest)
        self._assert_refused("DISJOINTNESS row")

    def test_refuses_a_manifest_without_the_screen_tool(self):
        path, manifest = self._manifest()
        manifest.pop("screen_tool", None)
        self._write_manifest(path, manifest)
        self._assert_refused("screen tool")

    def test_refuses_a_manifest_without_the_roster(self):
        path, manifest = self._manifest()
        manifest.pop("roster", None)
        self._write_manifest(path, manifest)
        self._assert_refused("roster")

    def test_refuses_a_manifest_without_apply_path_deps(self):
        path, manifest = self._manifest()
        manifest.pop("apply_path_deps", None)
        self._write_manifest(path, manifest)
        self._assert_refused("apply_path_deps")

    def test_refuses_a_manifest_without_capture_artifacts(self):
        path, manifest = self._manifest()
        manifest["test"][0].pop("capture", None)
        self._write_manifest(path, manifest)
        self._assert_refused("capture")

    def test_refuses_wrong_k_test_count(self):
        path, manifest = self._manifest()
        manifest["test"] = manifest["test"][:9]
        self._write_manifest(path, manifest)
        self._assert_refused("K=10")

    def test_refuses_manifest_validation_regime_mapping_mismatch(self):
        path, manifest = self._manifest()
        manifest["validation_regimes"]["val-03"] = "confident_mid"
        self._write_manifest(path, manifest)
        self._assert_refused("manifest validation_regimes does not match")

    def test_refuses_validation_roster_regime_coverage(self):
        # a tree whose 3 validation pilots cover only easy + 2x confident_mid
        bad_tree = _synthetic_tree(
            pathlib.Path(self._case_tmp.name) / "badcoverage",
            val_profiles=("easy_val", "confident_mid_val", "confident_mid_val"))
        r = _run(bad_tree, "report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("validation roster must cover exactly one each", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_refuses_an_ineligible_screen_record(self):
        def mutate(rec):
            rec["eligible"] = False
            rec["reason"] = "ineligible: synthetic test"
        self._patch_screen("test", "test-01", mutate)
        self._assert_refused("NOT eligible")

    def test_refuses_a_drifted_screen_stat(self):
        def mutate(rec):
            rec["stats"]["accuracy"] = 0.123456
        self._patch_screen("test", "test-01", mutate)
        self._assert_refused("screen accuracy drifted")

    def test_refuses_a_drifted_q1_record(self):
        def mutate(rec):
            rec["q1"]["distinct"] = False
            rec["q1"]["shared_initials"] = {"a": ["fake"]}
        self._patch_screen("test", "test-01", mutate)
        self._assert_refused("Q1 fields drifted")

    def test_refuses_a_shared_initial_vocabulary_under_q1(self):
        path, manifest = self._manifest()
        entry = manifest["test"][0]
        labels = ["a-xx-1", "a-xx-2", "z-xx-3"]
        entry["labels"] = labels
        screen_path = self.tree / entry["screen"]["path"]
        record = json.loads(screen_path.read_text(encoding="utf-8"))
        record["q1"] = g7_eval.initial_check(labels)
        screen_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
        entry["screen"]["sha256"] = _sha(screen_path)
        self._write_manifest(path, manifest)
        self._assert_refused("Q1 Option A")

    def test_refuses_a_drifted_screen_pilot_hash(self):
        def mutate(rec):
            rec["pilot_corpus"]["sha256"] = "0" * 64
        self._patch_screen("test", "test-01", mutate)
        self._assert_refused("DRIFT on set test-01 screen pilot_corpus")

    def test_refuses_overconfidence_drift(self):
        def mutate(rec):
            rec["overconfidence"]["tag"] = "not_overconfident"
            rec["overconfidence"]["mean_top_minus_accuracy"] = -0.5
        self._patch_screen("test", "test-01", mutate)
        self._assert_refused("overconfidence tag drifted")

    def test_refuses_fit_stratum_drift(self):
        def mutate(rec):
            rec["fit_stratum"]["stratum"] = "mid"
        self._patch_screen("fit", "fit-01", mutate)
        self._assert_refused("fit stratum drifted")

    def test_refuses_validation_regime_drift(self):
        def mutate(rec):
            rec["validation_regime"]["regime"] = "mixed"
        self._patch_screen("validation", "val-01", mutate)
        self._assert_refused("validation regime drifted")


if __name__ == "__main__":
    unittest.main()

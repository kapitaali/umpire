#!/usr/bin/env python3
"""Tests for the G5 evaluator (umpire-side).

Run:
    python3 spec/test_g5_eval.py
    python3 -m unittest discover -s spec -p 'test_g5_eval.py'

Covered: S (shrunk support-fit) is the headline candidate; D is pooled-isotonic over the
fit domains; lambda selection for S is recomputed from the validation domain only and lands
on the frozen grid; the shrunk arm is the pinned blend of A and raw (differential boundaries
lambda=1 -> A, lambda=0 -> F); cross-fitting agrees with the shipped G3 evaluator's
construction; the pilot screen record is required, re-checked and refused when ineligible or
drifted; modes report/write/check, byte stability, drift refusal, and refusal of a manifest
without the capture stage.
"""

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

import g3_eval  # noqa: E402
import g5_eval  # noqa: E402

sys.path.insert(0, str(ROOT / "calibration"))
try:
    import calibration_tools as cal  # noqa: E402
except Exception:  # pragma: no cover
    cal = None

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


def _write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def _entry(root, section, sid, labels, n_train, n_test, rng, pins_path):
    d = root / "calibration" / "g5" / section / sid
    d.mkdir(parents=True, exist_ok=True)
    corpus_rows, raw_rows = [], []
    idx = 0
    for split, count in (("train", n_train), ("test", n_test)):
        for _ in range(count):
            idx += 1
            rid = f"{sid}-r{idx:04d}"
            gold = labels[idx % 2]
            corpus_rows.append({"id": rid, "state": {"text": "Message: hello"},
                                "message": f"{sid} corpus message {idx}", "labels": labels,
                                "gold": gold, "split": split})
            probs = {lab: 0.1 for lab in labels}
            probs[gold] = 0.8
            correct = bool(rng.random() > 0.3)
            key = gold if correct else labels[(idx + 1) % 2]
            raw_rows.append({"id": rid, "split": split, "gold": gold,
                             "correct": correct,
                             "record": {"key": key, "probabilities": probs}})
    _write_jsonl(d / "corpus.jsonl", corpus_rows)
    _write_jsonl(d / "raw.jsonl", raw_rows)
    (d / "capture.meta.json").write_text(json.dumps({"schema": "fixture"}, indent=2) + "\n",
                                         encoding="utf-8")
    (d / "policy.md").write_text(f"# {sid}\n", encoding="utf-8")
    (d / "split.json").write_text(json.dumps({"per_set_seed": 100 + abs(hash(sid)) % 1000}, indent=2) + "\n",
                                  encoding="utf-8")

    # dedicated pilot subset: 10 rows, 9 correct -> accuracy 0.9, raw Brier 0.1 (all bands OK)
    pilot_rows, pilot_raw = [], []
    for i in range(10):
        rid = f"{sid}-p{i:04d}"
        gold = labels[i % 2]
        pilot_rows.append({"id": rid, "state": {"text": "Message: pilot"},
                           "message": f"{sid} pilot message {i}", "labels": labels,
                           "gold": gold, "split": "test", "set_id": sid})
        probs = {lab: 0.1 for lab in labels}
        probs[gold] = 0.8
        correct = i != 9
        key = gold if correct else labels[(i + 1) % 2]
        pilot_raw.append({"id": rid, "split": "test", "gold": gold, "correct": correct,
                          "record": {"key": key, "probabilities": probs}})
    _write_jsonl(d / "pilot.jsonl", pilot_rows)
    _write_jsonl(d / "pilot.raw.jsonl", pilot_raw)

    def sha(p):
        import hashlib
        return hashlib.sha256(p.read_bytes()).hexdigest()

    pilot_meta = {
        "schema": "umpire-calibration-capture/0.1",
        "corpus": {"path": str((d / "pilot.jsonl").relative_to(root)),
                   "sha256": "sha256:" + sha(d / "pilot.jsonl"), "examples": 10},
        "pin": {"id": "test-pin", "weights_hash": "sha256:weights",
                "prompt_template_sha256": "sha256:template",
                "runner_binary_sha256": "sha256:runner", "gguf_sha256": "sha256:gguf"},
        "seed": 7,
        "capture": {"complete": True, "captured": 10,
                    "host_sha256": "sha256:1e769fcd99223f5a"},
        "hashes": {"raw_sha256": "sha256:" + sha(d / "pilot.raw.jsonl")},
    }
    (d / "pilot.meta.json").write_text(json.dumps(pilot_meta, indent=2) + "\n", encoding="utf-8")
    screen = d / "screen.json"
    run = subprocess.run(
        [sys.executable, str(root / "calibration" / "g5_screen.py"), "write", str(screen),
         "--role", section, "--pilot", str(d / "pilot.jsonl"),
         "--capture", str(d / "pilot.raw.jsonl"), "--meta", str(d / "pilot.meta.json"),
         "--pins", str(pins_path)],
        capture_output=True, text=True)
    if run.returncode != 0:
        raise RuntimeError(f"screen fixture failed: {run.stdout}{run.stderr}")

    entry = {"id": sid, "labels": labels, "population": "synthetic",
             "independence": "blind-single-author", "blind_to_artifact_output": True,
             "authored_by": "author", "reviewed_by": "reviewer",
             "attested_on": "2026-12-14", "authored_on": "2026-12-14"}
    for key, name in (("corpus", "corpus.jsonl"), ("split", "split.json"), ("policy", "policy.md"),
                      ("capture", "capture.meta.json"), ("raw", "raw.jsonl"),
                      ("pilot", "pilot.jsonl"), ("pilot_capture", "pilot.raw.jsonl"),
                      ("pilot_meta", "pilot.meta.json"), ("screen", "screen.json")):
        p = d / name
        entry[key] = {"path": str(p.relative_to(root)), "sha256": g5_eval.sha256_file(p)}
    return entry


def _synthetic_tree(root: pathlib.Path) -> pathlib.Path:
    (root / "spec").mkdir(parents=True, exist_ok=True)
    (root / "calibration" / "g5").mkdir(parents=True, exist_ok=True)
    (root / "harness").mkdir(parents=True, exist_ok=True)
    for name in ("calibration_tools.py", "ledger_tools.py", "g5_eval.py"):
        shutil.copy2(ROOT / "spec" / name, root / "spec" / name)
    shutil.copy2(ROOT / "calibration" / "g5_screen.py", root / "calibration" / "g5_screen.py")
    (root / "harness" / "pins.json").write_text(json.dumps(PINS, indent=2) + "\n", encoding="utf-8")

    artifact = {"method": "isotonic/1", "data_version": "cal-v1:testfixture",
                "isotonic": {"points": [[0.0, 0.5], [1.0, 0.5]]}}
    (root / "calibration" / "umpire-cal-v3.json").write_text(
        json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    pins_path = root / "harness" / "pins.json"
    rng = random.Random(7)
    fit = [_entry(root, "fit", f"fit-{i + 1:02d}", [f"fit{i}a", f"fit{i}b"], 20, 10, rng, pins_path)
           for i in range(4)]
    validation = [_entry(root, "validation", "val-01", ["vala", "valb"], 20, 10, rng, pins_path)]
    test = [_entry(root, "test", f"test-{s + 1:02d}", [f"test{s}a", f"test{s}b"], 20, 10, rng, pins_path)
            for s in range(5)]

    manifest = {
        "schema": "umpire-g5-corpus/0.1", "stage": "capture",
        "k": len(test), "k_fit": len(fit), "k_validation": len(validation),
        "artifact": {"path": "calibration/umpire-cal-v3.json",
                     "sha256": g5_eval.sha256_file(root / "calibration" / "umpire-cal-v3.json")},
        "apply_path": {"path": "spec/calibration_tools.py",
                       "sha256": g5_eval.sha256_file(root / "spec" / "calibration_tools.py")},
        "apply_path_deps": [{"path": "spec/ledger_tools.py",
                             "sha256": g5_eval.sha256_file(root / "spec" / "ledger_tools.py")}],
        "evaluator": {"path": "spec/g5_eval.py",
                      "sha256": g5_eval.sha256_file(root / "spec" / "g5_eval.py")},
        "screen_tool": {"path": "calibration/g5_screen.py",
                        "sha256": g5_eval.sha256_file(root / "calibration" / "g5_screen.py")},
        "fit": fit, "validation": validation, "test": test,
    }
    (root / "calibration" / "g5" / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return root


class TestArmsAndDifferential(unittest.TestCase):
    def test_crossfit_matches_g3_evaluator(self):
        rng = random.Random(3)

        def rows(n):
            out = []
            for i in range(n):
                gold = "a" if i % 2 else "b"
                out.append({"id": f"r{i}", "correct": bool(rng.random() > 0.4),
                            "record": {"probabilities": {gold: 0.8, ("b" if gold == "a" else "a"): 0.2}}})
            return out

        fit_rows, held_rows = rows(25), rows(12)
        a = g5_eval.cross_fitted_confidences(fit_rows, held_rows, seed=99)
        b = g3_eval.cross_fitted_confidences(fit_rows, held_rows, seed=99)
        self.assertEqual(a, b)

    def test_diverse_map_is_pooled_isotonic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _synthetic_tree(pathlib.Path(tmp) / "repo")
            manifest = json.loads((root / "calibration" / "g5" / "manifest.json").read_text())
            got = g5_eval.fit_diverse_map(root, manifest)
            pairs = []
            for entry in manifest["fit"]:
                for row in g5_eval.load_jsonl(root / entry["raw"]["path"]):
                    pairs.append((g5_eval.top_probability(row["record"]),
                                  1.0 if row["correct"] else 0.0))
            self.assertEqual(got, cal.isotonic_fit(pairs))

    def test_lambda_selection_recomputed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _synthetic_tree(pathlib.Path(tmp) / "repo")
            manifest = json.loads((root / "calibration" / "g5" / "manifest.json").read_text())
            points = [[0.0, 0.5], [1.0, 0.5]]
            lam = g5_eval.select_lambda(root, manifest, points)
            self.assertIn(lam, g5_eval.LAMBDA_GRID)
            rows = g5_eval.load_jsonl(root / manifest["validation"][0]["raw"]["path"])
            tops = [g5_eval.top_probability(r["record"]) for r in rows]
            correct = [1.0 if r["correct"] else 0.0 for r in rows]
            scores = [(cal.brier([l * cal.isotonic_apply(points, x) + (1 - l) * x for x in tops], correct), l)
                      for l in g5_eval.LAMBDA_GRID]
            self.assertEqual(lam, min(scores)[1])

    def test_shrunk_boundaries_are_A_at_one_and_F_at_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _synthetic_tree(pathlib.Path(tmp) / "repo")
            manifest = json.loads((root / "calibration" / "g5" / "manifest.json").read_text())
            artifact = json.loads((root / manifest["artifact"]["path"]).read_text())
            points = artifact["isotonic"]["points"]
            d_points = g5_eval.fit_diverse_map(root, manifest)
            s = manifest["test"][0]
            at_one = g5_eval.evaluate_set(root, s, points, d_points, 1.0)
            at_zero = g5_eval.evaluate_set(root, s, points, d_points, 0.0)
            self.assertEqual(at_one["status"], "evaluated")
            self.assertEqual(at_one["shrunk"], at_one["artifact"])
            self.assertEqual(at_zero["status"], "evaluated")
            self.assertEqual(at_zero["shrunk"], at_zero["raw_top_probability"])


class TestModesAndDrift(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="g5-eval-test-"))
        self.tree = _synthetic_tree(self.tmp / "repo")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.tree / "spec" / "g5_eval.py"), *args],
                              capture_output=True, text=True)

    def test_report_is_byte_stable_and_headlines_S(self):
        a, b = self._run("report"), self._run("report")
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        self.assertIn("VERDICT (headline candidate S, primary brier)", a.stdout)

    def test_write_then_check(self):
        verdict = self.tree / "calibration" / "g5" / "verdict.json"
        w = self._run("write", str(verdict))
        self.assertEqual(w.returncode, 0, w.stderr)
        data = json.loads(verdict.read_text())
        self.assertEqual(data["headline_candidate"], "S")
        self.assertIn(data["constants"]["lambda_shrunk"], g5_eval.LAMBDA_GRID)
        self.assertEqual(set(data["candidate_verdicts"]), {"A", "D", "S"})
        self.assertEqual(data["aggregate"], data["aggregates"]["S"])
        c = self._run("check", str(verdict))
        self.assertEqual(c.returncode, 0, c.stderr)
        self.assertIn("reproduce", c.stdout)

    def test_check_reports_drift(self):
        verdict = self.tree / "calibration" / "g5" / "verdict.json"
        self.assertEqual(self._run("write", str(verdict)).returncode, 0)
        data = json.loads(verdict.read_text(encoding="utf-8"))
        data["verdict"] = "PASS" if data["verdict"] != "PASS" else "FAIL"
        verdict.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        c = self._run("check", str(verdict))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)
        self.assertNotIn("Traceback", c.stderr)

    def test_check_reports_set_drift_without_traceback(self):
        verdict = self.tree / "calibration" / "g5" / "verdict.json"
        self.assertEqual(self._run("write", str(verdict)).returncode, 0)
        data = json.loads(verdict.read_text(encoding="utf-8"))
        data["sets"][0]["n_heldout_rows"] += 1
        verdict.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        c = self._run("check", str(verdict))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)
        self.assertIn("set", c.stderr)
        self.assertNotIn("Traceback", c.stderr)

    def test_refuses_when_an_input_hash_drifted(self):
        raw = self.tree / "calibration" / "g5" / "test" / "test-01" / "raw.jsonl"
        raw.write_text(raw.read_text(encoding="utf-8") + '{"id":"x"}\n', encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DRIFT", r.stderr)

    def test_refuses_label_overlap_across_sections(self):
        manifest_path = self.tree / "calibration" / "g5" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["test"][0]["labels"] = manifest["fit"][0]["labels"]
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DISJOINTNESS label", r.stderr)

    def test_refuses_row_collision_across_sections(self):
        fit_corpus = self.tree / "calibration" / "g5" / "fit" / "fit-01" / "corpus.jsonl"
        fit_first = json.loads(fit_corpus.read_text().splitlines()[0])
        test_corpus = self.tree / "calibration" / "g5" / "test" / "test-01" / "corpus.jsonl"
        rows = [json.loads(l) for l in test_corpus.read_text().splitlines()]
        rows[0]["message"] = fit_first["message"]
        _write_jsonl(test_corpus, rows)
        manifest_path = self.tree / "calibration" / "g5" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["test"][0]["corpus"]["sha256"] = g5_eval.sha256_file(test_corpus)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DISJOINTNESS row", r.stderr)

    def test_refuses_a_manifest_without_the_capture_stage(self):
        manifest_path = self.tree / "calibration" / "g5" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for s in manifest["test"]:
            s.pop("capture", None)
            s.pop("raw", None)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("capture", r.stderr)

    def test_refuses_a_manifest_without_the_screen_tool(self):
        manifest_path = self.tree / "calibration" / "g5" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest.pop("screen_tool", None)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("screen tool", r.stderr)

    def _patch_screen(self, mutate):
        manifest_path = self.tree / "calibration" / "g5" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entry = manifest["test"][0]
        screen_path = self.tree / entry["screen"]["path"]
        record = json.loads(screen_path.read_text(encoding="utf-8"))
        mutate(record)
        screen_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        entry["screen"]["sha256"] = g5_eval.sha256_file(screen_path)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def test_refuses_an_ineligible_screen_record(self):
        def mutate(rec):
            rec["eligible"] = False
            rec["reason"] = "ineligible: synthetic test"
        self._patch_screen(mutate)
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("NOT eligible", r.stderr)

    def test_refuses_a_drifted_screen_stat(self):
        def mutate(rec):
            rec["stats"]["accuracy"] = 0.123456
        self._patch_screen(mutate)
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("screen accuracy drifted", r.stderr)


if __name__ == "__main__":
    unittest.main()

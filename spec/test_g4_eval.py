#!/usr/bin/env python3
"""Tests for the G4 evaluator (umpire-side).

Run:
    python3 spec/test_g4_eval.py
    python3 -m unittest discover -s spec -p 'test_g4_eval.py'

Covered: D (diverse-fit) is pooled-isotonic over the fit domains; lambda selection for S is
recomputed from the validation domain only and lands on the frozen grid; the shrunk arm is the
pinned blend of A and raw; cross-fitting agrees with the shipped G3 evaluator's construction
(differential unit test); modes report/write/check, byte stability, drift refusal, and refusal
of a manifest without the capture stage.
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
import g4_eval  # noqa: E402

sys.path.insert(0, str(ROOT / "calibration"))
try:
    import calibration_tools as cal  # noqa: E402
except Exception:  # pragma: no cover
    cal = None


def _entry(root, section, sid, labels, n_train, n_test, rng):
    d = root / "calibration" / "g4" / section / sid
    d.mkdir(parents=True, exist_ok=True)
    corpus_rows, raw_rows = [], []
    idx = 0
    for split, count in (("train", n_train), ("test", n_test)):
        for _ in range(count):
            idx += 1
            rid = f"{sid}-r{idx:04d}"
            gold = labels[idx % 2]
            corpus_rows.append({"id": rid, "state": {"text": "Message: hello"},
                                "message": f"msg {rid}", "labels": labels, "gold": gold, "split": split})
            probs = {lab: 0.2 for lab in labels}
            probs[gold] = 0.8
            raw_rows.append({"id": rid, "split": split, "gold": gold,
                             "correct": bool(rng.random() > 0.3),
                             "record": {"key": gold, "probabilities": probs}})
    (d / "corpus.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in corpus_rows),
                                    encoding="utf-8")
    (d / "raw.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in raw_rows),
                                 encoding="utf-8")
    (d / "capture.meta.json").write_text(json.dumps({"schema": "fixture"}, indent=2) + "\n",
                                         encoding="utf-8")
    (d / "policy.md").write_text(f"# {sid}\n", encoding="utf-8")
    (d / "split.json").write_text(json.dumps({"per_set_seed": 100 + abs(hash(sid)) % 1000}, indent=2) + "\n",
                                  encoding="utf-8")
    entry = {"id": sid, "labels": labels, "population": "synthetic",
             "independence": "blind-single-author", "blind_to_artifact_output": True,
             "authored_by": "author", "reviewed_by": "reviewer",
             "attested_on": "2026-12-13", "authored_on": "2026-12-13"}
    for key, name in (("corpus", "corpus.jsonl"), ("split", "split.json"), ("policy", "policy.md"),
                      ("capture", "capture.meta.json"), ("raw", "raw.jsonl")):
        p = d / name
        entry[key] = {"path": str(p.relative_to(root)), "sha256": g4_eval.sha256_file(p)}
    return entry


def _synthetic_tree(root: pathlib.Path) -> pathlib.Path:
    (root / "spec").mkdir(parents=True, exist_ok=True)
    (root / "calibration" / "g4").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "spec" / "calibration_tools.py", root / "spec" / "calibration_tools.py")
    shutil.copy2(ROOT / "spec" / "ledger_tools.py", root / "spec" / "ledger_tools.py")
    shutil.copy2(ROOT / "spec" / "g4_eval.py", root / "spec" / "g4_eval.py")

    artifact = {"method": "isotonic/1", "data_version": "cal-v1:testfixture",
                "isotonic": {"points": [[0.0, 0.5], [1.0, 0.5]]}}
    (root / "calibration" / "umpire-cal-v3.json").write_text(
        json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    rng = random.Random(7)
    fit = [_entry(root, "fit", "fit-01", ["alpha", "beta"], 20, 10, rng),
           _entry(root, "fit", "fit-02", ["gamma", "delta"], 20, 10, rng)]
    validation = [_entry(root, "validation", "val-01", ["epsilon", "zeta"], 20, 10, rng)]
    test = [_entry(root, "test", f"test-{s + 1:02d}", [f"test{s}a", f"test{s}b"], 20, 10, rng) for s in range(5)]

    manifest = {
        "schema": "umpire-g4-corpus/0.1", "stage": "capture",
        "k": len(test), "k_fit": len(fit), "k_validation": len(validation),
        "artifact": {"path": "calibration/umpire-cal-v3.json",
                     "sha256": g4_eval.sha256_file(root / "calibration" / "umpire-cal-v3.json")},
        "apply_path": {"path": "spec/calibration_tools.py",
                       "sha256": g4_eval.sha256_file(root / "spec" / "calibration_tools.py")},
        "apply_path_deps": [{"path": "spec/ledger_tools.py",
                             "sha256": g4_eval.sha256_file(root / "spec" / "ledger_tools.py")}],
        "evaluator": {"path": "spec/g4_eval.py",
                      "sha256": g4_eval.sha256_file(root / "spec" / "g4_eval.py")},
        "fit": fit, "validation": validation, "test": test,
    }
    (root / "calibration" / "g4" / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return root


class TestArmsAndDifferential(unittest.TestCase):
    def test_crossfit_matches_g3_evaluator(self):
        rng = random.Random(3)
        def rows(n, faulty=False):
            out = []
            for i in range(n):
                gold = "a" if i % 2 else "b"
                out.append({"id": f"r{i}", "correct": bool(rng.random() > 0.4),
                            "record": {"probabilities": {gold: 0.8, ("b" if gold == "a" else "a"): 0.2}}})
            return out
        fit_rows, held_rows = rows(25), rows(12)
        a = g4_eval.cross_fitted_confidences(fit_rows, held_rows, seed=99)
        b = g3_eval.cross_fitted_confidences(fit_rows, held_rows, seed=99)
        self.assertEqual(a, b)

    def test_diverse_map_is_pooled_isotonic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _synthetic_tree(pathlib.Path(tmp) / "repo")
            manifest = json.loads((root / "calibration" / "g4" / "manifest.json").read_text())
            got = g4_eval.fit_diverse_map(root, manifest)
            pairs = []
            for entry in manifest["fit"]:
                for row in g4_eval.load_jsonl(root / entry["raw"]["path"]):
                    pairs.append((g4_eval.top_probability(row["record"]),
                                  1.0 if row["correct"] else 0.0))
            self.assertEqual(got, cal.isotonic_fit(pairs))

    def test_lambda_selection_recomputed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _synthetic_tree(pathlib.Path(tmp) / "repo")
            manifest = json.loads((root / "calibration" / "g4" / "manifest.json").read_text())
            points = [[0.0, 0.5], [1.0, 0.5]]
            lam = g4_eval.select_lambda(root, manifest, points)
            self.assertIn(lam, g4_eval.LAMBDA_GRID)
            # independently recompute the argmin (ties -> smallest lambda)
            rows = g4_eval.load_jsonl(root / manifest["validation"][0]["raw"]["path"])
            tops = [g4_eval.top_probability(r["record"]) for r in rows]
            correct = [1.0 if r["correct"] else 0.0 for r in rows]
            scores = [(cal.brier([l * cal.isotonic_apply(points, x) + (1 - l) * x for x in tops], correct), l)
                      for l in g4_eval.LAMBDA_GRID]
            self.assertEqual(lam, min(scores)[1])


class TestModesAndDrift(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="g4-eval-test-"))
        self.tree = _synthetic_tree(self.tmp / "repo")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.tree / "spec" / "g4_eval.py"), *args],
                              capture_output=True, text=True)

    def test_report_is_byte_stable_and_headlines_D(self):
        a, b = self._run("report"), self._run("report")
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        self.assertIn("VERDICT (headline candidate D, primary brier)", a.stdout)

    def test_write_then_check(self):
        verdict = self.tree / "calibration" / "g4" / "verdict.json"
        w = self._run("write", str(verdict))
        self.assertEqual(w.returncode, 0, w.stderr)
        data = json.loads(verdict.read_text())
        self.assertEqual(data["headline_candidate"], "D")
        self.assertIn(data["constants"]["lambda_shrunk"], g4_eval.LAMBDA_GRID)
        self.assertEqual(set(data["candidate_verdicts"]), {"A", "D", "S"})
        c = self._run("check", str(verdict))
        self.assertEqual(c.returncode, 0, c.stderr)
        self.assertIn("reproduce", c.stdout)

    def test_check_reports_drift(self):
        verdict = self.tree / "calibration" / "g4" / "verdict.json"
        self.assertEqual(self._run("write", str(verdict)).returncode, 0)
        data = json.loads(verdict.read_text(encoding="utf-8"))
        data["verdict"] = "PASS" if data["verdict"] != "PASS" else "FAIL"
        verdict.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        c = self._run("check", str(verdict))
        self.assertEqual(c.returncode, 1)
        self.assertIn("DRIFT", c.stderr)

    def test_refuses_when_an_input_hash_drifted(self):
        raw = self.tree / "calibration" / "g4" / "test" / "test-01" / "raw.jsonl"
        raw.write_text(raw.read_text(encoding="utf-8") + '{"id":"x"}\n', encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DRIFT", r.stderr)

    def test_refuses_label_overlap_across_sections(self):
        manifest_path = self.tree / "calibration" / "g4" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["test"][0]["labels"] = manifest["fit"][0]["labels"]
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DISJOINTNESS label", r.stderr)

    def test_refuses_row_collision_across_sections(self):
        fit_corpus = self.tree / "calibration" / "g4" / "fit" / "fit-01" / "corpus.jsonl"
        fit_first = json.loads(fit_corpus.read_text().splitlines()[0])
        test_corpus = self.tree / "calibration" / "g4" / "test" / "test-01" / "corpus.jsonl"
        rows = [json.loads(l) for l in test_corpus.read_text().splitlines()]
        rows[0]["message"] = fit_first["message"]
        test_corpus.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
        manifest_path = self.tree / "calibration" / "g4" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["test"][0]["corpus"]["sha256"] = g4_eval.sha256_file(test_corpus)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DISJOINTNESS row", r.stderr)

    def test_refuses_a_manifest_without_the_capture_stage(self):
        manifest_path = self.tree / "calibration" / "g4" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for s in manifest["test"]:
            s.pop("capture", None)
            s.pop("raw", None)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        r = self._run("report")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("capture stage", r.stderr)


if __name__ == "__main__":
    unittest.main()

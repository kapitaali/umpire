#!/usr/bin/env python3
"""Tests for the G4 corpus builder finalize (calibration/make_corpus_g4.py)."""

import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import make_corpus_g4 as g4build  # noqa: E402


class FinalizeSectionTests(unittest.TestCase):
    def test_manifest_sections_and_blind_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "spec").mkdir(parents=True)
            for name in ("calibration_tools.py", "ledger_tools.py", "g4_eval.py"):
                (root / "spec" / name).write_text("# pinned\n", encoding="utf-8")
            (root / "calibration").mkdir(parents=True, exist_ok=True)
            (root / "calibration" / "umpire-cal-v3.json").write_text("{}\n", encoding="utf-8")

            def make_entry(section, sid):
                d = root / "calibration" / "g4" / section / sid
                d.mkdir(parents=True)
                spec = {"set_id": sid, "labels": ["a", "b"],
                        "rows": [{"id": "r1", "text": "x", "gold": "a"}],
                        "guide_examples": [{"text": "x", "label": "a"}, {"text": "y", "label": "b"}],
                        "independence": "blind-single-author",
                        "blind_to_artifact_output": True,
                        "authored_by": "author", "reviewed_by": "reviewer",
                        "attested_on": "2026-12-13", "authored_on": "2026-12-13"}
                (d / "authoring.json").write_text(json.dumps(spec), encoding="utf-8")
                for name in ("corpus.jsonl", "split.json", "policy.md"):
                    (d / name).write_text("x\n", encoding="utf-8")

            make_entry("fit", "fit-01")
            make_entry("validation", "val-01")
            make_entry("test", "test-01")

            patched = {
                "ROOT": root,
                "G4": root / "calibration" / "g4",
                "ARTIFACT": root / "calibration" / "umpire-cal-v3.json",
                "APPLY_PATH": root / "spec" / "calibration_tools.py",
                "APPLY_DEPS": [root / "spec" / "ledger_tools.py"],
                "EVALUATOR": root / "spec" / "g4_eval.py",
            }
            saved = {k: getattr(g4build, k) for k in patched}
            try:
                for k, v in patched.items():
                    setattr(g4build, k, v)
                g4build.finalize("freeze", 2200, 450)
            finally:
                for k, v in saved.items():
                    setattr(g4build, k, v)

            manifest = json.loads((root / "calibration" / "g4" / "manifest.json").read_text())
            self.assertEqual(manifest["schema"], "umpire-g4-corpus/0.1")
            self.assertEqual(len(manifest["fit"]), 1)
            self.assertEqual(len(manifest["validation"]), 1)
            self.assertEqual(len(manifest["test"]), 1)
            self.assertIs(manifest["test"][0]["blind_to_artifact_output"], True)
            self.assertEqual(manifest["evaluator"]["path"], "spec/g4_eval.py")


if __name__ == "__main__":
    unittest.main()

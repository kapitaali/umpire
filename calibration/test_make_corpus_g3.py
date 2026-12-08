#!/usr/bin/env python3
"""Tests for the G3 corpus builder (calibration/make_corpus_g3.py), stdlib unittest.

Run:
    python3 -m unittest calibration/test_make_corpus_g3.py -v
"""

import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import make_corpus_g3 as g3build  # noqa: E402


class ManifestEntryTests(unittest.TestCase):
    def _finalize_in_temp_root(self, authoring_overrides):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            g3 = root / "calibration" / "g3"
            set_dir = g3 / "g3-t"
            set_dir.mkdir(parents=True)

            (root / "spec").mkdir()
            for name in ("calibration_tools.py", "ledger_tools.py", "g3_eval.py"):
                (root / "spec" / name).write_text("# pinned\n", encoding="utf-8")
            (root / "calibration" / "umpire-cal-v3.json").write_text("{}\n", encoding="utf-8")

            spec = {
                "set_id": "g3-t",
                "labels": ["a", "b"],
                "rows": [{"id": "r1", "text": "x", "gold": "a"}],
                "guide_text": "Choose a label. Message: ",
                "independence": "blind-second-reviewer",
                "authored_by": "author",
                "reviewed_by": "reviewer",
                "attested_on": "2026-12-08",
                "authored_on": "2026-12-08",
            }
            spec.update(authoring_overrides)
            (set_dir / "authoring.json").write_text(json.dumps(spec), encoding="utf-8")
            for name in ("corpus.jsonl", "split.json", "policy.md"):
                (set_dir / name).write_text("x\n", encoding="utf-8")

            patched = {
                "ROOT": root,
                "G3": g3,
                "ARTIFACT": root / "calibration" / "umpire-cal-v3.json",
                "APPLY_PATH": root / "spec" / "calibration_tools.py",
                "APPLY_DEPS": [root / "spec" / "ledger_tools.py"],
                "EVALUATOR": root / "spec" / "g3_eval.py",
            }
            saved = {k: getattr(g3build, k) for k in patched}
            try:
                for key, value in patched.items():
                    setattr(g3build, key, value)
                g3build.finalize("freeze", 2200, 450)
            finally:
                for key, value in saved.items():
                    setattr(g3build, key, value)

            manifest = json.loads((g3 / "manifest.json").read_text(encoding="utf-8"))
            return manifest["sets"][0]

    def test_manifest_entry_carries_blind_flag_true(self):
        entry = self._finalize_in_temp_root({"blind_to_artifact_output": True})
        self.assertIs(entry["blind_to_artifact_output"], True)
        self.assertEqual(entry["independence"], "blind-second-reviewer")

    def test_manifest_entry_carries_blind_flag_false(self):
        entry = self._finalize_in_temp_root({"blind_to_artifact_output": False})
        self.assertIs(entry["blind_to_artifact_output"], False)

    def test_manifest_entry_blind_flag_absent_is_none(self):
        entry = self._finalize_in_temp_root({})
        self.assertIn("blind_to_artifact_output", entry)
        self.assertIsNone(entry["blind_to_artifact_output"])


if __name__ == "__main__":
    unittest.main()

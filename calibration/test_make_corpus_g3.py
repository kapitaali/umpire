#!/usr/bin/env python3
"""Tests for the G3 corpus builder (calibration/make_corpus_g3.py), stdlib unittest.

Run:
    python3 -m unittest calibration/test_make_corpus_g3.py -v

2026-12-08 (research lane): the three manifest cases below are the other lane's, UNCHANGED, and
still pass against the amended builder. The amendment adds build-time enforcement only — the A4
fields must be filled, a contradictory blind flag is refused, and the decision prompt must name the
set's vocabulary — plus the build-time cases at the end of this file. The freeze step (finalize)
carries whatever the set's authoring.json holds and WARNS about placeholders; it does not refuse,
so nothing here had to change.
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


class BuildRefusalTests(unittest.TestCase):
    """The builder's build-time refusals (load_authoring)."""

    def _build_in_temp_root(self, authoring_overrides, expect_refusal=False, drop_keys=()):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            set_dir = root / "calibration" / "g3" / "g3-t"
            set_dir.mkdir(parents=True)
            spec = {
                "set_id": "g3-t",
                "labels": ["approve", "reject"],
                "rows": [{"id": "r1", "text": "ship it", "gold": "approve"},
                         {"id": "r2", "text": "looks good", "gold": "approve"},
                         {"id": "r3", "text": "lgtm", "gold": "approve"},
                         {"id": "r4", "text": "needs work", "gold": "reject"},
                         {"id": "r5", "text": "reject this", "gold": "reject"},
                         {"id": "r6", "text": "no", "gold": "reject"}],
                "guide_text": "Choose one of: approve, reject. Examples:\nship it -> approve\nneeds work -> reject\nMessage: ",
                "independence": "blind-single-author",
                "blind_to_artifact_output": True,
                "authored_by": "author",
                "reviewed_by": "reviewer",
                "attested_on": "2026-12-08",
                "authored_on": "2026-12-08",
            }
            spec.update(authoring_overrides)
            for key in drop_keys:
                spec.pop(key, None)
            path = set_dir / "authoring.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            patched = {"ROOT": root, "G3": root / "calibration" / "g3", "TEMPLATE": root / "missing.md"}
            saved = {k: getattr(g3build, k) for k in patched}
            try:
                for key, value in patched.items():
                    setattr(g3build, key, value)
                if expect_refusal:
                    with self.assertRaises(SystemExit) as ctx:
                        g3build.build(path, 2.0, 1)
                    return str(ctx.exception)
                g3build.build(path, 2.0, 1)
            finally:
                for key, value in saved.items():
                    setattr(g3build, key, value)
            return (set_dir / "policy.md").read_text(encoding="utf-8")

    def test_guide_must_name_the_vocabulary(self):
        message = self._build_in_temp_root(
            {"guide_text": "Read the message and choose exactly one label. Message: "}, expect_refusal=True)
        self.assertIn("does not name the label", message)

    def test_unfilled_a4_field_is_refused(self):
        message = self._build_in_temp_root({"authored_by": "TBD"}, expect_refusal=True)
        self.assertIn("A4 field", message)

    def test_contradictory_pair_is_refused(self):
        message = self._build_in_temp_root({"blind_to_artifact_output": False}, expect_refusal=True)
        self.assertIn("contradicts", message)

    def test_guide_examples_are_composed_when_guide_text_is_absent(self):
        policy = self._build_in_temp_root({"guide_text": None,
                                           "guide_examples": [{"text": "ship it", "label": "approve"},
                                                              {"text": "needs work", "label": "reject"}]})
        self.assertIn("Independence tag", policy)

    def test_guide_examples_compose_without_a_guide_text_key(self):
        # A spec with guide_examples and NO guide_text key must compose (the key-presence
        # check previously ran before the compose branch and refused it).
        overrides = {"guide_examples": [{"text": "ship it", "label": "approve"},
                                        {"text": "needs work", "label": "reject"}]}
        policy = self._build_in_temp_root(overrides, drop_keys=("guide_text",))
        self.assertIn("Independence tag", policy)

    def test_policy_renders_the_blind_flag(self):
        policy = self._build_in_temp_root({})
        self.assertIn("Blind to the artifact's calibrated output", policy)

    def test_variant_pair_dies(self):
        rows = [{"id": "r1", "text": "ship it.", "gold": "approve"},
                {"id": "r2", "text": "looks good", "gold": "approve"},
                {"id": "r3", "text": "lgtm", "gold": "approve"},
                {"id": "r4", "text": "needs work", "gold": "reject"},
                {"id": "r5", "text": "Ship it!", "gold": "reject"},
                {"id": "r6", "text": "no", "gold": "reject"}]
        message = self._build_in_temp_root({"rows": rows}, expect_refusal=True)
        self.assertIn("near-duplicate", message)

    def test_scaffold_suffix_dies(self):
        rows = [{"id": "r1", "text": "ship it (case 2).", "gold": "approve"},
                {"id": "r2", "text": "looks good", "gold": "approve"},
                {"id": "r3", "text": "lgtm", "gold": "approve"},
                {"id": "r4", "text": "needs work", "gold": "reject"},
                {"id": "r5", "text": "reject this", "gold": "reject"},
                {"id": "r6", "text": "no", "gold": "reject"}]
        message = self._build_in_temp_root({"rows": rows}, expect_refusal=True)
        self.assertIn("scaffold variant suffix", message)

    def test_genuine_distinct_rows_pass(self):
        policy = self._build_in_temp_root({})
        self.assertIn("Independence tag", policy)

    def test_below_floor_dies(self):
        # The default fixture (3 rows/label, min_heldout=1) builds; with the real floor of 100 it dies.
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            set_dir = root / "calibration" / "g3" / "g3-t"
            set_dir.mkdir(parents=True)
            spec = {
                "set_id": "g3-t", "labels": ["approve", "reject"],
                "rows": [{"id": "r1", "text": "ship it", "gold": "approve"},
                         {"id": "r2", "text": "looks good", "gold": "approve"},
                         {"id": "r3", "text": "lgtm", "gold": "approve"},
                         {"id": "r4", "text": "needs work", "gold": "reject"},
                         {"id": "r5", "text": "reject this", "gold": "reject"},
                         {"id": "r6", "text": "no", "gold": "reject"}],
                "guide_text": "Choose one of: approve, reject. Message: ",
                "independence": "blind-single-author", "blind_to_artifact_output": True,
                "authored_by": "author", "reviewed_by": "reviewer",
                "attested_on": "2026-12-08", "authored_on": "2026-12-08",
            }
            path = set_dir / "authoring.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                g3build.build(path, 2.0, 100)
            self.assertIn("held-out", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

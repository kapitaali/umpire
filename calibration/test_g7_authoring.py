#!/usr/bin/env python3
"""Tests for the G7 candidate authoring generator (calibration/g7_authoring.py)."""

import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import g7_authoring as authoring  # noqa: E402


def _norm(text):
    n = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    n = re.sub(r"\s+", " ", n).strip()
    return re.sub(r"\s*case \d+\s*$", "", n).strip()


class TestAuthoring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cands = authoring.build_all()
        cls.sections = {d["id"]: d["section"] for d in authoring.DOMAINS}
        cls.domains = {d["id"]: d for d in authoring.DOMAINS}

    def test_pool_matches_g7_initial_roster_pool(self):
        by_section = {}
        for spec in self.cands:
            by_section.setdefault(self.sections[spec["set_id"]], []).append(spec)
        self.assertEqual(len(by_section["test"]), 14)
        self.assertEqual(len(by_section["fit"]), 9)
        self.assertEqual(len(by_section["validation"]), 6)
        self.assertEqual(len(self.cands), 29)

    def test_exact_corpus_and_pilot_row_counts(self):
        expected_corpus = {"test": 864, "fit": 432, "validation": 432}
        expected_per_label = {"test": 288, "fit": 144, "validation": 144}
        for spec in self.cands:
            section = self.sections[spec["set_id"]]
            self.assertEqual(len(spec["labels"]), 3, spec["set_id"])
            self.assertEqual(len(spec["rows"]), expected_corpus[section], spec["set_id"])
            self.assertEqual(len(spec["pilot_rows"]), 60, spec["set_id"])
            for lab in spec["labels"]:
                self.assertEqual(
                    sum(1 for r in spec["rows"] if r["gold"] == lab),
                    expected_per_label[section], (spec["set_id"], lab))
                self.assertEqual(
                    sum(1 for r in spec["pilot_rows"] if r["gold"] == lab), 20,
                    (spec["set_id"], lab))

    def test_q1_pairwise_distinct_first_characters(self):
        for spec in self.cands:
            initials = [lab[0] for lab in spec["labels"]]
            self.assertEqual(len(set(initials)), 3, spec["set_id"])
            self.assertIn("Q1", " ".join(spec["known_limitations"]))

    def test_labels_and_rows_are_globally_disjoint(self):
        labels, texts = {}, {}
        for spec in self.cands:
            for lab in spec["labels"]:
                self.assertNotIn(lab, labels,
                                 f"{lab} in {labels.get(lab)} and {spec['set_id']}")
                self.assertNotIn(lab, authoring.SUPPORT_LABELS)
                labels[lab] = spec["set_id"]
            for row in spec["rows"] + spec["pilot_rows"]:
                n = _norm(row["text"])
                self.assertNotIn(n, texts,
                                 f"{spec['set_id']} {row['id']} collides with {texts.get(n)}")
                texts[n] = f"{spec['set_id']} {row['id']}"
        self.assertEqual(len(labels), 3 * len(self.cands))

    def test_pilot_rows_are_disjoint_from_corpus_rows(self):
        for spec in self.cands:
            corpus = {_norm(r["text"]) for r in spec["rows"]}
            pilot = {_norm(r["text"]) for r in spec["pilot_rows"]}
            self.assertFalse(corpus & pilot, spec["set_id"])

    def test_rows_are_single_line_ascii_with_ids(self):
        for spec in self.cands:
            ids = set()
            for row in spec["rows"] + spec["pilot_rows"]:
                self.assertTrue(row["text"].isascii())
                self.assertNotIn("\n", row["text"])
                self.assertNotIn(row["id"], ids, spec["set_id"])
                ids.add(row["id"])
                self.assertIn(row["gold"], spec["labels"])

    def test_guide_examples_cover_every_label(self):
        for spec in self.cands:
            seen = {ex["label"] for ex in spec["guide_examples"]}
            self.assertEqual(seen, set(spec["labels"]), spec["set_id"])
            for lab in spec["labels"]:
                self.assertGreaterEqual(
                    sum(1 for ex in spec["guide_examples"] if ex["label"] == lab), 1)

    def test_fit_and_validation_pools_span_g7_regimes(self):
        fit_modes = {d["difficulty"] for d in authoring.DOMAINS
                     if d["section"] == "fit"}
        val_modes = {d["difficulty"] for d in authoring.DOMAINS
                     if d["section"] == "validation"}
        for needed in ("easy", "clear", "moderate", "hard"):
            self.assertIn(needed, fit_modes)
        self.assertIn("clear", val_modes)
        self.assertTrue(any(m.startswith("mixed4") or m.startswith("mixed3")
                            for m in val_modes))
        self.assertTrue(any(m.startswith("mixed_hedged") for m in val_modes))

    def test_single_author_ceiling_and_a4_fields_declared(self):
        for spec in self.cands:
            self.assertEqual(spec["independence"], "blind-single-author")
            self.assertIs(spec["blind_to_artifact_output"], True)
            self.assertEqual(spec["authored_by"], "kapitaali <teppo@kapitaali.com>")
            self.assertIn("no second reviewer", spec["reviewed_by"])
            self.assertTrue(spec["attested_on"])
            self.assertTrue(spec["authored_on"])
            self.assertTrue(spec["policy_text"])
            self.assertTrue(spec["population"])
            self.assertTrue(spec["known_limitations"])

    def test_fresh_replacements_are_new_and_globally_disjoint(self):
        replacements = authoring.build_replacements()
        self.assertGreaterEqual(len(replacements), 7)
        initial = authoring.build_all()
        all_specs = initial + replacements
        labels, texts, ids, indices = {}, {}, set(), set()
        for spec in all_specs:
            self.assertNotIn(spec["set_id"], ids)
            ids.add(spec["set_id"])
            self.assertNotIn(spec["set_index"], indices)
            indices.add(spec["set_index"])
            for lab in spec["labels"]:
                self.assertNotIn(lab, labels,
                                 f"{lab} in {labels.get(lab)} and {spec['set_id']}")
                self.assertNotIn(lab, authoring.SUPPORT_LABELS)
                labels[lab] = spec["set_id"]
            for row in spec["rows"] + spec["pilot_rows"]:
                n = _norm(row["text"])
                self.assertNotIn(n, texts,
                                 f"{spec['set_id']} {row['id']} collides with {texts.get(n)}")
                texts[n] = f"{spec['set_id']} {row['id']}"
        for spec in replacements:
            self.assertTrue(spec["set_id"].startswith(("fit-", "val-", "test-")))
            self.assertEqual(spec["independence"], "blind-single-author")
            self.assertIs(spec["blind_to_artifact_output"], True)
            self.assertTrue(spec["authored_by"])
            self.assertTrue(spec["reviewed_by"])
            self.assertTrue(spec["attested_on"])
            self.assertTrue(spec["authored_on"])
            self.assertEqual(len(spec["labels"]), 3)
            self.assertEqual(len({x[0] for x in spec["labels"]}), 3)

    def test_fresh_replacements_include_target_difficulty_profiles(self):
        modes = {d["difficulty"] for d in authoring.REPLACEMENT_DOMAINS}
        for needed in ("mixed4_sparse11", "mixed4_sparse10", "mixed4_mid5",
                       "mixed3_hard", "mixed_hedged_dense", "hard_rank2_all",
                       "hedged_mixed_mid", "indirect_mixed_mid"):
            self.assertIn(needed, modes)

    def test_rank_restricted_mixed_profile_mixes_only_lowest_priority(self):
        spec = next(s for s in authoring.build_replacements()
                    if s["set_id"] == "fit-15")
        priority = ["file", "loan", "scan"]
        rank2 = priority[-1]
        for row in spec["pilot_rows"]:
            mixed = ", although the same " in row["text"]
            if row["gold"] == rank2:
                self.assertTrue(mixed, row["id"])
            else:
                self.assertFalse(mixed, row["id"])

    def test_build_candidate_rejects_shared_initial_or_wrong_arity(self):
        base = dict(authoring.DOMAINS[0])
        bad_initial = dict(base, labels=["book", "buy", "cancel"],
                           priority=["book", "buy", "cancel"], cues={"book": ["a"] * 6,
                                                                    "buy": ["b"] * 6,
                                                                    "cancel": ["c"] * 6})
        with self.assertRaises(SystemExit) as ctx:
            authoring.build_candidate(bad_initial)
        self.assertIn("Q1 Option A", str(ctx.exception))
        two = dict(base, labels=["alpha", "beta"],
                   priority=["alpha", "beta"],
                   cues={"alpha": ["a"] * 6, "beta": ["b"] * 6})
        with self.assertRaises(SystemExit) as ctx:
            authoring.build_candidate(two)
        self.assertIn("exactly 3", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

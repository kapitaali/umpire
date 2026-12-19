#!/usr/bin/env python3
"""Tests for the G6 candidate authoring generator (calibration/g6_authoring.py)."""

import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import g6_authoring as authoring  # noqa: E402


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

    def test_pool_overfills_the_roster(self):
        by_section = {}
        for spec in self.cands:
            by_section.setdefault(self.sections[spec["set_id"]], []).append(spec)
        self.assertGreaterEqual(len(by_section["test"]), 10)
        self.assertGreaterEqual(len(by_section["fit"]), 5)
        self.assertGreaterEqual(len(by_section["validation"]), 3)

    def test_each_candidate_has_432_corpus_and_60_pilot_rows(self):
        for spec in self.cands:
            self.assertEqual(len(spec["rows"]), 432, spec["set_id"])
            self.assertEqual(len(spec["pilot_rows"]), 60, spec["set_id"])
            self.assertEqual(len(spec["labels"]), 3, spec["set_id"])
            for lab in spec["labels"]:
                self.assertEqual(sum(1 for r in spec["rows"] if r["gold"] == lab), 144)
                self.assertEqual(sum(1 for r in spec["pilot_rows"] if r["gold"] == lab), 20)

    def test_q1_pairwise_distinct_first_characters(self):
        for spec in self.cands:
            initials = [lab[0] for lab in spec["labels"]]
            self.assertEqual(len(set(initials)), 3, spec["set_id"])

    def test_labels_and_rows_are_globally_disjoint(self):
        labels, texts = {}, {}
        for spec in self.cands:
            for lab in spec["labels"]:
                self.assertNotIn(lab, labels, f"{lab} in {labels.get(lab)} and {spec['set_id']}")
                self.assertNotIn(lab, authoring.SUPPORT_LABELS)
                labels[lab] = spec["set_id"]
            for row in spec["rows"] + spec["pilot_rows"]:
                n = _norm(row["text"])
                self.assertNotIn(n, texts, f"{spec['set_id']} {row['id']} collides with {texts.get(n)}")
                texts[n] = f"{spec['set_id']} {row['id']}"
        self.assertEqual(len(labels), 3 * len(self.cands))

    def test_pilot_rows_are_disjoint_from_corpus_rows(self):
        for spec in self.cands:
            corpus = {_norm(r["text"]) for r in spec["rows"]}
            pilot = {_norm(r["text"]) for r in spec["pilot_rows"]}
            self.assertFalse(corpus & pilot, spec["set_id"])

    def test_guide_examples_cover_every_label(self):
        for spec in self.cands:
            seen = {ex["label"] for ex in spec["guide_examples"]}
            self.assertEqual(seen, set(spec["labels"]), spec["set_id"])

    def test_fit_and_test_pools_span_difficulty_regimes(self):
        difficulties = {}
        for d in authoring.DOMAINS:
            difficulties.setdefault(d["section"], set()).add(d["difficulty"])
        self.assertGreaterEqual(len(difficulties["fit"]), 2)
        self.assertGreaterEqual(len(difficulties["test"]), 2)

    def test_validation_pool_covers_q2_regimes(self):
        validation = [d for d in authoring.DOMAINS if d["section"] == "validation"]
        modes = {d["difficulty"] for d in validation}
        self.assertIn("confident", modes)
        self.assertTrue(any(m.startswith("mixed") for m in modes))
        self.assertGreaterEqual(sum(1 for m in modes if m.startswith("mixed")), 2)


if __name__ == "__main__":
    unittest.main()

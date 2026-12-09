# G3 corpus roster and selection rule (A1 + A3)

Status: **RATIFIED AND FROZEN (owner, 2026-12-08).** The values below are the owner-supplied defaults
(`ROSTER-DEFAULTS-PROPOSED.md`, 2026-12-08), ratified by the owner on 2026-12-08. Nothing here is
corpus content: no rows, labels or messages are proposed. This file is frozen **before the first
decode** (A1) and is stored with the corpus manifest. Roster is **add-only**: a set may be added,
never replaced; a replacement is a new set id and the absence of the replaced set is reported
(prereg §6.3).

Defaults below are the ratified Q2 plan's defaults (D1–D10) applied where the plan already decides;
fields the plan leaves to the owner carry the proposed values.

## 1. Roster (K = 5)

| set id | population | label vocabulary | diversity rationale | status |
|---|---|---|---|---|
| `g3-01` | synthetic code-review comments | `approve`, `request_changes`, `comment` | code-review register | ratified |
| `g3-02` | synthetic issue-tracker entries | `defect`, `feature`, `inquiry` | tracker register | ratified |
| `g3-03` | synthetic internal documents | `policy`, `procedure`, `reference` | formal-document register | ratified |
| `g3-04` | real de-identified product reviews if available, else synthetic+tagged | `reply`, `escalate`, `no_action` | review register | amended 2026-12-09 |
| `g3-05` | synthetic operations alerts | `critical`, `high`, `low` | terse-alert register | ratified |

- Set ids `g3-01`…`g3-05` are provisional placeholders; rename before the freeze if preferred
  (ids are the roster identity, so rename before any build).
- K = 5 is ratified (Q3); held-out floor ≥ 100 rows per set (≥ K × 100 in total).
- Each vocabulary must be **disjoint by label name** from the fit corpus's four labels
  (`billing`, `other`, `sales`, `technical`, `calibration/corpus-v2.jsonl`), 2–5 labels, and rows
  disjoint from every other set and from the fit corpus by id and content hash (D4).
- Diversity requirement (D4): the five sets should differ in population and vocabulary; avoid
  trivial renames of one another.
- Arithmetic at 3 labels × 144 rows = 432 rows/set (288 fit + 144 held-out; 48 held-out per label,
  total 144 ≥ 100 floor) fits D5 and the builder.
- Rationale (proposed): five distinct domains/registers with disjoint 3-label vocabularies, all
  disjoint from the fit corpus. Research basis: Shankar arXiv:2107.04649 (held-out sets must be
  genuinely different environments), GPQA arXiv:2311.12022 (written policy + qualified reviewers),
  crowdsourcing protocol arXiv:2021.acl-long.98, construction fairness arXiv:2022.dadc-1.8,
  documentation arXiv:2411.00266.

## 2. Selection rule (A3)

Written before any set is authored; no set may be chosen because of how the artifact behaved on
similar data (prereg §3.2.2).

1. **Populations** are chosen for diversity across the K sets and for relevance to the sender
   decision the artifact makes: code review, issue tracker, internal documents, product reviews,
   operations alerts (§1), ratified 2026-12-08.
2. **Vocabularies** are chosen to be decision-relevant, 2–5 labels, distinct per set, and disjoint
   from the fit corpus's label names: the 3-label vocabularies in §1, ratified 2026-12-08.
3. **Exclusion:** no set was authored, edited or selected after looking at the artifact's calibrated
   output on it. If any candidate set was dropped, the reason is recorded here (none recorded).
4. **Add-only:** the roster may only grow; a later addition is a new set id and is reported as such.

## 3. Per-set defaults (ratified unless the owner overrides)

- Author/review (D1 default): owner authors; a second person who did not run the evaluation reviews.
  Developer-lane authoring is an option only under O1's three conditions (lane clearance,
  evaluation independence, single-author ceiling).
- Independence tag: `blind-single-author` until a second reviewer exists; then
  `blind-second-reviewer`. `external-import` only for imported sets.
- Size (D5): 432 rows per set (288 fit + 144 held-out), K = 5 → 2,160 decisions. Size-up only if an
  O2 pre-freeze condition is written here before authoring and the Q4 cap is re-set (never in-run).
- Budget (Q4): 450 decisions per set, 2,200 per run; measured 10.8–12.6 s/decision; $0, CPU-only.
- Attestation (A4): `authored_by`, `reviewed_by`, `blind_to_artifact_output`, independence tag and
  `attested_on` go in each `authoring.json` and the manifest. These are provenance, **not**
  attestation (checksum ≠ attestation); the single-author claim ceiling stays attached.
- Capture/decode/spend: **not authorized by this roster**; separate owner authorization required
  after the freeze.

## 3.1 Amendment record (owner, append-only)

| date | set | change | reason |
|---|---|---|---|
| 2026-12-09 | `g3-04` | vocabulary `positive`, `negative`, `mixed` → `reply`, `escalate`, `no_action` | decision relevance (A3): routing actions, not sentiment labelling; not artifact behaviour. No set was authored or captured under the old vocabulary. |

The amendment changes only the vocabulary of a set that was never authored, built or captured; the
population, the K = 5 roster and every other set are unchanged.

## 4. Freeze record

- [x] Roster confirmed by owner on: 2026-12-08
- [x] Selection rule confirmed by owner on: 2026-12-08
- [x] Frozen before first decode: 2026-12-08 (precedes every `capture.meta.json`; none exists yet)
- [ ] Manifest: `calibration/g3/manifest.json` (stage `freeze`) + `calibration/g3/checksums.sha256`
      — written by `make_corpus_g3.py finalize --stage freeze` once the sets are built

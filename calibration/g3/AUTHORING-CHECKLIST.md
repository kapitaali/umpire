# G3 per-set authoring checklist (no corpus content)

Operational checklist for authoring one G3 held-out label set with
`calibration/make_corpus_g3.py`. It records no rows, labels or real messages. It is grounded in the
ratified prereg `design/W9-G3-PREREG.md`, the Q2 plan `design/W9-G3-CORPUS-PLAN-20261204.md`
(D1–D10, amendments A1–A4, O1–O2 as recorded in `ctxvm/reports/RR-G3D19-DECISIONSET-20261203.md`),
and the builder's own validation code (`calibration/make_corpus_g3.py`) as committed at `07e9273`.

**Boundary:** authoring is human work. No capture, decode, model call or spend happens in this
checklist; those remain separately owner-authorized. Never look at the artifact's calibrated output
on a set while authoring, editing or selecting it (prereg §3.2.2).

## 0. Before authoring anything

- [ ] `python3 spec/test_g3_eval.py` → 18 tests OK (including the pinned-manifest drift abort).
- [ ] Confirm `calibration/umpire-cal-v3.json`, `spec/calibration_tools.py`,
      `spec/ledger_tools.py`, `spec/g3_eval.py` exist (the builder pins their hashes at finalize).
- [ ] Confirm the evaluator readings recorded 2026-12-07 (`RR-G3-READINGS-CONFIRMED-20261207.md`,
      ratification §7): cross-fit = mean of the 5 leave-one-fold-out maps per held-out row;
      exclusions = attempted/decoded/excluded with `unexpected_rows` reported separately,
      denominator = held-out rows only, >2 % → INCONCLUSIVE.

## 1. Roster and selection rule (A1 + A3) — corpus level, before any set

- [ ] Decide K set ids, each set's population and label vocabulary, and the diversity rationale.
- [ ] Write the **selection rule** (which populations/vocabularies and why; no set chosen because of
      how the artifact behaved on similar data) and store it with the corpus manifest material.
- [ ] Roster is **add-only**: a set may be added, never replaced; a replacement is a new set id and
      the absence of the replaced set is reported (prereg §6.3).
- [ ] All of this is frozen **before the first decode** (A1), at the same pre-decode step as D9's
      freeze gate.

## 2. Per set: policy first, independent of any model output

- [ ] Copy `calibration/g3/POLICY-TEMPLATE.md` shape into your own notes and write the gold-label
      policy **before** writing rows:
  - explicit ask beats mentioned context; every tie-break written now, not chosen later;
  - rows the policy does not settle are **excluded and counted**, never relabelled after seeing
    model behaviour.
- [ ] Fill the **A2 population-and-limitations block**:
  - population (real de-identified / synthetic, and how it was sampled);
  - label vocabulary and why it was chosen;
  - known limitations (single domain, single author, label ambiguity, class imbalance, scopes not
    represented);
  - construction choices that affect fairness (separate from authorship).
- [ ] Keep the vocabulary **2–5 labels**, distinct, and distinct from the fit corpus's four labels.

## 3. Per set: rows

- [ ] Author rows by hand. Each row: `id`, `text`, `gold` (`gold` must be one of the set's labels).
- [ ] Text rules enforced by the builder: non-empty, stripped, **single line**, **ASCII only**,
      unique per set; ids unique per set. Rows must be disjoint from every other set and from
      `calibration/corpus-v2.jsonl` (id and content hash, D4).
- [ ] At least **2 rows per label** (the split needs it). For a 2:1 fit:held-out split the held-out
      part is `len(label)//3` per label, and the **total held-out must be ≥ 100** (Q3 floor) or the
      builder refuses the set.
- [ ] Target size: **432 rows per set** (288 fit + 144 held-out, D5) unless an **O2 pre-freeze
      condition** was written before authoring, frozen in the manifest, and the Q4 cap was re-set.
- [ ] Flag noisy/disagreeing labels in the limitations block; never silently absorb them.

## 4. Per set: `authoring.json`

Required keys: `set_id`, `labels`, `rows`, `guide_text` (must end with `Message: `).

Recommended/used keys: `set_index` (drives the per-set seed = root seed 20261023 + index),
`policy_text`, `population`, `population_note`, `known_limitations` (list), `authored_by`,
`reviewed_by`, `attested_on`, `authored_on`, `independence`
(`blind-single-author` / `blind-second-reviewer` / `external-import`).

- [ ] A4 fields filled: named author, reviewer, blind flag, independence tag, attestation date.
      These make independence **visible, not verified** (checksum ≠ attestation); the single-author
      claim ceiling stays attached.
- [ ] If a developer lane authors (O1 approved as option): lane clearance on record, the authoring
      lane does **not** run the G3 evaluation, and the single-author tag applies if applicable.

## 5. Build + freeze (before the first decode)

```sh
cd /home/theb/Documents/umpire
python3 calibration/make_corpus_g3.py build --set calibration/g3/<set_id>/authoring.json
# repeat per set, then:
python3 calibration/make_corpus_g3.py finalize --stage freeze
sha256sum -c calibration/g3/checksums.sha256
```

- [ ] Build wrote `corpus.jsonl`, `split.json`, `policy.md`, `checksums.sha256` per set.
- [ ] Freeze-stage manifest lists every set with its k, hashes of corpus/split/policy, artifact,
      apply path (+ deps) and evaluator hashes, and the Q4 budget (450/set, 2200/run).
- [ ] After the freeze, no edit to any set file: an edit is a **new set id**.
- [ ] Review `policy.md`: the rendered text is the frozen policy (template + your fields).

## 6. Capture + score (separately owner-authorized)

```sh
# capture per set (see calibration/capture.py), then:
python3 calibration/make_corpus_g3.py finalize --stage capture
python3 spec/g3_eval.py report|write|check ...
```

- [ ] Capture runs only after the freeze and with the owner's cap (Q4) and pinned server.
- [ ] Each set's `capture.meta.json` + `raw.jsonl` are hashed into the capture-stage manifest.
- [ ] Report per set plus aggregate; INCONCLUSIVE is never PASS; every set is reported.

## 7. Stop rules

- A set that would exceed the per-set cap stops and is reported not run; it counts against the
  corpus (prereg §4.3). Exceeding the run cap stops the run and reports the corpus incomplete.
- Resume granularity is one set: commit each set's decisions, manifest and checksums before the
  next set starts.
- Any cap/threshold/margin/size change after capture starts is a **deviation** (prereg §7) unless it
  comes as a new dated amendment card.

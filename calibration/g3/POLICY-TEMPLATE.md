# Set policy — {set_id}

> This file is the per-set policy of a G3 held-out label set. It is rendered by
> `calibration/make_corpus_g3.py build` from the set's `authoring.json`; the human fills the
> authoring file, the tool writes this file, and the set is frozen with it (card section 3.2.6).
> Nothing here may be edited after the freeze: an edit is a new set id.

## 1. Label vocabulary

{labels}

## 2. Gold-label policy

{policy_text}

- Gold is decided by this policy alone, **before any model output is seen** (card 3.2.2).
- An explicit ask beats mentioned context; a policy tie-break is written here, not chosen later.
- Rows whose label the policy does not settle are **excluded and counted**, never relabelled after
  seeing model behaviour.

## 3. Population and known limitations

- Population: **{population}**
- {population_note}
- Known limitations:
{limitations}

## 4. Authorship and independence

- Authored by: {authored_by}
- Reviewed by: {reviewed_by}
- Independence tag: `{independence}`
- Blind to the artifact's calibrated output: `{blind_to_artifact_output}`
- Attested on: {attested_on}

The authoring and the review are by people who **did not run the evaluation**, and the set was
authored, edited and selected **blind** to the artifact's calibrated output (card 3.2.2). If no second
person exists, the tag is `blind-single-author` and the result may only be reported as *"five new label
sets authored by one party, blind to the artifact's output"* — not as independent validation.

These fields are **provenance, not attestation** (A4): a checksum records what was written, not that
the claim is true. The blind flag and the independence tag are copied into the corpus manifest, so a
referee can see them next to the hashes they describe.

## 5. Construction record (written by the builder)

- Rows: {counts} (fit `train` / held-out `test`)
- Per-label split: {per_label}
- Root seed: {root_seed}; per-set seed: {per_set_seed}; fit:held-out ratio: {fit_ratio}
- The set is **disjoint** from every other set and from the fit corpus (`calibration/corpus-v2.jsonl`),
  by row id and content hash (D4, gate 2 of the ratified Q2 plan).

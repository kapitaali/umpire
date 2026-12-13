# Set policy — test-06

> This file is the per-set policy of a G3 held-out label set. It is rendered by
> `calibration/make_corpus_g3.py build` from the set's `authoring.json`; the human fills the
> authoring file, the tool writes this file, and the set is frozen with it (card section 3.2.6).
> Nothing here may be edited after the freeze: an edit is a new set id.

## 1. Label vocabulary

`acknowledge`, `investigate`, `dismiss`

## 2. Gold-label policy

acknowledge = a reply/acknowledgement suffices (thanks, praise, minor question). investigate = a fault/damage/missing item must be checked. dismiss = no response needed (praise with no ask, spam). Priority: investigate > acknowledge > dismiss; anger alone is acknowledge unless a fault/safety issue exists.

- Gold is decided by this policy alone, **before any model output is seen** (card 3.2.2).
- An explicit ask beats mentioned context; a policy tie-break is written here, not chosen later.
- Rows whose label the policy does not settle are **excluded and counted**, never relabelled after
  seeing model behaviour.

## 3. Population and known limitations

- Population: **synthetic product reviews (G4 roster)**
- synthetic product reviews (G4 roster), agent-assisted authored under owner authorization (tagged synthetic; single-author ceiling)
- Known limitations:
- synthetic population (tagged)
- single domain/register per set
- 3-label vocabulary (uniform arity; the arity effect is untested)
- no power claim: power is unmeasurable until the corpus exists
- single-author claim ceiling unless a second reviewer is recorded (A4 provenance is visible, not verified)
- agent-assisted authored rows under owner authorization (declared in README)

## 4. Authorship and independence

- Authored by: kapitaali <teppo@kapitaali.com>
- Reviewed by: none (no second reviewer; blind-single-author)
- Independence tag: `blind-single-author`
- Blind to the artifact's calibrated output: `True`
- Attested on: 2026-12-13

The authoring and the review are by people who **did not run the evaluation**, and the set was
authored, edited and selected **blind** to the artifact's calibrated output (card 3.2.2). If no second
person exists, the tag is `blind-single-author` and the result may only be reported as *"five new label
sets authored by one party, blind to the artifact's output"* — not as independent validation.

These fields are **provenance, not attestation** (A4): a checksum records what was written, not that
the claim is true. The blind flag and the independence tag are copied into the corpus manifest, so a
referee can see them next to the hashes they describe.

## 5. Construction record (written by the builder)

- Rows: {"test": 144, "train": 288} (fit `train` / held-out `test`)
- Per-label split: {"acknowledge": {"test": 48, "train": 96}, "dismiss": {"test": 48, "train": 96}, "investigate": {"test": 48, "train": 96}}
- Root seed: 20261023; per-set seed: 20261033; fit:held-out ratio: 2.0
- The set is **disjoint** from every other set and from the fit corpus (`calibration/corpus-v2.jsonl`),
  by row id and content hash (D4, gate 2 of the ratified Q2 plan).

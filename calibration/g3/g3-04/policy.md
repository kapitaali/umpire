# Set policy — g3-04

> This file is the per-set policy of a G3 held-out label set. It is rendered by
> `calibration/make_corpus_g3.py build` from the set's `authoring.json`; the human fills the
> authoring file, the tool writes this file, and the set is frozen with it (card section 3.2.6).
> Nothing here may be edited after the freeze: an edit is a new set id.

## 1. Label vocabulary

`reply`, `escalate`, `no_action`

## 2. Gold-label policy

DRAFT (owner to review). Decide the front-line action the review requires.
- `reply`: a direct answer or acknowledgement from the front line is enough.
- `escalate`: the issue needs a higher authority (legal, safety, refund beyond limit, repeated failure, an explicit escalation).
- `no_action`: no response is needed.
Priority when several apply: `escalate` > `reply` > `no_action`.
Unsolicited or irrelevant spam is `no_action`. Targeted abuse, threats or safety issues are `escalate`. Anger alone does not imply `reply`: if the review needs an acknowledgement or resolution, `reply`; if no response is required and no safety/authority issue exists, `no_action`.

Cross-cutting rules (all sets):
- Exactly one label per row. Apply the tie-breaks; if the row stays ambiguous, exclude it and record it with its reason rather than force-fitting.
- Authoring exclusions are recorded in a separate list with reasons. They are NOT the prereg §4.2 capture exclusions (attempted corpus rows vs decoded capture rows): they are not part of that denominator and do not consume the 2% allowance.
- Boundary examples (one positive and one negative per label, plus the key tie-breaks) are written in the worksheet before the pilot. They improve consistency but do not prove that two authors would label identically.
- If a second reviewer exists, double-label a small pre-declared pilot and record disagreements before full authoring; otherwise the single-author claim ceiling stays attached.
- No post-freeze re-labelling: a label is resolved before the freeze, or the row is excluded and counted.

- Gold is decided by this policy alone, **before any model output is seen** (card 3.2.2).
- An explicit ask beats mentioned context; a policy tie-break is written here, not chosen later.
- Rows whose label the policy does not settle are **excluded and counted**, never relabelled after
  seeing model behaviour.

## 3. Population and known limitations

- Population: **real de-identified product reviews if available, else synthetic+tagged**
- synthetic product reviews, agent-assisted authored under owner authorization (tagged synthetic; no real de-identified source was available)
- Known limitations:
- synthetic population (tagged)
- single domain/register per set
- 3-label vocabulary (uniform arity across the roster; the arity effect is untested)
- no power claim: power is unmeasurable until the corpus exists
- single-author claim ceiling unless a second reviewer is recorded (A4 provenance is visible, not verified)
- class balance is a function of the authored rows (recorded after authoring)

## 4. Authorship and independence

- Authored by: kapitaali <teppo@kapitaali.com>
- Reviewed by: none (no second reviewer; blind-single-author)
- Independence tag: `blind-single-author`
- Blind to the artifact's calibrated output: `True`
- Attested on: 2026-12-10

The authoring and the review are by people who **did not run the evaluation**, and the set was
authored, edited and selected **blind** to the artifact's calibrated output (card 3.2.2). If no second
person exists, the tag is `blind-single-author` and the result may only be reported as *"five new label
sets authored by one party, blind to the artifact's output"* — not as independent validation.

These fields are **provenance, not attestation** (A4): a checksum records what was written, not that
the claim is true. The blind flag and the independence tag are copied into the corpus manifest, so a
referee can see them next to the hashes they describe.

## 5. Construction record (written by the builder)

- Rows: {"test": 144, "train": 288} (fit `train` / held-out `test`)
- Per-label split: {"escalate": {"test": 48, "train": 96}, "no_action": {"test": 48, "train": 96}, "reply": {"test": 48, "train": 96}}
- Root seed: 20261023; per-set seed: 20261026; fit:held-out ratio: 2.0
- The set is **disjoint** from every other set and from the fit corpus (`calibration/corpus-v2.jsonl`),
  by row id and content hash (D4, gate 2 of the ratified Q2 plan).

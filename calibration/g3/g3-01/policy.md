# Set policy — g3-01

> This file is the per-set policy of a G3 held-out label set. It is rendered by
> `calibration/make_corpus_g3.py build` from the set's `authoring.json`; the human fills the
> authoring file, the tool writes this file, and the set is frozen with it (card section 3.2.6).
> Nothing here may be edited after the freeze: an edit is a new set id.

## 1. Label vocabulary

`approve`, `request_changes`, `comment`

## 2. Gold-label policy

DRAFT (owner to review). Decide the primary action the reviewer is taking on the change.
- `approve`: explicitly accepts the change (e.g. LGTM, approved, ship it).
- `request_changes`: asks for a fix, blocker or rework before merge.
- `comment`: a question, observation or non-blocking suggestion that neither approves nor blocks.
Priority when several apply: `request_changes` > `approve` > `comment`.
A blocking ask is explicit (must, fix, required, before merge); a non-blocking nit is `comment`. Empty or semantically unclear comments are excluded. If emoji-only rows are included, their meaning is defined here before authoring (e.g. thumbs-up = approve; a request-changes emoji = request_changes).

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

- Population: **synthetic code-review comments**
- synthetic code-review comments, agent-assisted authored under owner authorization (tagged synthetic; single-author ceiling)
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
- Per-label split: {"approve": {"test": 48, "train": 96}, "comment": {"test": 48, "train": 96}, "request_changes": {"test": 48, "train": 96}}
- Root seed: 20261023; per-set seed: 20261023; fit:held-out ratio: 2.0
- The set is **disjoint** from every other set and from the fit corpus (`calibration/corpus-v2.jsonl`),
  by row id and content hash (D4, gate 2 of the ratified Q2 plan).

# W9-G5 — shrunk-map calibration transfer on screened sets: preregistration

**Status: RATIFIED design and decision rule (owner, 2026-12-14). No capture, decode, model call
or spend is authorized by this card.**
Date frozen: **2026-12-14** (after G4's result, `reports/RR-W9G4-20261214.md`, umpire `bb01ff9`).
Repo/lane: **umpire** (`design/` is the pre-registration home per umpire `AGENTS.md` §3).

Ratification closes the **design/governance** gate only. Execution gates remain, all before the
first test-corpus decode: (1) pilot screen tooling and the headline-switched evaluator exist,
are tested and hash-pinned (§3.5); (2) pilot screening fills the roster (§3.2); (3) corpora are
built and frozen (§3.4); (4) a separate owner capture authorization sets decision caps (§7).
G3 and G4 cards, corpora and verdicts are frozen and are never edited or re-run under this card.
Any change to a threshold, margin, metric, exclusion, screen rule, set floor, λ rule, arm
definition or decision cap after this date is a **deviation** unless recorded as a new dated
amendment card before it takes effect on data already captured/screened.

## 0. Authority and what this card is

- Predecessors: G3 (support-fit transfer, verdict FAIL) and G4 (diverse-fit headline FAIL;
  shrunk arm S beat D on the hard sets, validation-selected λ = **0.0** i.e. identity/raw).
- This card is a **designed follow-up, not an independent confirmation**: its headline choice
  (S over D) and its eligibility screens are learned from G3/G4 outcomes and declared as such.
  A PASS here supports only the screened-regime claim in §2/§10.
- umpire `AGENTS.md` law 4 (pre-register before running) and law 5 (a negative result is a result).
- Research basis (problem-side, as in G4): calibration decays under shift (Houlsby et al.,
  arXiv:2106.07998); confidence varies on unseen distributions (Shankar et al., arXiv:2107.03315).
  Calibration methods remain UNVERIFIED in the research DB; no threshold here relies on them.

### 0.1 Diagnosis carried forward (measured in G3/G4)

- G4 failure modes, each targeted by a rule below: test-06 degenerate (accuracy 0.4884,
  near-chance routing); test-08 saturated ceiling (accuracy 1.0000, Tᵢ Brier 0.0000);
  fit/val domains perfectly separable (accuracy 1.0000) poisoning D's pooled isotonic fit
  into a step function; raw confidences often near-optimal (S with λ=0 beat D on hard sets).
- Accuracy is identical across arms everywhere (monotone maps) — again, only confidence
  quality is measured. Larger n shrinks variance only; it cannot fix point-delta bias.

## 1. Question (one falsifiable statement)

On a **screened** roster of held-out label sets (§3.2 — neither near-chance nor saturated on a
pre-freeze pilot), does the support-fit map **shrunk toward identity** (arm S, λ pinned on a
non-saturated validation domain before any test decode) transfer *equivalently* to those sets
under the same ratified equivalence rule that failed in G3/G4 (margin 0.02 absolute per metric,
+0.04 anti-masking guard, per-set primary, INCONCLUSIVE ≠ PASS)?

If the pinned λ is 0, arm S *is* the raw map, and any PASS is a claim about raw-confidence
transfer — reported in those words (§6). This card does not claim otherwise.

## 2. Scope of any positive claim (screened regime)

Every G5 corpus (fit, validation, test) is eligibility-screened (§3.2). A PASS therefore
supports only: *“on synthetic screened sets in the accuracy/Brier bands of §3.2, authored by
one party, the pinned shrunk map transferred equivalently.”* It says nothing about unscreened
degenerate or saturated sets, real domains, or other vocabularies. The word “screened” (or the
bands) must appear wherever the result is stated.

## 3. Arms and procedure

Per test set *i*, from one pinned capture per corpus row (fit part never scored):

| arm | definition |
|---|---|
| F (raw) | model's raw top probability, unchanged |
| A (reference) | current support-fit artifact (`calibration/umpire-cal-v3.json`) via `isotonic_apply` — descriptive only |
| **S (PRIMARY candidate, headline)** | `λ·A(top) + (1−λ)·top`, λ ∈ {0, 0.1, …, 1.0} Brier-argmin on the validation domain only (ties → smallest λ), frozen before test decode |
| D (secondary) | pooled isotonic/1 fit over all diverse-fit capture rows — reported beside the headline, can never produce it |
| T_i (ceiling) | within-set cross-fitted map (5 leave-one-fold-out fits on the fit part, mean per held-out row; 2026-12-07 reading) |

Headline verdict = **S on the primary metric (Brier)**. D/A/F verdicts and deltas are reported
beside it; disagreements are flagged, never absorbed. (In G4 the roles were reversed; the swap
is the outcome-informed design choice declared in §0.)

### 3.1 Frozen inputs (same pin family as G3/G4)

Artifact of record (arm A), `spec/calibration_tools.py` apply path (+ `ledger_tools.py` dep),
pinned runner/GGUF/server (`harness/pins.json` `qwen3-1.7b`), seed 7, host pin
`sha256:1e769fcd99223f5a` re-confirmed for the serving machine pre-run, bootstrap n=2000
seed=42, ECE 10 bins, log-loss clip 1e-6. Pilot captures (§3.2) use the same pin/server and
their hashes are recorded in the screen record; a pin-hash change at any capture aborts that
capture (DRIFT), resume allowed only under the identical hash.

### 3.2 Pilot screen (pre-freeze eligibility — the G5 addition)

Screening happens **before** corpus freeze, on dedicated pilot rows, and is the only permitted
pre-freeze decode. Protocol, frozen here:

- Each candidate corpus (fit domain, validation domain, test set) is authored with a **pilot
  subset of 60 rows disjoint from its final corpus rows** (distinct ids and normalised texts;
  pilot rows never enter any corpus, fit, validation or test).
- The pilot subset is captured once under the pinned server. From that capture alone, using
  **raw (F) statistics only** — mean accuracy and raw Brier of the top probability — eligibility is:
  - test set: accuracy ∈ [0.55, 0.98] **and** raw Brier ∈ [0.02, 0.30];
  - fit domain: accuracy ∈ (0.80, 0.98);
  - validation domain: accuracy ∈ (0.70, 0.98).
  (All G5 vocabularies are 3 labels, so the bands are well-defined; screened-out candidates are
  recorded with their stats and reason, and are never edited and re-piloted into eligibility —
  a replacement candidate is authored fresh. No arm delta (A/D/S/Tᵢ) may be computed or
  consulted during screening.)
- Candidate pools must overfill the roster (≥10 test candidates for 8 slots, ≥5 fit candidates
  for ≥4 slots, ≥2 validation candidates for 1 slot) so screening drops do not force
  extra-roster improvisation. The eligible roster + selection rule are then frozen add-only
  (A1/A3 pattern); dropped candidates are listed in the screen record, never silently omitted.
- Pilot decisions count toward the experiment budget (§7). Pilot raw files + screen record are
  hashed into the manifest material; they are not scored.

### 3.3 Corpora and disjointness (carried from G4, machine-checked)

- Test roster **K=8** sets; ≥4 fit domains; exactly 1 validation domain. Each: 3-label
  vocabulary (uniform arity recorded as a limitation), pairwise disjoint label names across
  *all* fit/validation/test entries and from the support corpus's four labels; rows
  normalised-unique across sections (builder + evaluator guards, `b753ad6` pattern).
- Size per corpus: 432 rows target (288 fit + 144 held-out at 2:1 for test sets; fit/validation
  corpora likewise ≥306 buildable, 432 target), held-out ≥100 floor per test set.
- Fit domains must span differing accuracy-at-confidence regimes (per the G4 §0.1 diagnosis:
  including moderate-confidence regimes), not merely differing vocabularies; the bands in §3.2
  are the check, regime diversity is the design requirement, recorded in each fit domain's
  population/limitations note.
- Written gold policies first (blind to any model/artifact output on candidate rows), A2
  population-and-limitations per set, A4 provenance fields (visible, not verified),
  near-duplicate-guarded import, deterministic recorded-seed splits — G3/G4 machinery unchanged.

### 3.4 Corpus freeze (gate, before first test-corpus decode)

Per-corpus build, then corpus-level freeze manifest pinning every set file, the artifact, apply
path (+deps), the §3.5 evaluator and screen tool, pilot screen record, and the budget caps once
set (§7). `sha256sum -c` all OK; idempotent re-freeze; drift probe on a copy. Post-freeze
edits = new set id. Pilot decodes (§3.2) precede freeze by design and touch no corpus rows.

### 3.5 Evaluator and screen tool (gate, before authoring counts as frozen)

- `spec/g5_eval.py`: G4 evaluator generalised with headline candidate **S** (D secondary, A
  descriptive); λ recomputed in-evaluator from the pinned validation capture; D recomputed from
  pinned fit captures; same contract (modes `report|write|check`, offline, stdlib + apply path,
  byte-stable, fixed constants, drift refusal, disjointness re-check at load).
- `calibration/g5_screen.py`: computes the §3.2 F-only pilot statistics from a pilot capture and
  emits/verifies the eligibility record; refuses on pin/hash drift; never reads arm deltas.
- Both are tested in CI (incl. a differential check that S at λ=1 equals A and at λ=0 equals F,
  and that headline selection is S) and hash-pinned in the manifest before any corpus decode
  beyond pilots. G3/G4 evaluators and verdicts are untouched.

## 4. Metrics and denominators (unchanged)

Primary Brier, co-primary log-loss, secondary ECE (10 bins). Held-out rows carry every number;
fit-part rows never scored by a map that saw them (cross-fit Tᵢ; A/D/S/F global or raw).
Exclusions per the §4.2 reading (attempted/decoded/excluded + `unexpected_rows`; >2% excluded →
INCONCLUSIVE, not evaluated). Authoring exclusions and pilot-screen drops are separate recorded
categories and never enter the §4.2 denominator.

## 5. Comparisons

For candidate X ∈ {S (primary), D (secondary)}: Δ_X = X − Tᵢ per set (transfer penalty;
aggregate cluster bootstrap supporting only), plus Δ vs raw reported for every arm. “Beats raw”
alone is not a PASS.

## 6. Decision rule (unchanged from ratified G3 §6.1 / G4)

Per metric for arm X: **PASS** iff ≥5 sets evaluated and all reported, aggregate CI upper
≤ +0.02, no set ΔvsTᵢ point > +0.04, no set Δvs-raw CI upper > +0.02. **FAIL** iff aggregate
CI lower > +0.02 or any set Δvs-raw CI lower > +0.02. Otherwise **INCONCLUSIVE** (never PASS).
Headline = S's Brier verdict. If λ = 0 was pinned, the headline PASS (if any) is reported as a
raw-transfer result (§1). Margins: 0.02 absolute per metric (ECE P5-inherited; Brier/log-loss
proposals carried from G3); +0.04 anti-masking guard, not multiplicity control; bootstrap
n=2000 seed=42, unit = set, supporting only.

## 7. Stop, deviation and budget gates

- Per-corpus capture stop at its cap → corpus reported not-run/counts against the experiment;
  resume granularity = one corpus, artifacts committed before the next. §4.2 exclusions apply
  per test set at scoring.
- **Budget gate (owner, before first pilot decode):** capture authorization sets per-corpus and
  whole-experiment decision caps counting pilots + fit + validation + test captures.
  Planning estimate at the G3/G4 measured ~7–11 s/decision: pilots ≥17 candidates × 60 ≈ 1,020
  + corpora 13 × 432 = 5,616 → ≈6,600 decisions ≈ 13–20 h, $0 CPU-only. Post-start cap changes
  are deviations.
- Threshold/screen/arm deviations after freeze require a new dated amendment card recorded
  before taking effect on already-captured/screened data; evidence-base changes abort and re-freeze.

## 8. What this cannot show

Transfer to unscreened (degenerate/saturated) or real-domain sets; anything about within-domain
calibration superiority; model quality. A PASS is a screened-regime claim (§2) and, at λ=0, a
raw-transfer claim (§1) — both wordings mandatory wherever the result is stated.

## 9. Receipts (private paths only)

- Corpora: `calibration/g5/fit/<domain_id>/`, `calibration/g5/validation/<domain_id>/`,
  `calibration/g5/test/<set_id>/`, pilot captures + screen record under `calibration/g5/pilot/`;
  manifest `calibration/g5/manifest.json`.
- Verdict JSON: `calibration/g5/verdict.json`. Result report: `reports/RR-W9G5-<date>.md`.
- Gates: `bash tools/run-ci.sh` → ALL GATES GREEN (incl. g5 evaluator + screen suites and verdict check).

## 10. Claim ceiling

No cost, cost-saving, paging-quality, model-quality, safety, availability, redaction or
model-determinism claim. Page-table derivation determinism only where stated elsewhere.
Synthetic agent-assisted single-author ceiling (if applicable) declared per set; A4 provenance
visible, not verified (checksum ≠ attestation). `never_observed` remains right-censored.
A negative result is publishable.

## 11. Non-goals (preregistered)

More rows of the same kinds to fix a bias; editing a screened-out candidate into eligibility;
dropping sets post hoc; widening margins; tuning λ/D on test captures; re-running G3/G4;
pooling the near-domain stratum (G4 formula, descriptive only) into a headline claim.

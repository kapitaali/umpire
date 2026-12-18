# W9-G6 — repaired-attribution calibration transfer: preregistration (PROPOSED)

**Status: PROPOSED draft for owner ratification. No capture, decode, model call or spend is
authorized by this card. Q1–Q3 below are recommendations, not ratified decisions; the card
becomes a preregistration of record only when the owner resolves them and records the
ratification date beside this header.**
Draft date: **2026-12-18**. Repo/lane: **umpire** (`design/` is the pre-registration home per
umpire `AGENTS.md` §3).

Predecessors are frozen: G3 (`design/W9-G3-PREREG.md`, verdict FAIL), G4
(`design/W9-G4-PREREG.md`, verdict FAIL) and G5 (`design/W9-G5-PREREG.md`, verdict FAIL).
**G5 stays FAIL** under its ratified rule (`reports/RR-W9G5-20261216.md`, umpire `aba629b`); no
G3/G4/G5 corpus, verdict or report is re-scored, re-read as a pass, or re-run under this card.
This is a designed follow-up informed by the post-verdict diagnostic
(`calibration/g5/G5-DIAGNOSTIC-20261216.md`, script + output in the same directory), not an
independent confirmation.

Ratification closes the **design/governance** gate only. Execution gates remain, all before the
first G6 test-corpus decode: (1) the G6 screen, roster and evaluator exist, are tested and
hash-pinned (§3.5); (2) pilot screening fills the roster (§3.2); (3) corpora are built and frozen
(§3.4); (4) a separate owner capture authorization sets decision caps (§7). Any change to a
threshold, margin, metric, exclusion, screen rule, set floor, λ rule, arm definition or decision
cap after ratification is a **deviation** unless recorded as a new dated amendment card before it
takes effect on data already captured or screened.

## 0. Authority and what this card is

- G5's headline arm S failed on the per-set Δ-vs-raw guard for exactly the two test sets whose
  vocabularies contain two labels sharing a first character: `test-04` (`major`/`minor`) and
  `test-06` (`change`/`compensate`). Under the pinned harness the first-character choice-point
  mass is split evenly across same-initial labels (`harness/umpire.py:harvest_probs`; the M1
  limitation documented in `harness/gbnf.py`), so accurate rows appear as `top≈0.5` and the
  support-fit isotonic map's step `x∈[0.4364,0.5347) → 0.1667` pushes their confidence to 0.17.
  The two sets are 73.9% (115/144 key-colliding rows) and 96.6% (87/144) accurate; artifact
  Brier is 0.4412 vs raw 0.2042 and 0.4246 vs raw 0.1901. The other six G5 test sets are
  collision-free and sit near Tᵢ (+0.0005..+0.0276 Brier).
- The same signature explains the largest guard breaches in the frozen predecessors: G3
  `g3-03` (`policy`/`procedure`, artifact Δvs Tᵢ +0.4485) and G4 `test-04`
  (`respond_today`/`respond_later`, headline D Δvs Tᵢ +0.0543) and `test-08`
  (`book_flight`/`book_hotel`, D Δvs Tᵢ +0.2400).
- G5's single validation domain `val-02` (`fund`/`amend`/`refuse`) is collision-free: its 432
  captured rows contain 0 at top≈0.5 and 0 first-char collisions, and 4/60 pilot rows are below
  raw top 0.95. Thus λ=1.0 was selected there; two fit domains
  (`fit-08` `power-on`/`power-off`, `fit-09` `revise-paper`/`reject-paper`) carried the
  collision regime, and the diverse-fit map D learned 0.5→0.934. The regime existed in fit and
  test data but not in validation. An exploratory λ grid still fails at every λ on the G5
  corpus, and dropping the two collision sets post hoc gives INCONCLUSIVE, not PASS; G6 cannot
  be a quick re-run of G5 with two sets removed.
- This card therefore makes exactly three changes to the G5 design: the Q1 attribution repair,
  the Q2 validation-roster requirement (≥2 domains spanning confidence regimes), and the Q3
  λ-selection rule across that roster. Everything else is carried unchanged.

## 1. Question (one falsifiable statement)

On a **screened** roster of held-out label sets (§3.2), with the first-character attribution
limitation repaired by the Q1 choice and with λ pinned across a validation roster that spans
confidence regimes (§3.3, Q2/Q3), does the support-fit map **shrunk toward identity** (arm S,
primary headline) transfer *equivalently* to those sets under the same ratified equivalence rule
that failed in G3/G4/G5 (margin 0.02 absolute per metric, +0.04 anti-masking guard, per-set
primary, INCONCLUSIVE ≠ PASS)?

If the pinned λ is 0, arm S *is* the raw map, and any PASS is a claim about raw-confidence
transfer — reported in those words (§6). This card does not claim otherwise.

## 2. Scope of any positive claim (screened regime)

Every G6 corpus (fit, validation, test) is eligibility-screened (§3.2). A PASS therefore
supports only: *“on synthetic screened sets in the accuracy/Brier bands of §3.2, authored by one
party, with the Q1 repair applied and λ pinned over the §3.3 validation roster, the pinned
shrunk map transferred equivalently.”* It says nothing about unscreened degenerate or saturated
sets, real domains, other vocabularies, or shared-initial vocabularies if Option A is ratified.
The word “screened” (or the bands) and the Q1 choice must appear wherever the result is stated.

## 3. Arms and procedure

Per test set *i*, from one pinned capture per corpus row (fit part never scored):

| arm | definition |
|---|---|
| F (raw) | model's raw top probability, unchanged |
| A (reference) | current support-fit artifact (`calibration/umpire-cal-v3.json`) via `isotonic_apply` — descriptive only |
| **S (PRIMARY candidate, headline)** | `λ·A(top) + (1−λ)·top`, λ ∈ {0, 0.1, …, 1.0} selected on the §3.3 validation roster by the Q3 rule; frozen before test decode |
| D (secondary) | pooled isotonic/1 fit over all diverse-fit capture rows — reported beside the headline, can never produce it |
| T_i (ceiling) | within-set cross-fitted map (5 leave-one-fold-out fits on the fit part, mean per held-out row; 2026-12-07 confirmed reading) |

Headline verdict = **S on the primary metric (Brier)**. D/A/F verdicts and deltas are reported
beside it; disagreements are flagged, never absorbed.

### 3.1 Frozen inputs (same pin family as G3/G4/G5)

Artifact of record (arm A), `spec/calibration_tools.py` apply path (+ `ledger_tools.py` dep),
pinned runner/GGUF/server (`harness/pins.json` `qwen3-1.7b`), seed 7, host/platform/python
recorded per capture in `capture.meta.json`, bootstrap n=2000 seed=42, ECE 10 equal-width bins,
log-loss clip 1e-6. Pilot captures use the same pin/server and their hashes are recorded in the
screen record; a pin-hash change at any capture aborts that capture (DRIFT), and resume is
allowed only under the identical hash. `cal-v1` (`cal-v1:057a5a35a9d4ec71`) and the apply path
stay byte-identical under Option A; Option B is a separate infrastructure card and must not be
smuggled into G6 (Q1).

### 3.2 Pilot screen (pre-freeze eligibility)

Screening happens **before** corpus freeze, on dedicated pilot rows, and is the only permitted
pre-freeze decode. Protocol, frozen here:

- Each candidate corpus (fit domain, validation domain, test set) is authored with a **pilot
  subset of 60 rows disjoint from its final corpus rows** (distinct ids and normalised texts;
  pilot rows never enter any corpus, fit, validation or test).
- The pilot subset is captured once under the pinned server. From that capture alone, using
  **raw (F) statistics only** — mean accuracy and raw Brier of the top probability — eligibility
  is:
  - test set: accuracy ∈ [0.55, 0.98] **and** raw Brier ∈ [0.02, 0.30];
  - fit domain: accuracy ∈ (0.80, 0.98);
  - validation domain: accuracy ∈ (0.70, 0.98).
  (All G6 vocabularies are 3 labels, so the bands are well-defined; screened-out candidates are
  recorded with their stats and reason, and are never edited and re-piloted into eligibility —
  a replacement candidate is authored fresh. No arm delta (A/D/S/Tᵢ) may be computed or
  consulted during screening.)
- **Q1 eligibility (proposed Option A):** every candidate vocabulary must have
  **pairwise-distinct first characters**. A shared-initial vocabulary is ineligible and recorded
  as such; the M1 limitation remains documented for other users. Under Option B (full-label
  likelihood, separate infrastructure card) the shared-initial restriction is lifted, and at
  least one validation domain must then exercise the repaired shared-initial statistic.
- **Q2 validation regime tags (proposed):** on the same F-only pilot capture, count pilot rows
  with raw top probability < 0.95. At least one **confident** validation domain must have at
  most **6/60** such rows; at least one **mixed/low-confidence** validation domain must have at
  least **15/60**. Both must remain inside the unchanged validation accuracy band. The tag is
  descriptive for the screen record and does not change eligibility or the decision rule; it is
  computed from the same pilot capture the screen already reads, so the no-arm-delta rule is
  unchanged.
- **Validation roster selection (proposed):** among eligible validation candidates, select the
  lowest-id `confident` candidate and the lowest-id `mixed` candidate first (ensuring regime
  coverage); if slots remain, fill in ascending id. Every unselected candidate is recorded under
  dropped with its F-only stats and reason.
- Candidate pools must overfill the roster (≥10 test candidates for 8 slots, ≥5 fit candidates
  for ≥4 slots, ≥3 validation candidates for 2 slots) so screening drops do not force
  extra-roster improvisation. The eligible roster + selection rule are frozen add-only (A1/A3
  pattern); dropped candidates are listed in the screen record, never silently omitted.
- Pilot decisions count toward the experiment budget (§7). Pilot raw files + screen record are
  hashed into the manifest material; they are not scored. The 60-row regime counts are pilot
  noise; overfill, recorded stats and recorded drops are the mitigation.

### 3.3 Corpora and disjointness (carried from G5, with Q2/Q3 changes)

- Test roster **K=8** sets; ≥4 fit domains; **≥2 validation domains** (G6 change; G5 used
  exactly 1). Each corpus: 3-label vocabulary (uniform arity recorded as a limitation),
  pairwise-disjoint label names across *all* fit/validation/test entries and from the support
  corpus's four labels; under Option A also pairwise-distinct first characters; rows
  normalised-unique across sections (builder + evaluator guards, `b753ad6` pattern).
- Validation domains must span confidence regimes per the Q2 tags and be pairwise disjoint in
  vocabulary, rows and population from fit/test and from each other. Iterate validation domains
  in manifest id order wherever the rule needs an order.
- Size per corpus: 432 rows target (288 fit + 144 held-out at 2:1 for test sets; fit/validation
  corpora likewise ≥306 buildable, 432 target), held-out ≥100 floor per test set.
- Fit domains must span differing accuracy-at-confidence regimes (per the G4 §0.1 diagnosis:
  including moderate-confidence regimes), not merely differing vocabularies; the bands in §3.2
  are the check, regime diversity is the design requirement, recorded in each fit domain's
  population/limitations note.
- Written gold policies first (blind to any model/artifact output on candidate rows), A2
  population-and-limitations per set, A4 provenance fields (visible, not verified),
  near-duplicate-guarded import, deterministic recorded-seed splits — G3/G4/G5 machinery
  unchanged.

### 3.4 Corpus freeze (gate, before first test-corpus decode)

Per-corpus build, then corpus-level freeze manifest pinning every set file, the artifact, apply
path (+deps), the §3.5 evaluator and screen tool, pilot screen record, the Q2 regime tags and the
budget caps once set (§7). `sha256sum -c` all OK; idempotent re-freeze; drift probe on a copy.
Post-freeze edits = new set id. Pilot decodes (§3.2) precede freeze by design and touch no
corpus rows.

### 3.5 Evaluator and screen tool (gate, before authoring counts as frozen)

- `spec/g6_eval.py`: G5 evaluator generalised to select λ over the **validation roster** per Q3
  (not a single domain); headline candidate **S** (D secondary, A descriptive); D recomputed
  from pinned fit captures; same contract (modes `report|write|check`, offline, stdlib + apply
  path, byte-stable, fixed constants, drift refusal, disjointness re-check at load). The
  per-domain Brier curves and the selected λ are written into the verdict and report.
- `calibration/g6_screen.py`: computes the §3.2 F-only pilot statistics and Q1/Q2 eligibility
  tags from a pilot capture and emits/verifies the screen record; refuses on pin/hash drift;
  never reads arm deltas.
- Both are tested in CI (including S at λ=1 equals A and at λ=0 equals F, headline selection is
  S, Q1 initial screening, Q2 integer-count boundaries, and the Q3 minimax tie/order rules) and
  hash-pinned in the manifest before any corpus decode beyond pilots. G3/G4/G5 evaluators,
  corpora and verdicts are untouched.

## 4. Metrics and denominators (unchanged)

Primary Brier, co-primary log-loss, secondary ECE (10 bins). Held-out rows carry every number;
fit-part rows never scored by a map that saw them (cross-fit Tᵢ; A/D/S/F global or raw).
Exclusions per the §4.2 reading (attempted/decoded/excluded + `unexpected_rows`; >2% excluded →
INCONCLUSIVE, not evaluated). Authoring exclusions and pilot-screen drops are separate recorded
categories and never enter the §4.2 denominator.

## 5. Comparisons and Q3 λ selection

For candidate X ∈ {S (primary), D (secondary)}: Δ_X = X − Tᵢ per set (transfer penalty;
aggregate cluster bootstrap supporting only), plus Δ vs raw reported for every arm. “Beats raw”
alone is not a PASS.

**Q3 (proposed): minimax over the validation roster.** λ = argmin over {0, 0.1, …, 1.0} of the
maximum over validation domains of that domain's Brier at λ. Ties → smallest λ; tie tolerance
**1e-12** (the G5 `select_lambda` constant: only a strict improvement above 1e-12 moves the
choice, so the smallest λ wins exact ties). Iterate the λ grid ascending and the validation
domains in manifest id order so the choice is deterministic and the evaluator stays byte-stable.
Report every per-domain Brier curve beside the headline aggregate. With domains at different
Brier levels the higher-Brier domain dominates the maximum; that worst-case robustness is the
intended property of minimax. Equal-weight mean of per-domain Brier is the simpler, less extreme
alternative; the owner must pick one at ratification. The S formula and grid are unchanged.

## 6. Decision rule (unchanged from ratified G3 §6.1 / G4 / G5)

Per metric for arm X: **PASS** iff ≥5 sets evaluated and all reported, aggregate CI upper
≤ +0.02, no set ΔvsTᵢ point > +0.04, no set Δvs-raw CI upper > +0.02. **FAIL** iff aggregate
CI lower > +0.02 or any set Δvs-raw CI lower > +0.02. Otherwise **INCONCLUSIVE** (never PASS).
Headline = S's Brier verdict. If λ = 0 was pinned, the headline PASS (if any) is reported as a
raw-transfer result (§1). Margins: 0.02 absolute per metric; +0.04 anti-masking guard, not
multiplicity control; bootstrap n=2000 seed=42, unit = set, supporting only.

## 7. Stop, deviation and budget gates

- Per-corpus capture stop at its cap → corpus reported not-run/counts against the experiment;
  resume granularity = one corpus, artifacts committed before the next. §4.2 exclusions apply
  per test set at scoring.
- **Budget gate (owner, before first pilot decode):** capture authorization sets per-corpus and
  whole-experiment decision caps counting pilots + fit + validation + test captures. Minimum
  planning estimate at the G3/G4/G5 measured ~7–11 s/decision: pilots ≥18 candidates × 60 =
  1,080 + corpora 14 × 432 = 6,048 → ≈7,128 decisions ≈14–22 h, $0 CPU-only. This is an estimate,
  not an authorization; post-start cap changes are deviations.
- Threshold/screen/arm deviations after freeze require a new dated amendment card recorded
  before taking effect on already-captured/screened data; evidence-base changes abort and
  re-freeze.

## 8. What this cannot show

Transfer to unscreened (degenerate/saturated) or real-domain sets; anything about within-domain
calibration superiority; model quality. Under Option A, shared-initial vocabularies are outside
the claim entirely. A PASS is a screened-regime claim (§2) and, at λ=0, a raw-transfer claim
(§1) — both wordings mandatory wherever the result is stated.

## 9. Receipts (private paths only)

- Corpora: `calibration/g6/fit/<domain_id>/`, `calibration/g6/validation/<domain_id>/`,
  `calibration/g6/test/<set_id>/`, pilot captures + screen record under `calibration/g6/pilot/`;
  manifest `calibration/g6/manifest.json`.
- Verdict JSON: `calibration/g6/verdict.json`. Result report: `reports/RR-W9G6-<date>.md`.
- Gates: `bash tools/run-ci.sh` → ALL GATES GREEN (incl. g6 evaluator + screen suites and
  verdict check).

## 10. Claim ceiling

No cost, cost-saving, paging-quality, model-quality, safety, availability, redaction or
model-determinism claim. Page-table derivation determinism only where stated elsewhere.
Synthetic agent-assisted single-author ceiling (if applicable) declared per set; A4 provenance
visible, not verified (checksum ≠ attestation). `never_observed` remains right-censored.
A negative result is publishable.

## 11. Non-goals (preregistered)

No re-scoring/re-running G3–G5; no “G5 was actually PASS”; no post-hoc dropping of collision sets
from G5; no margin change; no tuning λ/D on test captures; no widening of the claim beyond the
screened regime; no publication authorization.

## 12. Owner decisions required before ratification

| id | decision | proposed | status |
|---|---|---|---|
| Q1 | attribution repair | **Option A** — screen pairwise-distinct label initials pre-freeze; Option B (`harvest_probs` full-label likelihood) is a separate infrastructure card and, if chosen, must also require a shared-initial validation domain | open (recommended A) |
| Q2 | validation regime tags | integer counts on the 60-row pilot: confident ≤6/60, mixed ≥15/60, both inside the unchanged accuracy band; ≥3 validation candidates for 2 slots; F-only, no arm deltas | proposed; owner adopted the integer form in the 2026-12-17 outline review, card ratification still required |
| Q3 | λ over the validation roster | minimax (maximum per-domain Brier), ties → smallest λ, tolerance 1e-12, manifest-id order, per-domain curves reported; equal-weight mean is the alternative | open (recommended minimax) |
| Q4 | run timing | run G6 now or consolidate the three-way negative result first (D17/paper timing is the owner's) | open |

Until Q1–Q3 are ratified and the status header is changed, this file is a **draft**, not a
preregistration of record. No G6 corpus, pilot, capture, decode or spend may start from it.

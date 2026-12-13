# W9-G4 — vocabulary-robust calibration transfer: preregistration

**Status: RATIFIED design and decision rule (owner, 2026-12-13). No capture, decode, model call
or spend is authorized by this card.**
Date frozen: **2026-12-13** (after G3's result, `reports/RR-W9G3-20261211.md`, umpire `a52a01c`).
Repo/lane: **umpire** (`design/` is the pre-registration home per umpire `AGENTS.md` §3).

Ratification closes the **design/governance** gate only. Two execution gates remain, both before
the first test decode: (1) the diverse-fit and validation corpora, the test-corpus roster, the
builder/evaluator extension and all manifests are frozen and hash-pinned (§3.4–§3.5); (2) a
separate owner capture authorization sets the decision caps for this experiment (§7). Any change
to a threshold, margin, metric, exclusion, set floor, λ rule, arm definition or decision cap
after this date is a **deviation** under §7 unless recorded as a new dated amendment card —
in particular, G3's frozen card, corpus and verdict are never edited or re-run under this card.

## 0. Authority and what this card is

- Predecessor: G3 (`design/W9-G3-PREREG.md`, ratified 2026-12-04, executed 2026-12-11, verdict
  **FAIL** on all three metrics). G3 asked whether the support-fitted isotonic/1 artifact
  transfers equivalently to five new label sets. It does not (§1).
- This card asks the follow-on design question G3 was built to isolate: can a calibration map
  fitted *for* cross-vocabulary robustness — pooled diverse-fit (primary) or support-fit shrunk
  toward identity (secondary) — transfer equivalently where the single-support map failed?
- umpire `AGENTS.md` law 4 (pre-register in `design/` before running) and law 5 (a negative
  result is a result). No new capture may start before this card exists and §3.4/§3.5 gates hold.
- Problem-side research basis: calibration decays under distribution shift (Houlsby et al.,
  arXiv:2106.07998); confidence behaviour varies on unseen distributions (Shankar et al.,
  arXiv:2107.03315); transfer tracks loss across distributions (Kaplan et al., arXiv:2102.01293).
  Calibration *methods* (temperature/Platt/isotonic-blend selection) are **UNVERIFIED in the
  research DB** — an external citation is owed at ratification/use and is not relied on for any
  threshold here (all thresholds are carried from ratified G3/P5, §6).

### 0.1 Required offline diagnosis (before any new authoring)

Before the fit/validation/test corpora are authored, the existing G3 captures
(`calibration/g3/*/raw.jsonl`, `calibration/g3/verdict.json`) are analysed offline — per-set
confidence histograms for raw vs artifact vs Tᵢ — and the summary is recorded with the corpus
plan. This step is free (no capture) and may *inform the fit-corpus design* (which confidence
regimes the diverse fit must span). It may **not** select, drop or tune the new test roster by
G3 outcome deltas: the roster and its selection rule are written before authoring (A3 pattern),
and the near-domain stratum is defined by the frozen formula in §3.2, not by G3 deltas.

## 1. Diagnosis carried forward (measured in G3)

- Accuracy is identical across arms on every set (monotone map; argmax never changes) — the
  failure is confidence quality, not model ranking.
- Raw beat the artifact on g3-03 (Brier Δ +0.2931) and g3-05 (+0.0402); the artifact beat raw
  on g3-01/02/04. Transfer is not uniformly signed.
- g3-03 (policy/procedure/reference) is catastrophic for the support map (artifact ECE 0.578
  vs Tᵢ 0.038; Brier Δ vs Tᵢ +0.4485) and alone contributes ≈ +0.09 of the +0.1120 aggregate.
- Even raw fails vs Tᵢ on far sets (Brier raw−Tᵢ: g3-03 +0.155, g3-04 +0.083, g3-01 +0.066) —
  hence a merely shrunk map can only plausibly pass where raw is already near Tᵢ (near-domain,
  §3.2), while the diverse-fit arm is the strong claim (§5).

## 2. Question (one falsifiable statement)

Does a **diverse-fit** isotonic map — fitted pooled on a multi-domain calibration corpus whose
vocabularies, rows and populations are disjoint from the test roster — transfer *equivalently*
to held-out label sets, under the same ratified equivalence rule that failed the support-fit
artifact in G3 (margin 0.02 absolute per metric, +0.04 anti-masking guard, per-set primary,
INCONCLUSIVE ≠ PASS)?

Secondary (no headline claim): does the support-fit map **shrunk toward identity**, λ pinned on
a disjoint validation domain before any test decode, transfer equivalently on the same roster?

## 3. Arms and procedure

Per test set *i*, from one pinned capture per row (fit part never scored):

| arm | definition |
|---|---|
| F (raw) | the model's raw top probability, unchanged |
| A (reference) | current support-fit artifact (`calibration/umpire-cal-v3.json`), applied via `isotonic_apply` — descriptive reference only, expected to reproduce the G3 failure class; carries no verdict claim |
| **D (primary candidate)** | isotonic/1 map fitted pooled on all diverse-fit capture rows (top probability → correctness), applied unchanged to every test set |
| S (secondary candidate) | `λ·A(top) + (1−λ)·top`, λ ∈ {0, 0.1, …, 1.0} chosen to minimise Brier on the validation domain only (§3.3), then frozen |
| T_i (ceiling) | within-set cross-fitted map: 5 leave-one-fold-out isotonic fits on the set's fit part, mean applied per held-out row (2026-12-07 confirmed reading) |

D and S are **global** maps (no per-set subscript); T_i is the only per-set arm. Headline
verdict is **D's verdict on the primary metric (Brier)**. S's verdict is computed by the same
rule and reported beside it; a D/S disagreement is flagged, never absorbed, and S can never
produce the headline. Testing two candidates does not raise the headline's evidence bar —
which is why only D is headline.

### 3.1 Frozen inputs (same pin family as G3)

Artifact of record (arm A), `spec/calibration_tools.py` apply path (+ `ledger_tools.py` dep),
the pinned runner/GGUF/server invocation of `harness/pins.json` (`qwen3-1.7b`), seed 7,
temperature as pinned, host/platform/python recorded per capture in `capture.meta.json`
(G3 host pin `sha256:1e769fcd99223f5a` re-confirmed for the serving machine before capture;
a different machine is a pre-run amendment, never mid-run). Bootstrap n=2000, seed=42;
ECE 10 equal-width bins; log-loss clip 1e-6 (all carried from G3 §2).

### 3.2 Test roster

- **K = 8** new held-out label sets (owner-ratifiable design choice in the 2026-12-11 outline;
  K≥5 floor from G3 Q3 still applies as a minimum, K=8 is this card's frozen roster size).
- Each set: 2–5 label vocabulary, **disjoint by label name from both** the support corpus's
  four labels and every diverse-fit/validation vocabulary; populations distinct per set;
  rows disjoint from every other corpus (support, fit, validation, test) by id and content hash.
- Size: 432 rows/set target (288 fit + 144 held-out at 2:1; 48 held-out per label at 3 labels);
  ≥306/set buildable floor (≥102 held-out at 3 labels; ≥100 held-out floor per set in general).
- Roster + written selection rule frozen before authoring and before first decode (add-only;
  no set dropped for inconvenience; A1/A3 pattern from G3). Every set reported.
- **Near-domain stratum (descriptive only, never the headline):** a test set is labelled
  `near-domain` iff, computed from its captured raw rows by this frozen formula,
  |mean top-probability of the set − mean top-probability of the support test split| ≤ 0.05,
  where the support reference is the test-split rows of `calibration/raw-v3.jsonl`
  (the records file carries no split ids; corrected 2026-12-13, reference source only).
  The stratum is reported separately and never pooled into a separate PASS claim in this card;
  a near-only PASS, if reported in prose, is a narrow claim and must be labelled as such.

### 3.3 Diverse-fit and validation corpora (disjointness is the design)

- **Diverse-fit corpus:** ≥4 fit domains, each with its own 2–5-label vocabulary (disjoint from
  support, validation and test vocabularies), ≥300 captured rows per domain, authored under the
  same written-policy/blindness rules as G3's D1–D10 + A1–A4 (mutatis mutandis; single-author
  ceiling declared if applicable). D is the pooled isotonic fit over all fit-domain rows.
- **Validation domain:** one further domain (2–5 labels, disjoint vocabularies/rows/population
  from fit and test), ≥300 captured rows, used **only** to pin λ for arm S (Brier-minimal on the
  frozen grid above; ties → smallest λ). Validation rows never enter D's fit and never score.
- Fit and validation captures are calibration-data captures under the same pinned server; their
  decision counts come out of this experiment's cap (§7), set at the capture gate.
- Disjointness is by vocabulary, row id, content hash **and** generation batch: a fit/validation
  row may not be a rewording of a test row (near-duplicate guard applies across corpora at import).

### 3.4 Corpus freeze (gate 1, before first test decode)

Roster/selection rule, per-set `policy.md` (incl. A2 population-and-limitations), A4 provenance
fields (visible, not verified), guarded import (near-duplicate guard, normalised-text collision
across all corpora), deterministic stratified splits with recorded seeds (root + per-set derived,
fit:held-out 2:1), per-set and corpus-level sha256 manifests — exactly the G3 machinery,
generalised to the `calibration/g4/` namespace. Post-freeze edits = new set id.

### 3.5 Evaluator (gate 2, before first test decode)

A `g4` evaluator extending `spec/g3_eval.py`'s contract: modes `report|write|check`; offline,
stdlib-only plus the repo's `spec/calibration_tools.py` (the E2 apply path); byte-stable; fixed
constants, no env/CLI knobs; per-set rows for arms F/A/D/S/Tᵢ; D fit and λ selection *recomputed
inside* the evaluator from the pinned fit/validation captures (not trusted from files); refuses
to score on any pinned-hash drift (artifact, apply path + deps, fit/validation/test corpus and
capture files, manifests, itself). Its own differential test (reproduce a G3 arm figure where
the arm coincides, plus D/S unit tests and drift refusals) must pass in CI before decode, and
its hash is pinned in the capture manifest. The G3 evaluator and verdict are untouched.

## 4. Metrics and denominators (unchanged from ratified G3)

Primary Brier; co-primary log-loss; secondary ECE (10 equal-width bins). Per-set held-out rows
carry every reported number; fit-part rows are never scored by a map that saw them (cross-fit
for Tᵢ; D/S/A/F are global/raw by construction). Exclusions per G3 §4.2 reading: attempted =
corpus rows, decoded = ids present in capture, excluded = difference, stray raw rows reported
as `unexpected_rows`; a set with >2% excluded is INCONCLUSIVE and not evaluated. Authoring
exclusions (human labelling rejects) are recorded separately and never enter this denominator.

## 5. What is compared against what

For each candidate X ∈ {D (primary), S (secondary)} and metric: Δ_X = X − Tᵢ per set
(transfer penalty; aggregate = cluster bootstrap over sets, supporting only). Reference
contrasts, reported for every arm incl. A/F: Δ vs raw per set. The headline question is D
vs Tᵢ equivalence; “beats raw” alone is not a PASS and cannot substitute for it.

## 6. Decision rule (unchanged from ratified G3 §6.1)

Per metric, for arm X: **PASS** iff ≥5 sets evaluated and all reported, aggregate CI upper
≤ +0.02, no set ΔvsTᵢ point > +0.04, and no set Δvs-raw CI upper > +0.02. **FAIL** iff aggregate
CI lower > +0.02 or any set Δvs-raw CI lower > +0.02. Otherwise **INCONCLUSIVE** (never PASS).
Headline = D's Brier verdict; S and A verdicts/references reported beside it, disagreements
flagged. Margins: 0.02 absolute in each metric's own units (ECE arm P5-inherited; Brier/log-loss
arms are proposals carried from G3, not P5-derived); +0.04 guard is anti-masking, not
multiplicity control; cluster bootstrap (n=2000, seed=42, unit = set) supporting only.
Sizing honesty: larger n/K shrinks variance only — it cannot fix a point-delta bias like
G3's g3-03 (+0.45); K=8 is chosen for a tighter supporting interval, not to dilute outliers.

## 7. Stop, failure, deviation and budget gates

- Per-set capture stop at its cap → set reported not-run, counts against the corpus; run-cap
  breach stops the experiment with the corpus reported incomplete. Resume granularity = one
  corpus (fit-domain / validation / test set), artifacts hashed + committed before the next.
- **Budget gate (owner, before first decode of any corpus):** capture authorization sets
  per-corpus and whole-experiment decision caps (planning estimate at the G3 measured
  ~7–9 s/decision: test 8×432 + fit ≥4×300 + validation ≥300 ≈ 5,000 decisions ≈ 10–13 h,
  $0 CPU-only). Post-start cap changes are deviations. Hash change on the pinned server →
  DRIFT abort; same hash after restart → resume allowed.
- Any threshold/margin/metric/exclusion/floor/λ-rule/arm change after this freeze is a
  deviation unless recorded as a new dated amendment card *before* it takes effect on data
  already captured. Evidence-base changes abort and re-freeze (§3.4).

## 8. What this cannot show

Transfer beyond the tested synthetic regime; real-domain transfer; model quality; anything
about within-domain calibration superiority. A diverse-fit PASS on synthetic agent-assisted
sets supports only: “this map transferred equivalently to these held-out synthetic vocabularies
under this pin.” Near-domain-only success is a narrow claim (§3.2). No power claim is made
before the corpora exist.

## 9. Receipts (private paths only)

- Fit corpus: `calibration/g4/fit/<domain_id>/`; validation: `calibration/g4/validation/<domain_id>/`;
  test: `calibration/g4/test/<set_id>/`; manifests `calibration/g4/manifest.json` (+ per-corpus).
- Verdict JSON: `calibration/g4/verdict.json`. Result report: `reports/RR-W9G4-<date>.md`.
- Gates: `bash tools/run-ci.sh` → ALL GATES GREEN (incl. g4 evaluator suite + verdict check).

## 10. Claim ceiling

No cost, cost-saving, paging-quality, model-quality, safety, availability, redaction or
model-determinism claim. Page-table derivation determinism only where stated elsewhere.
Corpus authorship ceiling (synthetic/agent-assisted/single-author, if applicable) is declared
in every manifest and report; A4 fields are provenance, not attestation (checksum ≠ attestation).
`never_observed` remains right-censored. A negative result is a publishable result.

## 11. Non-goals (preregistered)

More rows of the same kinds to fix a bias; dropping or replacing sets post hoc; widening
margins after seeing data; re-running the frozen G3 artifact/corpus expecting a different
verdict; pooling near/far strata into a headline claim; tuning λ or D on test captures.

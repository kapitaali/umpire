# G6 preregistration outline — repairing the G5 attribution finding (PROPOSED, 2026-12-16)

**Status: outline for an owner-ratified G6 card.** G3/G4/G5 are frozen: **G5 stays FAIL**
(`aba629b`, RR-W9G5-20261216), no post-hoc rerun or re-scoring of G5, no rereading of G5 as a
pass. This outline is a *designed follow-up*; it needs a new `design/W9-G6-PREREG.md`, new
corpora (`calibration/g6/`), a new evaluator/screen and a new capture authorization.

Inputs behind it: `calibration/g5/G5-DIAGNOSTIC-20261216.md` and the committed G3/G4/G5
reports; the G6 design below is 2026-12-16 and has not been executed.

## 0. What stays exactly as in G5 (no change)

- Arms F (raw), A (support-fit artifact, reference), **S = λ·A + (1−λ)F (headline)**, D
  (diverse-fit, secondary), Tᵢ (within-set cross-fit ceiling); S verdict = primary Brier.
- K=8 test sets, ≥4 fit domains, 3-label vocabularies, 432 rows/set target (288 + 144), ≥306
  buildable floor, ≥100 held-out floor, pairwise-disjoint label names across all sections and
  from the support corpus's four labels, normalised-unique rows across sections (builder +
  evaluator guards), A2/A4 provenance, blind-single-author, pilot-60-rows screen with the same
  test/fit/validation accuracy and raw-Brier bands, overfilled candidate pools, dropped
  candidates recorded, no arm-delta consultation in the screen.
- Margins 0.02 absolute per metric, +0.04 per-set anti-masking guard (not multiplicity control),
  bootstrap n=2000 seed=42 (rows within set, sets for aggregate), exclusions per §4.2,
  INCONCLUSIVE ≠ PASS, every set reported, claim ceiling (synthetic agent-assisted single-author,
  screened regime only, no cost/safety/determinism claims), freeze → drift probe → checksums →
  **separate** owner capture authorization → pinned `report|write|check` → RR-W9G6.
- The support artifact stays `calibration/umpire-cal-v3.json` (`cal-v1:057a5a35a9d4ec71`) and
  the E2 apply path (`spec/calibration_tools.py` `isotonic_apply`, `artifact["isotonic"]["points"]`).

## 1. Diagnosis carried in (why a G6 exists at all)

1. `harness/umpire.py:harvest_probs` attributes the first-character token mass at the label
   choice point to **every** label sharing that first character, split evenly (documented M1
   limitation in `harness/gbnf.py`). On label pairs with the same initial (`major/minor`,
   `change/compensate`, `policy/procedure`, `respond_today/respond_later`,
   `book_flight/book_hotel`) every affected row gets the two labels exactly equal.
2. Those rows are often accurate by key (G5: 0.776 and 0.953 at top≈0.5 on test-04/test-06)
   but look like `top≈0.5`; the support-fit map has the step **x∈[0.4364, 0.5347) → 0.1667**
   and therefore predicts 0.17 on them. Brier reliability explodes 0.048→0.279 and
   0.122→0.366; raw 0.2042→A 0.4412 and raw 0.1901→A 0.4246 — the Δ-vs-raw guard breach that
   produced the FAIL.
3. The single validation domain `val-02` (`fund/amend/refuse`) is collision-free (0 rows at
   top≈0.5, share of rows with top<0.95 = 6.7%), so λ=1.0 was selected there. Two of the four
   fit domains (`fit-08` power-on/power-off; `fit-09` revise-paper/reject-paper, both shared
   initials) did carry the collision regime, so the *diverse-fit* map D learned 0.5 → 0.934
   and did not fail like A — the regime existed in the data but not in validation.
4. Exploratory λ grid: every λ in the frozen grid fails on this corpus (λ≤0.2 aggregate lower
   bound vs Tᵢ > +0.02; λ≥0.3 per-set raw guard on test-04/06). Excluding the two collision
   sets post hoc gives INCONCLUSIVE, not PASS (cluster CI [+0.0033, +0.0179]; two Δ-vs-raw CI
   uppers > +0.02). So G6 cannot be a quick "drop two sets and rerun".
5. Same signature in the frozen predecessors: G3 g3-03 (`policy/procedure`) is the catastrophic
   outlier; G4 test-04 (`respond_today/respond_later`) and test-08 (`book_flight/book_hotel`)
   are guard-breaching sets; G4 test-06 is a separate near-chance-set failure (no collision).

## 2. The three changes this G6 card makes (owner decisions Q1–Q3)

### Q1 — repair the attribution: screen vs full-label fix
- **Option A — screen pairwise-disjoint label initials pre-freeze.** Add to the screen/eligibility
  (recorded in the screen record with the reason): every candidate vocabulary must have
  **pairwise-distinct first characters**. No harness, spec or probability-contract change; the
  apply path and `cal-v1` stay bytes-identical. Cost: natural vocabularies with shared initials
  are ineligible (this excludes `major/minor`, `policy/procedure`, `book_flight/book_hotel`,
  etc.); the G6 claim becomes even more narrowly screened, and the M1 limitation remains for
  any other user.
- **Option B — fix `harvest_probs` to attribute by full-label likelihood.** Replace
  first-character attribution with a full-label probability (probability of each label under
  the constrained grammar path, multi-token labels handled, no even split). This is **not a
  code-only fix**: the current facility only sees `top_logprobs` at the first key token, so
  full-label likelihood needs a different scoring path — multi-token labels, likely extra or
  forced calls — which can change per-decision latency/budget and the pinned decode protocol
  (and any new pins would need re-authorization). It also changes the raw probability statistic
  for shared-initial labels and needs harness + contract/spec update, tests and conformance,
  and a re-validation of the statistic. `cal-v1` was fitted on corpus-v2 (distinct-initial
  labels) so its support-corpus numbers are unaffected, but its transfer to shared-initial sets
  under the new statistic must be re-checked; G6 would then keep shared-initial sets and its
  validation roster must include them.
- **Recommendation: A for G6 now** (smallest change; keeps every other rule and the frozen
  artifact/apply path comparable; removes the measured cause), **and a separate infrastructure
  card for B** if natural shared-initial vocabularies matter. Under either option G3/G4/G5
  records and verdicts stay frozen under the old statistic (they are never re-scored or
  re-run). Owner decides; whichever is chosen must be stated in the G6 card and applied before
  any authoring/pilot that relies on it.

### Q2 — validation: ≥2 domains spanning confidence regimes
Replace G5's "exactly 1 validation domain" with **≥2 validation domains**, all screened under
the unchanged validity bands (validation accuracy ∈ (0.70, 0.98)), pairwise-disjoint label
names, and required to span **confidence regimes** as measured on pilot F-only statistics.
The statistic is `share of pilot rows whose raw top probability < 0.95`; it is computed from
the same F-only pilot capture the screen already uses, so the **no-arm-delta screen rule is
untouched** (the regime tag is not a delta). Proposed operational rule, written as **integer
counts** of the 60 pilot rows (to avoid boundary rounding):
- at least one **confident** validation domain: at most **6/60** pilot rows with raw top
  probability < 0.95; and
- at least one **mixed/low-confidence** validation domain: at least **15/60** pilot rows with
  raw top probability < 0.95;
- both under the unchanged validation accuracy band; regime tag recorded per domain in the
  screen record and manifest; ≥3 validation candidates authored for 2 slots (overfill), drops
  recorded with stats and reason.
- Under Option B, additionally require at least one shared-initial validation domain (the
  repaired-statistic regime).
- Feasibility note from the G5 pilot pool: `val-02` is 4/60 (confident), `val-03` is 10/60
  (neither confident nor mixed), and `val-01` is 60/60 but is a 3-way shared-initial set and
  also ineligible on accuracy (0.700, exclusive lower bound). The pool therefore needs
  purpose-built candidates, as above; the integer counts are still 60-row pilot noise, so the
  overfill, recorded stats and recorded drops are the mitigation.
- A pilot-based eligible domain's regime tag is descriptive for the screen record; it does not
  change the eligibility bands or the §6 decision rule.

### Q3 — λ selection across the validation roster
Replace "Brier-argmin on the single validation domain" with a pre-registered rule computed by
the evaluator from the pinned validation captures, frozen before any test decode. Proposed:
**minimax** — λ = argmin over {0, 0.1, …, 1.0} of the **maximum over validation domains** of
that domain's Brier at λ; ties → smallest λ; per-domain Brier curves reported next to the
headline aggregate. With two validation domains at different Brier levels the higher-Brier
domain dominates the maximum; that worst-case robustness is the intended property and the card
should say so explicitly. (Equal-weight mean of per-domain Brier is the simpler, less extreme
alternative; pick one in the card.) Tie tolerance is **1e-12** (the G5 `select_lambda`
constant: only a strict improvement above 1e-12 moves the choice, so the smallest λ wins
exact ties). Iterate the λ grid ascending and the validation domains in manifest id order so
the choice is deterministic and the evaluator stays byte-stable. The S formula and grid are
unchanged. This directly closes the G5 failure
mode: one clean validation domain selecting λ=1.0 for a map that is catastrophic in a
collision regime the validation never sampled.

## 3. Machinery and gates (same pattern as G5)

- New `design/W9-G6-PREREG.md` (ratified) + `calibration/g6_roster.py`/authoring/screen;
  new `calibration/make_corpus_g6.py` (or a g6 mode of the builder), new `spec/g6_eval.py`
  (S headline; λ selected over the validation roster per Q3; D secondary; A descriptive; Tᵢ
  cross-fit), `calibration/g6_screen.py` (same F-only bands plus Q1/Q2 eligibility rules);
  all CI-tested and hash-pinned; G5 evaluator/corpora/verdict untouched.
  Constructor/disjointness/disjoint-letter checks must be machine-enforced in both builder and
  evaluator (`b753ad6` pattern), and the screen record must carry the Q2 regime tags.
- Gates in order: owner ratifies the G6 card (Q1–Q3 + thresholds) → pilot authoring + screen
  (F-only, 60 rows/candidate, overfilled pools) → build/freeze manifest (`sha256sum -c`,
  idempotent, drift probe) → **separate owner capture authorization** (caps, pinned server,
  per-set atomic commits) → `g6_eval.py report|write|check` → `reports/RR-W9G6-<date>.md` +
  verdict. No push by agents; owner pushes.

## 4. Non-goals (pre-registered)

- No re-scoring/re-running G3–G5; no "G5 was actually PASS"; no post-hoc dropping of
  collision sets from G5; no margin change; no tuning λ/D on test captures; no claim beyond
  the screened regime; no cost/safety/determinism claims; no publication authorization.

## 5. Open owner questions

1. Q1: screen initials (A) — recommended — or fix `harvest_probs` (B)? (If B: separate card
   for the contract change or bundled with G6?)
2. Q2 thresholds for confident/mixed regimes (proposal above), and whether to add a
   shared-initial validation requirement under B.
3. Q3: minimax λ across validation domains (recommended) vs equal-weight mean.
4. Whether G6 is worth running now, or the series is consolidated as the three-way negative
   result first (evaluation of D17/paper timing is the owner's).

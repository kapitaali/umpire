# W9-G7 Preregistration — post-G6 calibration transfer with a 36-row caller check (RATIFIED)

**Status: RATIFIED design and decision rule (owner, 2026-12-22, after the Stage 0 table).**
This card authorizes the offline machinery and preregistration only; it authorizes no model
call, pilot decode, corpus decode, capture or spend by itself. Those require the separate dated
cap authorizations in §7. G3, G4, G5 and G6 remain frozen historical verdicts; nothing in this
card edits or re-scores them. G7 data are new, and no G7 arm delta may be computed or consulted
before the G7 corpus freeze.

## 0. Authority and what this card is

The owner ratified the recommended `Q1–Q5` of
`design/W9-G7-DESIGN-AND-PROMPT-20261221.md` §5 on 2026-12-22:

| ID | Ratified choice |
|---|---|
| **Q1** | **Option M**: `M_platt36`, cross-domain Platt prior `(a0,b0)` MAP-adapted on a 36-row target-check split per set. `Z_platt` and `Z_temp` are co-evaluated and reported beside it. |
| **Q2** | Aggregate `CI_upper(mean Δ(X, raw)) ≤ 0.00` + per-set point guard `max_i Δ(X, raw_i) ≤ +0.04`; per-set raw CIs are descriptive; FAIL if any per-set `CI_lower(X − raw_i) > +0.04`. |
| **Q3** | `K = 10` test sets × `864` rows (`288` fit + `576` held-out, `1:2` split), plus `60` disjoint pilot rows per candidate. |
| **Q4** | 6 fit domains (2 F-easy, 2 F-mid, 2 F-hard/mixed) + 3 validation domains (V-easy, V-confident-mid, V-mixed), with excess-Brier regret minimax selection. |
| **Q5** | Q1 Option A: every 3-label vocabulary has pairwise-distinct first-character initials. |

This is the G7 plan of record. It follows the G3–G6 integrity rules: pre-freeze F-only pilot
screen, zero arm-delta consultation before freeze, hash-pinned manifest and drift probe, separate
owner capture caps, byte-stable offline evaluator, and a negative result reported as a result.

## 1. Question (one falsifiable statement)

On a **screened** roster of held-out label sets with Q1 Option A attribution, does a cross-domain
Platt prior `(a0,b0)` MAP-adapted on **36 caller-labelled target-check rows** (`M_platt36`) achieve
Brier calibration transfer **equivalent to the within-set cross-fitted ceiling `T_i`** and **not
worse than the raw top probability in aggregate**, under the §6 rule?

The claim, if PASS, is a screened-regime, 36-row-caller-check claim. It is not a zero-shot claim;
`Z_platt` and `Z_temp` are reported beside it.

## 2. Scope of any positive claim

Every G7 corpus is eligibility-screened (§4.1). A PASS supports only:

> "On synthetic screened sets in the accuracy/Brier bands of §4.1, authored by one party, with Q1
> Option A and a 36-row target check, the pinned qwen3-1.7b seed-7 `M_platt36` map transfers
> Brier calibration equivalently to the within-set cross-fitted ceiling and is not worse than the
> raw top probability in aggregate."

No claim about unscreened, real, multi-author, non-3-label or non-English domains.

## 3. Arms

Per test set `i`, from one pinned capture per corpus row (the fit partition is never scored):

| Arm | Definition |
|---|---|
| **M_platt36 (PRIMARY, headline)** | `σ(a_i·logit(top)+b_i)` with `(a_i,b_i)` MAP-adapted from the pooled fit-domain prior `(a0,b0)` on the set's 36-row check subset, penalty `τ_a(a−a0)^2 + τ_b(b−b0)^2`; `(τ_a,τ_b)` selected on the validation roster by §5.3. |
| `Z_platt` | `λ·σ(a0·logit(top)+b0) + (1−λ)·top`, `λ` selected on the validation roster by §5.3. |
| `Z_temp` | 1-parameter 3-label temperature scaling fitted on the pooled fit rows, then `λ`-shrunk toward raw top; `λ` selected by §5.3. |
| `D_iso` | pooled isotonic/1 fitted on the pooled fit rows, then `λ`-shrunk toward raw top; `λ` selected by §5.3. |
| `A` | support-fit artifact of record `cal-v1:057a5a35a9d4ec71` (`calibration/umpire-cal-v3.json`). |
| `scratch_iso36` | isotonic/1 fitted only on the 36-row check subset; descriptive control. |
| `scratch_platt36` | Platt fitted only on the 36-row check subset; descriptive control. |
| `F` (raw) | raw top probability. |
| `T_i` (ceiling) | within-set cross-fitted isotonic/1, 5 folds on the 288-row fit partition, mean per held-out row. |

`M_platt36` is the only headline candidate. `Z_*`, `D_iso`, `A` and the scratch controls are
reported beside it and can never produce the G7 headline.

### 3.1 Frozen map details

- **Global prior `(a0,b0)`:** grid search on the pooled 6 fit domains (`2,592` rows), Brier
  objective; `a ∈ {0.02, 0.04, …, 1.20}` and `b ∈ {−2.00, −1.95, …, 2.00}`; ties → smallest `a`,
  then smallest `b`.
- **Check subset (36 rows):** for each validation/test set, from its 288-row fit partition and
  each label, sort rows by `id`, take the 12 indices `floor(i·n_label/12)` for `i = 0..11`.
  The subset is disjoint from held-out rows and is frozen at corpus build time.
- **MAP grid:** `a ∈ {0.04, 0.08, …, 1.40}`, `b ∈ {−3.00, −2.90, …, 3.00}`; ties → smallest `a`,
  then smallest `b`.
- **τ grid (frozen):** `τ_a ∈ {0.5, 1, 2, 4, 8}` × `τ_b ∈ {0.25, 0.5, 1}` (15 pairs), listed in
  that order.
- **λ grid:** `{0.0, 0.1, …, 1.0}`; ties → smallest `λ`.
- **Temperature grid:** `T ∈ {0.50, 0.55, …, 10.00}`; Brier objective on the pooled fit rows.
- **Isotonic:** the repository's `isotonic/1` apply path (`spec/calibration_tools.py`).

## 4. Data plan

### 4.1 Pilot screen (pre-freeze, F-only)

- Each candidate has exactly 60 dedicated pilot rows, disjoint from its corpus rows.
- Eligibility uses only raw (F) statistics: accuracy and raw Brier.
- **Test:** accuracy `∈ [0.65, 0.97]` and raw Brier `∈ [0.02, 0.28]`.
- **Fit strata** (2 selected per stratum):
  - **F-easy:** accuracy `∈ [0.90, 0.98)` and `≤ 6/60` rows with raw top `< 0.95`;
  - **F-mid:** accuracy `∈ [0.80, 0.90)`;
  - **F-hard/mixed:** accuracy `∈ [0.65, 0.80)` or (`accuracy ∈ [0.72, 0.88)` and `≥ 12/60`
    rows with raw top `< 0.95`).
  - **Overlap priority (pre-capture amendment, 2026-12-22):** if a pilot matches more than one
    fit stratum, the deterministic priority is **`easy` > `hard_mixed` > `mid`**; the first
    matching stratum is recorded in the screen record and used by the roster.
- **Validation regimes** (one selected per regime):
  - **V-easy:** accuracy `∈ [0.90, 0.98)` and raw Brier `∈ [0.02, 0.08]`;
  - **V-confident-mid:** accuracy `∈ (0.75, 0.90)` and `≤ 6/60` low-top rows;
  - **V-mixed:** accuracy `∈ (0.70, 0.90)` and `≥ 15/60` low-top rows.
- **Q1 Option A:** every vocabulary has pairwise-distinct first-character initials; a shared
  initial makes the candidate ineligible.
- **M headline:** no overconfidence floor is applied (both calibrated and overconfident domains
  remain in scope). The F-only overconfidence tag is recorded descriptively.

### 4.2 Corpora and splits

- Fit domains: `6 × 432` rows (all fit; no held-out scoring).
- Validation domains: `3 × 432` rows = `288` fit + `144` held-out.
- Test sets: `10 × 864` rows = `288` fit + `576` held-out.
- Split: deterministic, recorded per-set seed, `1:2` fit:held-out for test sets; `2:1` for
  validation; stratified by label.
- Global disjointness: 3-label vocabularies disjoint across all G7 candidates and from the
  support-corpus labels `{billing, other, sales, technical}`; normalized row text unique across
  all G7 corpus and pilot rows.
- Candidate pool: `≥ 14` test, `≥ 9` fit, `≥ 6` validation. Initial authored pool: 29 candidates
  (14 test + 9 fit + 6 validation); fresh replacements are authored if a stratum is short, never
  edited or re-piloted.

### 4.3 Freeze and capture gates

Before the first corpus decode, `calibration/g7/manifest.json` pins the roster, corpus/split/
policy/checksum files, pilot screen records, artifact, apply path (+deps), evaluator, screen tool
and the owner-authorized caps. `sha256sum -c calibration/g7/checksums.sha256` must pass from the
repo root; re-freeze is idempotent; a drift probe on a copy must fail. Post-freeze corpus edits
are forbidden; a changed set needs a new set id and new authorization.

## 5. Selection rules (F-only and validation-only)

### 5.1 Fit roster

For each stratum, select the **two lowest-id eligible candidates in ascending `set_id` order**
(pre-capture clarification, 2026-12-22); if a stratum has fewer than 2 eligible candidates, author
fresh candidates and re-pilot (new ids, disjoint labels/rows). Record every non-selected candidate
under `dropped` with its F-only stats and reason.

### 5.2 Validation roster

Select the lowest-id eligible candidate for each of V-easy, V-confident-mid, V-mixed. If any regime
is short, author fresh candidates. Record all drops.

### 5.3 λ and τ selection

For each `λ` (Z arms) or `τ` pair (M), compute each validation domain's Brier on its held-out
rows and its regret
`max(Brier_v(candidate) − Brier_v(T_v), Brier_v(candidate) − Brier_v(raw_v))`.
Select the value minimizing the maximum regret over the 3 validation domains; ties → smallest
`λ`, or lexicographically smallest `(τ_a, τ_b)` in the frozen grid order. All validation curves
are written to the verdict and report. No test data enters this selection.

## 6. Decision rule

For primary metric **Brier** (co-primary log-loss; secondary 10-bin ECE), candidate `X` achieves:

- **PASS** iff all `K = 10` test sets are evaluated (`≤ 2%` excluded rows per set) and:
  1. `CI_upper(mean_i Δ_i(X, T_i)) ≤ +0.02`;
  2. `max_i Δ_i(X, T_i) ≤ +0.04` (point estimates);
  3. `CI_upper(mean_i Δ_i(X, raw_i)) ≤ 0.00`;
  4. `max_i Δ_i(X, raw_i) ≤ +0.04` (point estimates).
- **FAIL** iff `CI_lower(mean_i Δ_i(X, T_i)) > +0.02`, OR
  `CI_lower(mean_i Δ_i(X, raw_i)) > +0.02`, OR any set has
  `CI_lower(Δ_i(X, raw_i)) > +0.04`.
- **INCONCLUSIVE** otherwise — and INCONCLUSIVE is never a PASS.

Margins `0.02` and `0.04` are unchanged from G3–G6. Cluster bootstrap is over the `K` sets
(`n = 2000`, `seed = 42`); per-set paired bootstrap CIs are percentile, `n = 2000`, `seed = 42`.
Every per-set CI for `Δ_i(X,T_i)`, `Δ_i(X,raw_i)` and (for M) `Δ_i(X,scratch_m)` is reported
descriptively.

The G7 verdict of record is the **Brier** verdict for `M_platt36`. Log-loss is co-primary and is
reported with the same rule; ECE is secondary and is reported with the same rule. No statement
may call G7 a PASS if the co-primary log-loss verdict is FAIL; a Brier PASS with log-loss
INCONCLUSIVE must be stated in those words.

## 7. Budget, stop and deviation gates

- **Pilot cap:** owner-amended 2026-12-24 to `5,400` decisions = up to 90 candidates × 60 rows
  (initial 29 + up to 61 fresh replacements; previously `4,920` = 82/53, `4,680` = 78/49,
  `4,440` = 74/45, `4,200` = 70/41, `3,960` = 66/37, `3,480` = 58/29, `3,240` = 54/25,
  `3,000` = 50/21, `2,040` = 34/5). A separate dated `calibration/g7/PILOT-PLAN.md` records the
  owner authorizations and amendments before each pilot decode.
- **Corpus cap:** `12,528` decisions = `(6 fit + 3 validation) × 432` + `10 test × 864`. A separate
  dated `calibration/g7/CAPTURE-PLAN.md` records the owner authorization before the first corpus
  decode.
- **Cumulative cap:** owner-amended 2026-12-24 to `17,928` decisions (pilot cap `5,400` + corpus
  cap `12,528`; previously `17,448` at pilot `4,920`, `17,208` at `4,680`, `16,968` at `4,440`,
  `16,728` at `4,200`, `16,488` at `3,960`, `16,008` at `3,480`, `15,768` at `3,240`,
  `15,528` at `3,000` amended 2026-12-22, originally `14,568`). Actual spend is recorded; unused
  pilot headroom is not transferred to corpora without a new authorization.
- Stop at a per-corpus cap; report the corpus as not-run rather than exceeding it. Resume
  granularity is one corpus; commit completed captures before the next. Pin/hash drift aborts the
  capture; `--resume` is allowed only under identical pin hashes and never re-spends decoded rows.
- Any rule, margin, roster or cap change after freeze is a new dated amendment card before it
  affects new data; no post-freeze corpus edit and no re-score of frozen G3–G6.

## 8. Stage 0 offline bake-off (2026-12-22, zero model calls)

`python3 calibration/g7_offline_bakeoff.py` over frozen collision-free in-band G3–G6 captures:
6 fit domains (2,592 rows: `g4:fit:fit-02`, `g5:fit:fit-04`, `g4:test:test-01`,
`g3:sets:g3-04`, `g6:fit:fit-04`, `g6:fit:fit-05`), 3 validation domains
(`g4:test:test-07`, `g3:sets:g3-02`, `g5:validation:val-02`), 21 held-out test sets
(n = 144 each; exploratory only, not a G7 verdict). Global Platt prior `a0 = 0.14`,
`b0 = 0.20`; temperature `T* = 5.45`. Validation regret minimax selected `λ = 1.0` for all
Z/D arms and `τ = (0.5, 0.25)` for M.

| arm | mean Δ vs Tᵢ [CI95] | max Δ vs Tᵢ | mean Δ vs raw [CI95] | max Δ vs raw |
|---|---:|---:|---:|---:|
| A (cal-v1) | +0.0112 [+0.0058, +0.0166] | +0.0435 | −0.0193 [−0.0338, −0.0048] | +0.0402 |
| D_iso | +0.0078 [+0.0027, +0.0130] | +0.0410 | −0.0226 [−0.0341, −0.0119] | +0.0215 |
| Z_temp | +0.0072 [+0.0018, +0.0127] | +0.0384 | −0.0233 [−0.0359, −0.0108] | +0.0249 |
| Z_platt | +0.0066 [+0.0012, +0.0124] | +0.0432 | −0.0239 [−0.0342, −0.0138] | +0.0139 |
| **M_platt36** | **+0.0024 [−0.0014, +0.0063]** | **+0.0309** | **−0.0281 [−0.0405, −0.0168]** | **+0.0034** |
| scratch_iso36 | +0.0131 [+0.0083, +0.0182] | +0.0391 | −0.0174 [−0.0325, −0.0032] | +0.0284 |
| scratch_platt36 | +0.0056 [+0.0013, +0.0105] | +0.0310 | −0.0249 [−0.0392, −0.0121] | +0.0193 |

Stage 0 supports `M_platt36` as the headline: it has the smallest mean and max Δ vs `T_i` and the
smallest max Δ vs raw. `Z_platt`'s max Δ vs `T_i` (+0.0432) exceeds the +0.04 point guard at
n = 144; G7's 576-row held-out sets are designed to reduce that noise.

Selection-rule comparison on the same Stage 0 split: the Z/D arms select `λ = 1.0` under both
excess-Brier regret minimax and equal-weight validation mean; `M_platt36` selects
`τ = (0.5, 0.25)` under regret minimax and `τ = (4.0, 0.25)` under equal-weight mean, with test
`mean Δ vs T_i = +0.0024` vs `+0.0023` and `max Δ vs raw = +0.0034` for both. Q4's ratified
regret-minimax rule is the G7 selection rule. Stage 0 is exploratory and does not enter the G7
verdict.

## 9. What this cannot show

- No cost, cost-saving, paging-quality, model-quality, safety, availability, redaction or
  model-output determinism claim. The only determinism claimed is byte-stable recomputation of
  the evaluator's own output and page-table derivation determinism where stated elsewhere.
- No claim beyond synthetic agent-assisted single-author (`blind-single-author`) screened
  domains; A4 provenance is visible, not verified.
- No zero-shot claim: the headline requires 36 caller-labelled target-check rows. `Z_platt` is
  reported separately and is not the headline.
- No claim about unscreened, near-chance, saturated, real, multi-author or non-English domains.

## 10. Receipts

- Design source: `design/W9-G7-DESIGN-AND-PROMPT-20261221.md` (PROPOSED, committed `f4a0763`).
- Stage 0 script: `calibration/g7_offline_bakeoff.py`; unit test
  `calibration/test_g7_offline_bakeoff.py`.
- G6 result that motivated this card: `reports/RR-W9G6-20261221.md` (INCONCLUSIVE headline;
  per-set raw-CI guard on test-05/test-06).
- Pinned model family: qwen3-1.7b, runner `sha256:0f60e048…`, GGUF `sha256:66a17017…`, template
  `sha256:54852288…`, seed 7, host `sha256:1e769fcd99223f5a`, local CPU-only, $0.
- No push; commits are `kapitaali <teppo@kapitaali.com>`.

## 11. Owner ratification record (2026-12-22)

After the Stage 0 table was presented, the owner confirmed **Q1–Q5 exactly as recommended**:
Q1 `M_platt36` headline with `Z_platt` co-evaluated; Q2 aggregate `CI_upper(Δ vs raw) ≤ 0.00`
plus per-set raw point guard `≤ +0.04`; Q3 `K = 10` test sets × `864` rows (`288 fit + 576
held-out`, `1:2` split); Q4 6 fit domains + 3 validation domains with excess-Brier regret
minimax; Q5 Q1 Option A pairwise-distinct label initials. This record closes the design /
governance gate only; the §7 cap gates remain separate.

**Pre-capture amendment (2026-12-22, before any pilot or corpus decode):** §4.1 pins the fit
stratum overlap priority `easy > hard_mixed > mid` and §5.1 clarifies that the fit roster takes
the two lowest-id eligible candidates per stratum in ascending `set_id` order. No eligibility band,
margin, grid, decision rule, roster size or cap changed.

**Pre-freeze pilot-cap amendment (2026-12-22, after the first 19 initial pilot screens — all 9
fit, all 6 validation, and test-01..test-04 — and before any replacement decode or corpus
decode):** the initial fit/validation screens left fewer
eligible candidates than the roster requires (fit: only `fit-09` eligible of `fit-01..fit-09`;
validation: only V-confident-mid candidates eligible), so the owner amended §7's pilot cap from
`2,040` (up to 34 candidates / 5 fresh replacements) to **`3,000` decisions = up to 50 candidates
`× 60` rows (initial 29 + up to 21 fresh replacements)** and the cumulative cap from `14,568` to
**`15,528`** decisions. Fresh replacements may be authored as needed when any fit stratum,
validation regime or test slot is short; replacements use new ids and disjoint labels/rows and a
screened-out candidate is never edited or re-piloted. No eligibility band, margin, grid, decision
rule, roster size, corpus cap or frozen G3–G6 artefact changed.

**Post-cap pilot-cap amendment (2026-12-23, before any decode beyond the 3,000-decision cap):**
the 3,000/3,000 pilot decisions screened 50 candidates (29 initial + 21 fresh replacements);
the owner first chose “Stop at 3,000” when two roster slots remained short. After reboot, with
22 eligible candidates still one F-hard/mixed fit slot short (`fit-17` is 1/2) and one V-mixed
validation slot short (0/1), the owner authorized a further **240 decisions**: §7's pilot cap
becomes **`3,240` decisions = up to 54 candidates × 60 rows (initial 29 + up to 25 fresh
replacements)** and the cumulative cap becomes **`15,768`** decisions. The 240-decision increment
is for fresh replacement candidates only; no screened candidate may be edited or re-piloted.
No eligibility band, margin, grid, decision rule, roster size, corpus cap or frozen G3–G6
artefact changed.

**Third post-cap pilot-cap amendment (2026-12-23, before any decode beyond the 3,480-decision
cap):** the 3,480/3,480 pilot decisions screened 58 candidates (29 initial + 29 fresh
replacements); `fit-22` and `val-15` both screened 1.0000 ineligible, so the roster remained one
F-hard/mixed fit slot short (`fit-17` is 1/2) and one V-mixed validation slot short (0/1). The
owner authorized a further **480 decisions**: §7's pilot cap becomes **`3,960` decisions = up
to 66 candidates × 60 rows (initial 29 + up to 37 fresh replacements)** and the cumulative cap
becomes **`16,488`** decisions. The 480-decision increment is for fresh replacement candidates
only; no screened candidate may be edited or re-piloted. No eligibility band, margin, grid,
decision rule, roster size, corpus cap or frozen G3–G6 artefact changed. Arithmetic correction
recorded before any further decode: 480 decisions / 60 = 8 fresh candidates; 29 initial + 37
fresh = 66 candidates × 60 = 3,960 decisions (the first transcription misstated 62/33; the
owner-authorized `3,960` cap was unchanged).

**Second post-cap pilot-cap amendment (2026-12-23, before any decode beyond the 3,240-decision
cap):** the 3,240/3,240 pilot decisions screened 54 candidates (29 initial + 25 fresh
replacements); `fit-20` screened ineligible and `val-13` screened eligible only as V-easy, so
the roster remained one F-hard/mixed fit slot short (`fit-17` is 1/2) and one V-mixed
validation slot short (0/1). The owner authorized a further **240 decisions**: §7's pilot cap
becomes **`3,480` decisions = up to 58 candidates × 60 rows (initial 29 + up to 29 fresh
replacements)** and the cumulative cap becomes **`16,008`** decisions. The 240-decision increment
is for fresh replacement candidates only; no screened candidate may be edited or re-piloted. No
eligibility band, margin, grid, decision rule, roster size, corpus cap or frozen G3–G6 artefact
changed.

**Fourth post-cap pilot-cap amendment (2026-12-23, before any decode beyond the 3,960-decision
cap):** the 3,960/3,960 pilot decisions screened 66 candidates (29 initial + 37 fresh
replacements). Fit and test were filled; `fit-23` screened eligible hard_mixed and
`val-19`/`val-22` reached the mixed accuracy band but fell short on low-top rows (val-22:
0.8333 accuracy, 11/60 low-top, need >= 15/60). The owner authorized a further **240 decisions**:
§7's pilot cap becomes **`4,200` decisions = up to 70 candidates × 60 rows (initial 29 + up
to 41 fresh replacements)** and the cumulative cap becomes **`16,728`** decisions. The
240-decision increment is for fresh replacement candidates only; no screened candidate may be
edited or re-piloted. No eligibility band, margin, grid, decision rule, roster size, corpus cap
or frozen G3–G6 artefact changed.

**Fifth post-cap pilot-cap amendment (2026-12-23, before any decode beyond the 4,200-decision
cap):** the 4,200/4,200 pilot decisions screened 70 candidates (29 initial + 41 fresh
replacements). Fit and test were filled; `val-26` screened 1.0000 ineligible and validation
mixed remained short (`val-22` nearest: 0.8333 accuracy, 11/60 low-top, need >= 15/60). The
owner authorized a further **240 decisions**: §7's pilot cap becomes **`4,440` decisions = up
to 74 candidates × 60 rows (initial 29 + up to 45 fresh replacements)** and the cumulative cap
becomes **`16,968`** decisions. The 240-decision increment is for fresh replacement candidates
only; no screened candidate may be edited or re-piloted. No eligibility band, margin, grid,
decision rule, roster size, corpus cap or frozen G3–G6 artefact changed.

**Sixth post-cap pilot-cap amendment (2026-12-23, before any decode beyond the 4,440-decision
cap):** the 4,440/4,440 pilot decisions screened 74 candidates (29 initial + 45 fresh
replacements). Fit and test were filled; `val-30` screened 1.0000 ineligible and validation
mixed remained short (`val-22` nearest: 0.8333 accuracy, 11/60 low-top, need >= 15/60). The
owner authorized a further **240 decisions**: §7's pilot cap becomes **`4,680` decisions = up
to 78 candidates × 60 rows (initial 29 + up to 49 fresh replacements)** and the cumulative cap
becomes **`17,208`** decisions. The 240-decision increment is for fresh replacement candidates
only; no screened candidate may be edited or re-piloted. No eligibility band, margin, grid,
decision rule, roster size, corpus cap or frozen G3–G6 artefact changed.

**Seventh post-cap pilot-cap amendment (2026-12-24, after shutdown/resume and before any decode
beyond the 4,680-decision cap):** the 4,680/4,680 pilot decisions screened 78 candidates (29
initial + 49 fresh replacements). Fit (including `fit-23` hard_mixed) and test were filled; only
validation mixed remained short (`val-22` 0.8333/11 low-top; `val-27` 0.7333/11; `val-34`
0.8000/12 errors but 8/60 low-top; need >= 15/60). The owner authorized a further **240
decisions**: §7's pilot cap becomes **`4,920` decisions = up to 82 candidates × 60 rows (initial
29 + up to 53 fresh replacements)** and the cumulative cap becomes **`17,448`** decisions. The
240-decision increment is for fresh replacement candidates only; no screened candidate may be
edited or re-piloted. No eligibility band, margin, grid, decision rule, roster size, corpus cap
or frozen G3–G6 artefact changed.

**Eighth post-cap pilot-cap amendment (2026-12-24, before any decode beyond the 4,920-decision
cap):** the 4,920/4,920 pilot decisions screened 82 candidates (29 initial + 53 fresh
replacements). Fit and test were filled; validation mixed remained short (`val-36` eligible
only as V-easy at 0.9667/17 low-top; `val-37` only V-confident-mid at 0.8333/1 low-top;
`val-38` 0.5500 ineligible). The owner authorized a further **480 decisions**: §7's pilot cap
becomes **`5,400` decisions = up to 90 candidates × 60 rows (initial 29 + up to 61 fresh
replacements)** and the cumulative cap becomes **`17,928`** decisions. The 480-decision increment
is for fresh replacement candidates only; no screened candidate may be edited or re-piloted. No
eligibility band, margin, grid, decision rule, roster size, corpus cap or frozen G3–G6 artefact
changed.

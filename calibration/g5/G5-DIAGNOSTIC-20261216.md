# G5-DIAGNOSTIC-20261216 — post-verdict offline diagnostic: the G5 FAIL is driven by a first-character probability-attribution artifact

**Status: EXPLORATORY, post-verdict diagnosis.** Verdict unchanged (`aba629b`, RR-W9G5-20261216,
FAIL). No capture, decode, model call or spend; read-only over committed artefacts. Not a
re-decision or a new verdict; any change to a rule/screen is a new owner-ratified card.

Inputs: umpire HEAD `aba629b`; capture manifest sha256 `c6ad2ed8…`; verdict `0e4a5758…`;
artifact `cal-v1:057a5a35a9d4ec71` (`calibration/umpire-cal-v3.json`);
script `calibration/g5/G5-DIAGNOSTIC-20261216.py`, output
`calibration/g5/g5diag-out.txt`.

## 1. Summary

1. **The two failing test sets are exactly the two G5 sets whose label vocabulary contains
   two labels sharing a first character**: `test-04` `major`/`minor` (both `m`) and `test-06`
   `change`/`compensate` (both `c`). The other six G5 test sets have pairwise-distinct
   initials (`reassure/diagnose/close`, `approve/revise/comment`, `schedule/reschedule/cancel`,
   `purchase/compare/return`, `archive/review/publish`, `accept/decline/tentative`).
2. Under the pinned harness (`harness/umpire.py:harvest_probs`), probability mass at the
   first-character choice point is attributed to **every** label sharing that first character,
   **split evenly**. So on those two sets every held-out row whose chosen key begins with the
   shared character gets the two labels exactly equal (e.g. `major=minor=0.4999999983`);
   115/144 rows on test-04 and 87/144 rows on test-06 have a key-colliding initial (107 and 84
   of those at top≈0.5; test-06 has 85 top≈0.5 rows set-wide, one with a non-colliding key).
   That is the documented M1 limitation in `harness/gbnf.py` ("probability attribution when
   two labels share a first-character run").
3. The support-fit isotonic map (`cal-v1`) was fitted on `corpus-v2` labels
   `billing/other/sales/technical` (all distinct initials). Its map has a step
   **x ∈ [0.4364, 0.5347) → 0.1667** (its learned "top≈0.5 means ~17% accurate"). On the
   collision rows—which are **73.9%** (test-04, 115 rows) and **96.6%** (test-06, 87 rows)
   accurate by key—it predicts 0.1667. Reliability jumps from raw 0.048/0.122 to artifact
   0.279/0.366 (Brier decomposition, 10 bins), taking Brier from raw 0.2042→0.4412 and
   0.1901→0.4246. Those two per-set Δ-vs-raw breaches are what force the G5 FAIL.

## 2. Per-set evidence (held-out n=144; propagation to verdict confirmed)

| set | acc | Brier raw | A | T_i | top=0.5 rows | acc at 0.5 | A<0.3 rows | acc at A<0.3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| test-01 | 0.9583 | 0.0354 | 0.0436 | 0.0321 | 0 | — | 0 | — |
| test-02 | 0.8125 | 0.1812 | 0.1274 | 0.1259 | 0 | — | 0 | — |
| test-03 | 0.8194 | 0.1678 | 0.1015 | 0.1010 | 0 | — | 0 | — |
| **test-04** | 0.7778 | 0.2042 | **0.4412** | 0.1254 | **107** | **0.776** | 118 | 0.729 |
| test-05 | 0.8958 | 0.0962 | 0.0836 | 0.0780 | 0 | — | 0 | — |
| **test-06** | 0.9167 | 0.1901 | **0.4246** | 0.0683 | **85** | **0.953** | 91 | 0.923 |
| test-07 | 0.9236 | 0.0743 | 0.0838 | 0.0710 | 0 | — | 1 | 1.000 |
| test-08 | 0.7500 | 0.2329 | 0.1461 | 0.1185 | 0 | — | 0 | — |

Brier decomposition (reliability / resolution / uncertainty):

| set | raw rel / res | A rel / res | T_i rel / res | unc |
|---|---|---|---|---:|
| test-01 | 0.005 / 0.008 | 0.011 / 0.008 | 0.001 / 0.009 | 0.040 |
| test-02 | 0.033 / 0.003 | 0.014 / 0.039 | 0.018 / 0.043 | 0.152 |
| test-03 | 0.032 / 0.008 | 0.004 / 0.049 | 0.007 / 0.053 | 0.148 |
| **test-04** | 0.048 / 0.014 | **0.279** / 0.011 | 0.009 / 0.056 | 0.173 |
| test-05 | 0.011 / 0.006 | 0.009 / 0.020 | 0.002 / 0.016 | 0.093 |
| **test-06** | 0.122 / 0.006 | **0.366** / 0.019 | 0.007 / 0.012 | 0.076 |
| test-07 | 0.011 / 0.005 | 0.021 / 0.008 | 0.005 / 0.006 | 0.071 |
| test-08 | 0.064 / 0.016 | 0.034 / 0.074 | 0.007 / 0.075 | 0.188 |

Support-map transitions (exact): `x≥0.4364→0.1667`, `x≥0.5347→0.4583`, `x≥0.9782→0.5`,
`x≥0.9786→0.6316`, `x≥0.9991→0.6512`, `x≥0.99987→0.7143`, `x≥0.99989→0.8`,
`x≥0.99992→0.8553`, `x≥0.999997→0.9059`, `x≥0.999999999→1.0`.

Collision rows: on test-04 the chosen-key-first-char-collision group is 115 rows (acc 0.739),
the non-collision 29 rows (acc 0.931); on test-06 87 collision rows (acc 0.966) vs 57 others
(acc 0.842). (Non-tie collision rows have e.g. `major=minor=0.48, blocker=0.04` — the two
colliding labels are always exactly equal by construction.)

## 3. Validation λ and counterfactual

- Validation domain `val-02` (432 rows, acc 0.7384, raw Brier 0.2410) has **0 rows at top≈0.5
  and 0 first-char collisions**; across λ its Brier decreases monotonically 0.2410→0.1531, so
  the frozen grid selects **λ=1.0** (map fully applied). The single validation domain never
  sampled the collision regime.
- Exploratory λ-grid re-computation with the same rule (primary Brier, cluster bootstrap over 8
  sets, n=2000 seed=42) — **every λ in the frozen grid yields FAIL**:
  λ=0.0 agg CI [+0.0285,+0.0879] FAIL (aggregate lower bound > +0.02);
  λ=0.1 +0.0253 / FAIL (aggregate); λ=0.2 +0.0222 / FAIL (aggregate and raw guard);
  λ=0.3..1.0 / FAIL (per-set raw guard on test-04/06 fires; Δ-vs-raw lower bounds reach
  +0.035 on test-04 / +0.040 on test-06 at λ=0.3 and +0.19 at λ=1.0). So no post-hoc λ would
  have passed this corpus, and
  even raw (λ=0, S≡F) fails the aggregate lower-bound condition against T_i (+0.0285).

## 4. What-if the two collision sets were screened out (exploratory only; not permitted post hoc)

Six collision-free sets: mean Δ(S,T_i) +0.0099, cluster CI [+0.0033, +0.0179] (both bounds
inside ±0.02); all per-set T_i points ≤ +0.0276 (< +0.04 guard). But per-set Δ-vs-raw CI upper
bounds on test-01 (+0.0260) and test-07 (+0.0323) exceed +0.02 ⇒ rule gives **INCONCLUSIVE**,
not PASS. So removing the artifact does not manufacture a PASS on these 8 sets.

## 5. The same signature in G3 and G4 (read-only checks)

| experiment | set | colliding labels | held-out rows at key-colliding initial | acc on those rows | outcome |
|---|---|---|---:|---:|---|
| G3 | g3-03 | `policy`/`procedure` (`p`) | 105/144 (102 at 0.5) | 0.905 | catastrophic outlier +0.4485 Brier |
| G4 | test-04 | `respond_today`/`respond_later` (`r`) | 112/144 (106 at 0.5) | 0.607 | guard breach (+0.0543) |
| G4 | test-08 | `book_flight`/`book_hotel` (`b`) | 96/144 (96 at 0.5) | 1.000 | guard breach (+0.2400) |
| G5 | test-04 | `major`/`minor` (`m`) | 115/144 (107 at 0.5) | 0.739 | FAIL guard (+0.2370) |
| G5 | test-06 | `change`/`compensate` (`c`) | 87/144 (84 at 0.5) | 0.966 | FAIL guard (+0.2344) |

(G4 `test-06` acc 0.472 with no collision is a separate near-chance-set failure; the collision
pattern accounts for the largest guard breaches across all three experiments.)

The outcome numbers are point Brier deltas for each experiment's reported arm: G3 `g3-03`
artifact Δvs T_i +0.4485 (CI [+0.3904,+0.5062]); G4 headline D Δvs T_i +0.0543
[+0.0361,+0.0706] (test-04) and +0.2400 [+0.2125,+0.2675] (test-08); G5 headline S Δvs raw
+0.2370 [+0.1908,+0.2803] (test-04) and +0.2344 [+0.1883,+0.2774] (test-06), where the FAIL
trigger is the per-set raw CI lower > +0.02. The script prints both deltas and CIs for every
colliding set.

## 6. Reading and implications (no verdict changes; owner decides any next card)

- The G5 FAIL is real under the frozen rule and stands. Its **cause** is identified as a
  measurement artifact: a documented first-character probability-attribution limitation in the
  harness turned rows where the model was confident between two same-initial labels into
  apparent "top≈0.5" rows; the support-fit map learned from the distinct-initial support corpus
  maps that regime to 0.1667. The G5 screen (accuracy band and raw-Brier band computed on that
  distorted top probability) could not see it.
- Therefore G3/G4/G5 together are **not** clean evidence that "isotonic calibration cannot
  transfer". They are evidence that (a) the first-character attribution limitation must be
  screened or fixed before calibration-transfer claims, and (b) a single validation domain is
  not enough to pin λ across confidence regimes.
- If a future card is considered (G6-like): screen candidates for pairwise-disjoint label
  initials pre-freeze (or fix `harvest_probs` to attribute by full-label token likelihood);
  use ≥2 validation domains that cover distinct confidence regimes (here one regime: distinct
  initials); keep all other rules. G5 stays FAIL; no post-hoc rerun.

## 7. Limits and repro

- Exploratory; held-out n=144 per set; 8 test sets; synthetic agent-assisted corpora;
  no model calls; bootstrap conventions match the frozen evaluator (n=2000, seed=42;
  cluster over sets) except where marked "exploratory".
- Repro: `python3 calibration/g5/G5-DIAGNOSTIC-20261216.py` (read-only; prints map transitions,
  per-set table, decomposition, band accuracy, λ-grid counterfactual, six-set what-if, and
  G3/G4/G5 collision audit). `calibration/g5/g5diag-out.txt` is its output. All numbers quoted
  above are reproduced by that single command from committed files.

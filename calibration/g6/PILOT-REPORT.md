# G6 pilot capture and screen report (2026-12-19/20) — pre-freeze, no corpus decode

**Status: pilot screen complete; roster frozen. Corpus capture/freeze, scoring and verdict are
NOT authorized and NOT run; no verdict exists.**

Authorization: owner decision 2026-12-19 (original cap 1,560), plus four dated replacement
authorizations on 2026-12-19/20 (660 + 240 + 180 + 180), each recorded before its capture in
`calibration/g6/PILOT-PLAN.md`, `REPLACEMENT-PILOT-PLAN.md`,
`MIXED-VALIDATION-PILOT-PLAN.md`, `THIRD-ROUND-PILOT-PLAN.md`, and
`FOURTH-ROUND-PILOT-PLAN.md`. Per-candidate cap 60 throughout; no replacement headroom.
**Decisions spent: 2,820 / 2,820** across 47 candidates (26 original + 21 fresh replacement
candidates; 12 test, 11 fit, 24 validation), 60 dedicated pilot rows each:
1,560 + 660 + 240 + 180 + 180 = 2,820. Pinned local llama-server, localhost only, $0, server
stopped after the run.

Pinned inputs verified per capture and re-checked by `calibration/g6_screen.py`
(`umpire-g6-screen/0.1`, F-only): pin `qwen3-1.7b`, runner
`sha256:0f60e0483ee8aa39…`, GGUF `sha256:66a17017845b71fc…`, prompt template
`sha256:548522885e4736c1…`, seed 7, host `sha256:1e769fcd99223f5a`.

## Method

- F-only screening on the 60 dedicated pilot rows: raw accuracy and raw Brier of the top
  probability. Bands: test accuracy [0.55, 0.98] & raw Brier [0.02, 0.30]; fit accuracy
  (0.80, 0.98) strict; validation accuracy (0.70, 0.98) strict. Q1 Option A checks
  pairwise-distinct first-character label initials. No arm delta (A/D/S/T_i) was computed or
  consulted.
- Q2 validation regime tags (descriptive, from the same F-only capture): confident <= 6/60
  pilot rows with raw top probability < 0.95; mixed >= 15/60; otherwise unclassified.
- Selection rule frozen pre-decode (`PILOT-PLAN.md`): eligible only; fit first 4 eligible in
  ascending `set_id`; validation 2 slots, lowest-id eligible `confident` then lowest-id
  eligible `mixed` first, then ascending `set_id`; test first 8 eligible in ascending `set_id`;
  every non-selected candidate recorded under `dropped` with F-only stats, Q2 tag where
  applicable, and reason. `calibration/g6_roster.py check` reproduces the roster.
- Candidate pools: `calibration/g6_authoring.py --check` reports 47 candidates, 20,304 corpus
  rows + 2,820 pilot rows, globally disjoint labels/rows and Q1 distinct initials. Fresh
  candidates were authored fresh after each shortfall; no screened candidate was edited or
  re-piloted.

## Screening table (F-only: raw accuracy and raw Brier; validation Q2 tag with low-top count)

| candidate | role | accuracy | raw Brier | Q2 tag (low/60) | screen | roster |
|---|---|---|---|---|---|---|
| fit-01 | fit | 0.7833 | 0.1689 |  | ineligible | dropped |
| fit-02 | fit | 0.6000 | 0.4000 |  | ineligible | dropped |
| fit-03 | fit | 0.7667 | 0.1950 |  | ineligible | dropped |
| fit-04 | fit | 0.8833 | 0.1156 |  | eligible | selected |
| fit-05 | fit | 0.9500 | 0.0234 |  | eligible | selected |
| fit-06 | fit | 0.8000 | 0.1658 |  | ineligible | dropped |
| fit-07 | fit | 0.8667 | 0.1298 |  | eligible | selected |
| fit-08 | fit | 0.7333 | 0.2617 |  | ineligible | dropped |
| fit-09 | fit | 0.7167 | 0.2361 |  | ineligible | dropped |
| fit-10 | fit | 0.9667 | 0.0315 |  | eligible | selected |
| fit-11 | fit | 0.9167 | 0.0648 |  | eligible | dropped |
| val-01 | validation | 0.8500 | 0.1425 | unclassified (9/60) | eligible | dropped |
| val-02 | validation | 0.9000 | 0.0789 | unclassified (10/60) | eligible | dropped |
| val-03 | validation | 0.8500 | 0.1188 | unclassified (9/60) | eligible | dropped |
| val-04 | validation | 0.8000 | 0.1679 | confident (6/60) | eligible | selected |
| val-05 | validation | 0.7833 | 0.2119 | confident (3/60) | eligible | dropped |
| val-06 | validation | 0.8000 | 0.1888 | confident (2/60) | eligible | dropped |
| val-07 | validation | 1.0000 | 0.0002 | confident (2/60) | ineligible | dropped |
| val-08 | validation | 0.5167 | 0.4833 | confident (0/60) | ineligible | dropped |
| val-09 | validation | 1.0000 | 0.0000 | confident (0/60) | ineligible | dropped |
| val-10 | validation | 0.8333 | 0.1559 | confident (2/60) | eligible | dropped |
| val-11 | validation | 0.9667 | 0.0337 | confident (3/60) | eligible | dropped |
| val-12 | validation | 0.9167 | 0.0524 | unclassified (14/60) | eligible | dropped |
| val-13 | validation | 0.9667 | 0.0284 | confident (3/60) | eligible | dropped |
| val-14 | validation | 0.9833 | 0.0109 | confident (1/60) | ineligible | dropped |
| val-15 | validation | 0.8333 | 0.1643 | confident (0/60) | eligible | dropped |
| val-16 | validation | 0.7167 | 0.2430 | unclassified (8/60) | eligible | dropped |
| val-17 | validation | 0.8333 | 0.1147 | unclassified (14/60) | eligible | dropped |
| val-18 | validation | 0.3333 | 0.6620 | confident (1/60) | ineligible | dropped |
| val-19 | validation | 0.8333 | 0.1359 | confident (5/60) | eligible | dropped |
| val-20 | validation | 1.0000 | 0.0076 | confident (3/60) | ineligible | dropped |
| val-21 | validation | 0.7000 | 0.2572 | confident (6/60) | ineligible | dropped |
| val-22 | validation | 0.9667 | 0.0200 | confident (4/60) | eligible | dropped |
| val-23 | validation | 1.0000 | 0.0000 | confident (0/60) | ineligible | dropped |
| val-24 | validation | 0.8000 | 0.1536 | mixed (17/60) | eligible | selected |
| test-01 | test | 0.9167 | 0.0882 |  | eligible | selected |
| test-02 | test | 0.8500 | 0.1376 |  | eligible | selected |
| test-03 | test | 0.7833 | 0.1795 |  | eligible | selected |
| test-04 | test | 0.7833 | 0.1803 |  | eligible | selected |
| test-05 | test | 0.9167 | 0.0658 |  | eligible | selected |
| test-06 | test | 0.9333 | 0.0625 |  | eligible | selected |
| test-07 | test | 0.7833 | 0.2059 |  | eligible | selected |
| test-08 | test | 0.8000 | 0.1757 |  | eligible | selected |
| test-09 | test | 0.9500 | 0.0534 |  | eligible | dropped |
| test-10 | test | 0.7333 | 0.2274 |  | eligible | dropped |
| test-11 | test | 0.8000 | 0.1675 |  | eligible | dropped |
| test-12 | test | 0.8833 | 0.0817 |  | eligible | dropped |

Roster (frozen rule): `fit`: fit-04, fit-05, fit-07, fit-10 · `validation`: val-04
(confident), val-24 (mixed) · `test`: test-01…test-08. `calibration/g6/roster.json` sha256
`9b879caefa77acf2981ff35bbcf5bc75f7de786a9b3d57b0f1b3410399a98a2e`.

## Replacement history (all fresh authoring; no screened candidate edited or re-piloted)

- **First replacement (cap 660, commit `613893d`, captures `7e695d2`)**: original fit screened
  3/8 eligible (fit-04, fit-05, fit-07; fit-06 0.8000 exactly ineligible) and no eligible mixed
  validation candidate. Fresh `fit-09..11` + `val-07..14` authored
  (`fit-10`, `fit-11` eligible; `fit-09` 0.7167 ineligible). Validation added eligible
  val-10/11/13 (confident) but val-12 reached only 14/60 low-top rows (one short of the 15/60
  mixed tag).
- **Second replacement (cap 240, commit `0aaf7a7`, captures `abf2921`)**: fresh
  `val-15..18`; val-15 eligible (0/60 low), val-16 eligible (8/60), val-17 eligible (14/60 low,
  one short again), val-18 ineligible (0.3333).
- **Third replacement (cap 180, commit `968636e`, captures `5722478`)**: fresh
  `val-19..21`; val-19 eligible (5/60 low), val-20 ineligible (1.0000), val-21 ineligible
  (0.7000 exactly).
- **Fourth replacement (cap 180, commit `0c289df`, captures `aee5d72`)**: fresh
  `val-22..24`; val-22 eligible (4/60 low, confident), val-23 ineligible (1.0000), val-24
  eligible with **17/60 low-top rows, accuracy 0.8000** → the first eligible `mixed`
  validation candidate. Roster completed.
- All fresh candidates have fresh ids, 3-label vocabularies (globally disjoint from the support
  corpus and every other candidate), Q1 pairwise-distinct initials, and globally unique
  normalised rows; original 26 candidates' authored bytes were never changed after capture.

## Drops (33, all recorded in `roster.json` with F-only stats and reason)

- **Ineligible (14):** fit-01, fit-02, fit-03, fit-06 (0.8000 exactly outside strict fit band),
  fit-08, fit-09; val-07, val-08, val-09, val-14, val-18, val-20, val-21, val-23.
- **Eligible but not selected (19):** fit-11 (fit slots full); test-09, test-10, test-11,
  test-12 (test slots full); validation val-01, val-02, val-03, val-05, val-06, val-10, val-11,
  val-12, val-13, val-15, val-16, val-17, val-19, val-22 (validation coverage/ascending rule).
- Eligible validation tags: 9 confident, 6 unclassified, 1 mixed (entry: val-24). val-01/02/03
  are eligible but unclassified (9/10/9 low-top rows), so the lowest-id eligible confident is
  val-04 and the lowest-id eligible mixed is val-24.

## Selected regimes and limitations

- **Fit:** fit-04 0.8833 acc / 0.1156 Brier; fit-05 0.9500 / 0.0234; fit-07 0.8667 / 0.1298;
  fit-10 0.9667 / 0.0315. All inside strict `(0.80, 0.98)`. Limitation: fit-10 at 58/60
  (0.9667) is the highest admissible discrete accuracy under the strict `<0.98` band
  (59/60 = 0.9833 is excluded), and fit regimes remain narrow in accuracy (0.8667–0.9667).
- **Validation:** val-04 (confident): 0.8000 acc / 0.1679 Brier, 6/60 low-top rows;
  val-24 (mixed): 0.8000 acc / 0.1536 Brier, 17/60 low-top rows. Both inside strict
  `(0.70, 0.98)`; Q2 regime coverage met. Limitation: reaching the mixed tag required four
  replacement rounds (val-12 and val-17 each fell one row short at 14/60), and the selected
  validation accuracy pair is identical at 0.8000 with Brier 0.1536–0.1679.
- **Test:** test-01…test-08 selected; all 12 original test candidates eligible. Pilot data are
  F-only; no arm delta exists.

## Repro commands

```
python3 calibration/g6_authoring.py --check
for p in calibration/g6/pilot/*/screen.json; do
  python3 calibration/g6_screen.py check "$p" || exit 1
done
python3 calibration/g6_roster.py check calibration/g6/roster.json
bash tools/run-ci.sh
```

## Boundaries

Pilot rows are disjoint from the candidate corpora (ids and normalised texts) and never enter
any corpus, fit, validation or test set; `make_corpus_g6.py` and `spec/g6_eval.py` re-check this
at freeze/load. Corpus capture/freeze and scoring have **not** run; no verdict exists.
Whole-experiment corpus capture requires a separate owner authorization with decision caps;
corpus freeze follows that authorization so the manifest pins the owner-set caps. Claim ceiling
unchanged: synthetic agent-assisted single-author corpora (`blind-single-author`), screened-
regime claim only, no cost/safety/paging/model-quality claims, and no model-output determinism
claim beyond page-table derivation. No push.

# G7 pilot capture and screen report (2026-12-22/23) — stopped at 3,000-decision cap

**Status: pilot screen stopped at the owner cap; roster NOT complete and NOT frozen.
Corpus capture/freeze, scoring and verdict are NOT authorized and NOT run; no verdict or
`calibration/g7/roster.json` exists.**

Authorization: owner amended the pilot cap from `2,040` to **`3,000` decisions**
(50 candidates × 60 dedicated pilot rows: 29 initial + up to 21 fresh replacements) on
2026-12-22 (`5863b75`, recorded in `design/W9-G7-PREREG.md` and `calibration/g7/PILOT-PLAN.md`)
before any replacement decode. After the full 3,000 decisions were spent, two roster slots
remained short (one F-hard/mixed fit candidate and one V-mixed validation candidate). Asked to
authorize more decisions, the owner chose **“Stop at 3,000”** on 2026-12-23. No further model
call was made. **Decisions spent: 3,000 / 3,000** across 50 candidates (29 initial + 21 fresh
replacement candidates; 60 rows each). Pinned local llama-server, localhost only, $0, server
stopped after the run.

Pinned inputs verified per capture and re-checked by `calibration/g7_screen.py`
(`umpire-g7-screen/0.1`, F-only): pin `qwen3-1.7b`, runner
`sha256:0f60e0483ee8aa39…`, GGUF `sha256:66a17017845b71fc…`, prompt template
`sha256:548522885e4736c1…`, seed 7, host `sha256:1e769fcd99223f5a`. Every one of the 50
`screen.json` records passes `g7_screen.py check` (pin, hashes, recomputation and Q1).

## Method

- F-only screening on 60 dedicated pilot rows: raw accuracy and raw Brier of the top
  probability. Test: accuracy `[0.65, 0.97]` & raw Brier `[0.02, 0.28]`. Fit strata with
  priority `easy > hard_mixed > mid`: easy accuracy `[0.90, 0.98)` & low-top ≤ 6/60; mid
  accuracy `[0.80, 0.90)`; hard/mixed accuracy `[0.65, 0.80)` or accuracy `[0.72, 0.88)` &
  low-top ≥ 12/60. Validation regimes: easy accuracy `[0.90, 0.98)` & raw Brier `[0.02, 0.08]`;
  confident-mid accuracy `(0.75, 0.90)` & low-top ≤ 6/60; mixed accuracy `(0.70, 0.90)` &
  low-top ≥ 15/60. Low-top = raw top probability `< 0.95`.
- Q1 Option A: every label vocabulary has pairwise-distinct first-character initials.
- The descriptive overconfidence tag (`mean raw top - accuracy >= 0.03`) is recorded for every
  eligible candidate and is NOT an eligibility floor for the `M_platt36` headline.
- Selection rule frozen pre-decode (`PILOT-PLAN.md`): eligible only; fit 2 per stratum in
  ascending `set_id`; validation lowest-id eligible per regime; test lowest 10 eligible in
  ascending `set_id`; every non-selected candidate recorded under `dropped` with F-only stats
  and reason. No arm delta (A/D/Z/M/T_i) was computed or consulted.
- Candidate pools: `calibration/g7_authoring.py --check` reports 29 initial candidates
  (18,576 corpus rows + 1,740 pilot rows) and `--check --replacements` reports 21 fresh
  replacements (12,096 corpus rows + 1,260 pilot rows); labels/rows are globally disjoint and
  Q1 initials are distinct. No screened candidate was edited or re-piloted. Four unscreened
  fresh candidates (`val-10`, `val-11`, `fit-17`, `fit-18`) were revised before their first
  pilot decode (`21a079a`, `642642e`).

## Screening table (F-only: raw accuracy and raw Brier)

| candidate | role | accuracy | raw Brier | stratum / regime (low-top) or overconfidence tag | eligible |
|---|---|---|---|---|---|
| fit-01 | fit | 1.0000 | 0.0000 | none (low=0) | no |
| fit-02 | fit | 1.0000 | 0.0000 | none (low=0) | no |
| fit-03 | fit | 0.9833 | 0.0122 | none (low=1) | no |
| fit-04 | fit | 0.9833 | 0.0093 | none (low=1) | no |
| fit-05 | fit | 0.9833 | 0.0167 | none (low=0) | no |
| fit-06 | fit | 1.0000 | 0.0009 | none (low=1) | no |
| fit-07 | fit | 1.0000 | 0.0034 | none (low=2) | no |
| fit-08 | fit | 1.0000 | 0.0041 | none (low=2) | no |
| fit-09 | fit | 0.8667 | 0.1336 | mid (low=1) | yes |
| fit-10 | fit | 0.9667 | 0.0333 | easy (low=0) | yes |
| fit-11 | fit | 0.9667 | 0.0320 | easy (low=0) | yes |
| fit-12 | fit | 0.9000 | 0.0995 | easy (low=0) | yes |
| fit-13 | fit | 0.8833 | 0.1166 | mid (low=0) | yes |
| fit-14 | fit | 0.9167 | 0.0735 | easy (low=3) | yes |
| fit-15 | fit | 0.9000 | 0.0543 | none (low=13) | no |
| fit-16 | fit | 1.0000 | 0.0000 | none (low=0) | no |
| fit-17 | fit | 0.7333 | 0.1713 | hard_mixed (low=33) | yes |
| fit-18 | fit | 0.9500 | 0.0392 | easy (low=2) | yes |
| val-01 | validation | 0.9833 | 0.0167 | none (low=0) | no |
| val-02 | validation | 0.8333 | 0.1672 | confident_mid (low=1) | yes |
| val-03 | validation | 0.8000 | 0.1567 | none (low=11) | no |
| val-04 | validation | 1.0000 | 0.0000 | none (low=0) | no |
| val-05 | validation | 0.7667 | 0.2313 | confident_mid (low=2) | yes |
| val-06 | validation | 0.8667 | 0.1312 | confident_mid (low=1) | yes |
| val-07 | validation | 0.9667 | 0.0333 | easy (low=0) | yes |
| val-08 | validation | 1.0000 | 0.0000 | none (low=0) | no |
| val-09 | validation | 0.8833 | 0.0813 | none (low=7) | no |
| val-10 | validation | 0.8667 | 0.1094 | none (low=7) | no |
| val-11 | validation | 0.6667 | 0.3316 | none (low=0) | no |
| test-01 | test | 0.9833 | 0.0083 | not_overconfident | no |
| test-02 | test | 0.9833 | 0.0129 | not_overconfident | no |
| test-03 | test | 1.0000 | 0.0000 | not_overconfident | no |
| test-04 | test | 0.9667 | 0.0318 | overconfident | yes |
| test-05 | test | 0.9667 | 0.0337 | overconfident | yes |
| test-06 | test | 0.8833 | 0.0995 | overconfident | yes |
| test-07 | test | 0.9667 | 0.0304 | not_overconfident | yes |
| test-08 | test | 0.9833 | 0.0047 | not_overconfident | no |
| test-09 | test | 0.9833 | 0.0166 | not_overconfident | no |
| test-10 | test | 0.8500 | 0.1311 | overconfident | yes |
| test-11 | test | 0.9167 | 0.0427 | overconfident | yes |
| test-12 | test | 1.0000 | 0.0003 | not_overconfident | no |
| test-13 | test | 0.9000 | 0.0858 | overconfident | yes |
| test-14 | test | 1.0000 | 0.0000 | not_overconfident | no |
| test-15 | test | 0.9833 | 0.0239 | not_overconfident | no |
| test-16 | test | 0.9833 | 0.0144 | not_overconfident | no |
| test-17 | test | 0.9833 | 0.0144 | not_overconfident | no |
| test-18 | test | 1.0000 | 0.0000 | not_overconfident | no |
| test-19 | test | 0.9667 | 0.0330 | overconfident | yes |
| test-20 | test | 0.9167 | 0.0820 | overconfident | yes |
| test-21 | test | 0.9167 | 0.0645 | overconfident | yes |

## Outcome and shortfall

- **Totals:** 50 candidates screened, 3,000/3,000 decisions; **22 eligible / 28 ineligible**.
  - Fit: **8 eligible** — easy: fit-10, fit-11, fit-12, fit-14, fit-18; mid: fit-09, fit-13;
    hard/mixed: fit-17.
  - Validation: **4 eligible** — easy: val-07; confident-mid: val-02, val-05, val-06; mixed:
    **none**.
  - Test: **10 eligible** — test-04, test-05, test-06, test-07, test-10, test-11, test-13,
    test-19, test-20, test-21.
- **Shortfall:** `calibration/g7_roster.py report` refuses with
  `fit stratum 'hard_mixed': 1 eligible candidate(s), need 2`. The validation roster also
  cannot be filled because no `mixed` candidate is eligible (best near-miss: val-03 accuracy
  0.8000 with 11/60 low-top rows, one short of the 15/60 mixed threshold; val-09 and val-10
  each had 7/60 low-top; val-11 accuracy 0.6667 was below the mixed minimum; fit-15 at
  accuracy 0.9000 with 13/60 low-top missed every fit band; fit-18 was eligible as easy, not
  hard/mixed).
- **If the roster rule were applied now**, the filled slots would be fit-10/fit-11 (easy),
  fit-09/fit-13 (mid), val-07 (easy), val-02 (confident-mid), and all 10 test slots; fit-17
  fills only 1 of 2 hard/mixed slots, and validation has no mixed candidate. Eligible
  non-selected candidates are fit-12, fit-14, fit-18 (easy slots full) and val-05, val-06
  (confident-mid slot full). **No `roster.json` was written and no roster is frozen.**
- **Replacement history:** 21 fresh replacements across four batches — first 7
  (`fit-10..14`, `val-07..08`), first test batch 5 (`test-15..19`), second fit/validation batch 5
  (`fit-15..16`, `val-09..11`), final 4 (`fit-17..18`, `test-20..21`). All have fresh ids,
  globally disjoint labels/rows, and Q1 distinct initials. All 60-row pilots are complete;
  partial captures were resumed with `--resume` under the identical pin (zero re-spend).
- **Consequence:** corpus freeze/capture (`calibration/g7/CAPTURE-PLAN.md`, manifest, corpus
  decode, scoring) has NOT run and cannot start without a separate owner corpus cap; the
  shortfall above is the pre-freeze status to report.

## Repro commands

```
python3 calibration/g7_authoring.py --check
python3 calibration/g7_authoring.py --check --replacements
for p in calibration/g7/pilot/*/screen.json; do
  python3 calibration/g7_screen.py check "$p" || exit 1
done
python3 - <<'PY'
import json, pathlib
r = [json.loads(p.read_text()) for p in pathlib.Path("calibration/g7/pilot").glob("*/screen.json")]
print(len(r), sum(x["stats"]["n"] for x in r), sum(x["stats"]["decoded"] for x in r),
      sum(x["eligible"] for x in r))
PY
python3 calibration/g7_roster.py report   # exits 1: fit hard_mixed 1 eligible, need 2
bash tools/run-ci.sh
python3 tools/ci-rehearsal.py
```

## Boundaries and claim ceiling

Synthetic agent-assisted single-author corpora (`blind-single-author`), screened-regime claim
only; no cost, cost-saving, paging-quality, model-quality, safety or model-output determinism
claim beyond page-table derivation. Frozen G3–G6 artefacts, corpora and verdicts remain
untouched. No corpus decode, no freeze, no verdict, no push.

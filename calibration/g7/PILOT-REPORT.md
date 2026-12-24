# G7 pilot capture and screen report (2026-12-22/24) — roster complete and frozen

**Status: pre-freeze pilot screen COMPLETE at 5,100 / 5,400 owner-authorized decisions; roster
COMPLETE and FROZEN in `calibration/g7/roster.json`
(`sha256:05568b64f3625c4c…`). No corpus decode, corpus freeze, scoring or verdict has run:
`calibration/g7/CAPTURE-PLAN.md` does not exist and whole-experiment corpus capture requires
a separate owner cap (`design/W9-G7-PREREG.md` §7).**

Authorization trail (owner decisions recorded in `design/W9-G7-PREREG.md` and
`calibration/g7/PILOT-PLAN.md` before each further decode): initial cap `2,040`; amended to
`3,000` (`5863b75`), `3,240` (`741dbbf`), `3,480` (`6674b72`), `3,960` (`2fc06f1`; arithmetic
correction `d62ef5a`), `4,200` (`da9dbdd`), `4,440` (`02bbaa7`), `4,680` (`a5499c0`), `4,920`
(`9f2ac7e`), and finally **`5,400` decisions** (`0db30f1`, eighth post-cap amendment,
2026-12-24: up to 90 candidates = 29 initial + 61 fresh replacements, 60 dedicated pilot rows
each). At the 3,000-decision stop the owner first chose "Stop at 3,000" (2026-12-23); after
each later cap exhaustion the owner authorized the next increment. The roster filled on the
56th fresh replacement (`val-41`), so the run stopped at **5,100 decisions across 85
candidates** (29 initial + 56 fresh; 15 candidates / 300 decisions of cap headroom unused).
Pinned local `qwen3-1.7b` (`runner sha256:0f60e0483ee8aa39…`, GGUF
`sha256:66a17017845b71fc…`, template `sha256:548522885e4736c1…`, seed 7, host
`sha256:1e769fcd99223f5a`), localhost only, $0; server stopped after the run.

Every one of the 85 `screen.json` records passes `calibration/g7_screen.py check` (pin, hashes,
recomputation and Q1 Option A). Every capture is 60/60 complete. All candidate pools are
globally disjoint: initial pool `--check` reports 29 candidates (18,576 corpus rows + 1,740
pilot rows); replacement pool `--check --replacements` reports 56 fresh candidates (27,216
corpus rows + 3,360 pilot rows); no screened candidate was edited or re-piloted.

## Method

- F-only screening on 60 dedicated pilot rows: raw accuracy and raw Brier of the top
  probability. Test: accuracy `[0.65, 0.97]` & raw Brier `[0.02, 0.28]`. Fit strata with
  priority `easy > hard_mixed > mid`: easy accuracy `[0.90, 0.98)` & low-top <= 6/60; mid
  accuracy `[0.80, 0.90)`; hard_mixed accuracy `[0.65, 0.80)` or accuracy `[0.72, 0.88)` &
  low-top >= 12/60. Validation regimes: easy accuracy `[0.90, 0.98)` & raw Brier `[0.02, 0.08]`;
  confident-mid accuracy `(0.75, 0.90)` & low-top <= 6/60; mixed accuracy `(0.70, 0.90)` &
  low-top >= 15/60. Low-top = raw top probability `< 0.95`.
- Q1 Option A: every 3-label vocabulary has pairwise-distinct first-character initials.
- The descriptive overconfidence tag (`mean raw top - accuracy >= 0.03`) is recorded for every
  test candidate and is NOT an eligibility floor for the `M_platt36` headline.
- Selection rule frozen pre-decode (`PILOT-PLAN.md`): eligible only; fit 2 per stratum in
  ascending `set_id`; validation lowest-id eligible per regime; test lowest 10 eligible in
  ascending `set_id`; every non-selected candidate recorded under `dropped` with F-only stats
  and reason. No arm delta (A/D/Z/M/T_i) was computed or consulted.
- Pre-pilot revisions of unscreened candidates (`val-10`, `val-11`, `fit-17`, `fit-18`) were
  committed before their first decode (`21a079a`, `642642e`); part/finished captures were
  resumed with `--resume` under the identical pin (zero re-spend). No screened candidate was
  edited.

## Screening table (F-only: raw accuracy and raw Brier)

| candidate | role | accuracy | raw Brier | low-top | stratum / regime / tag | eligible |
|---|---|---:|---:|---:|---|---|
| fit-01 | fit | 1.0000 | 0.0000 | 0/60 | none | no |
| fit-02 | fit | 1.0000 | 0.0000 | 0/60 | none | no |
| fit-03 | fit | 0.9833 | 0.0122 | 1/60 | none | no |
| fit-04 | fit | 0.9833 | 0.0093 | 1/60 | none | no |
| fit-05 | fit | 0.9833 | 0.0167 | 0/60 | none | no |
| fit-06 | fit | 1.0000 | 0.0009 | 1/60 | none | no |
| fit-07 | fit | 1.0000 | 0.0034 | 2/60 | none | no |
| fit-08 | fit | 1.0000 | 0.0041 | 2/60 | none | no |
| fit-09 | fit | 0.8667 | 0.1336 | 1/60 | mid | yes |
| fit-10 | fit | 0.9667 | 0.0333 | 0/60 | easy | yes |
| fit-11 | fit | 0.9667 | 0.0320 | 0/60 | easy | yes |
| fit-12 | fit | 0.9000 | 0.0995 | 0/60 | easy | yes |
| fit-13 | fit | 0.8833 | 0.1166 | 0/60 | mid | yes |
| fit-14 | fit | 0.9167 | 0.0735 | 3/60 | easy | yes |
| fit-15 | fit | 0.9000 | 0.0543 | 13/60 | none | no |
| fit-16 | fit | 1.0000 | 0.0000 | 0/60 | none | no |
| fit-17 | fit | 0.7333 | 0.1713 | 33/60 | hard_mixed | yes |
| fit-18 | fit | 0.9500 | 0.0392 | 2/60 | easy | yes |
| fit-19 | fit | 1.0000 | 0.0058 | 4/60 | none | no |
| fit-20 | fit | 1.0000 | 0.0000 | 0/60 | none | no |
| fit-21 | fit | 0.5833 | 0.3877 | 9/60 | none | no |
| fit-22 | fit | 1.0000 | 0.0000 | 0/60 | none | no |
| fit-23 | fit | 0.7333 | 0.2555 | 1/60 | hard_mixed | yes |
| test-01 | test | 0.9833 | 0.0083 | 1/60 | not_overconfident | no |
| test-02 | test | 0.9833 | 0.0129 | 1/60 | not_overconfident | no |
| test-03 | test | 1.0000 | 0.0000 | 0/60 | not_overconfident | no |
| test-04 | test | 0.9667 | 0.0318 | 0/60 | overconfident | yes |
| test-05 | test | 0.9667 | 0.0337 | 1/60 | overconfident | yes |
| test-06 | test | 0.8833 | 0.0995 | 6/60 | overconfident | yes |
| test-07 | test | 0.9667 | 0.0304 | 3/60 | not_overconfident | yes |
| test-08 | test | 0.9833 | 0.0047 | 1/60 | not_overconfident | no |
| test-09 | test | 0.9833 | 0.0166 | 0/60 | not_overconfident | no |
| test-10 | test | 0.8500 | 0.1311 | 6/60 | overconfident | yes |
| test-11 | test | 0.9167 | 0.0427 | 8/60 | overconfident | yes |
| test-12 | test | 1.0000 | 0.0003 | 1/60 | not_overconfident | no |
| test-13 | test | 0.9000 | 0.0858 | 6/60 | overconfident | yes |
| test-14 | test | 1.0000 | 0.0000 | 0/60 | not_overconfident | no |
| test-15 | test | 0.9833 | 0.0239 | 2/60 | not_overconfident | no |
| test-16 | test | 0.9833 | 0.0144 | 1/60 | not_overconfident | no |
| test-17 | test | 0.9833 | 0.0144 | 2/60 | not_overconfident | no |
| test-18 | test | 1.0000 | 0.0000 | 0/60 | not_overconfident | no |
| test-19 | test | 0.9667 | 0.0330 | 0/60 | overconfident | yes |
| test-20 | test | 0.9167 | 0.0820 | 3/60 | overconfident | yes |
| test-21 | test | 0.9167 | 0.0645 | 8/60 | overconfident | yes |
| val-01 | validation | 0.9833 | 0.0167 | 0/60 | none | no |
| val-02 | validation | 0.8333 | 0.1672 | 1/60 | confident_mid | yes |
| val-03 | validation | 0.8000 | 0.1567 | 11/60 | none | no |
| val-04 | validation | 1.0000 | 0.0000 | 0/60 | none | no |
| val-05 | validation | 0.7667 | 0.2313 | 2/60 | confident_mid | yes |
| val-06 | validation | 0.8667 | 0.1312 | 1/60 | confident_mid | yes |
| val-07 | validation | 0.9667 | 0.0333 | 0/60 | easy | yes |
| val-08 | validation | 1.0000 | 0.0000 | 0/60 | none | no |
| val-09 | validation | 0.8833 | 0.0813 | 7/60 | none | no |
| val-10 | validation | 0.8667 | 0.1094 | 7/60 | none | no |
| val-11 | validation | 0.6667 | 0.3316 | 0/60 | none | no |
| val-12 | validation | 0.8333 | 0.1239 | 11/60 | none | no |
| val-13 | validation | 0.9667 | 0.0309 | 5/60 | easy | yes |
| val-14 | validation | 0.5833 | 0.3554 | 16/60 | none | no |
| val-15 | validation | 1.0000 | 0.0005 | 2/60 | none | no |
| val-16 | validation | 0.8833 | 0.0974 | 8/60 | none | no |
| val-17 | validation | 1.0000 | 0.0000 | 0/60 | none | no |
| val-18 | validation | 1.0000 | 0.0053 | 5/60 | none | no |
| val-19 | validation | 0.7667 | 0.2077 | 8/60 | none | no |
| val-20 | validation | 0.6167 | 0.3647 | 3/60 | none | no |
| val-21 | validation | 0.6333 | 0.2311 | 25/60 | none | no |
| val-22 | validation | 0.8333 | 0.1476 | 11/60 | none | no |
| val-23 | validation | 0.8000 | 0.1967 | 7/60 | none | no |
| val-24 | validation | 0.5500 | 0.2821 | 27/60 | none | no |
| val-25 | validation | 0.8333 | 0.1510 | 7/60 | none | no |
| val-26 | validation | 1.0000 | 0.0000 | 0/60 | none | no |
| val-27 | validation | 0.7333 | 0.2325 | 11/60 | none | no |
| val-28 | validation | 0.6667 | 0.1977 | 16/60 | none | no |
| val-29 | validation | 0.7167 | 0.2828 | 0/60 | none | no |
| val-30 | validation | 1.0000 | 0.0000 | 0/60 | none | no |
| val-31 | validation | 1.0000 | 0.0000 | 0/60 | none | no |
| val-32 | validation | 0.7167 | 0.2830 | 0/60 | none | no |
| val-33 | validation | 0.7833 | 0.1731 | 9/60 | none | no |
| val-34 | validation | 0.8000 | 0.1887 | 8/60 | none | no |
| val-35 | validation | 0.5333 | 0.3578 | 23/60 | none | no |
| val-36 | validation | 0.9667 | 0.0312 | 17/60 | easy | yes |
| val-37 | validation | 0.8333 | 0.1680 | 1/60 | confident_mid | yes |
| val-38 | validation | 0.5500 | 0.4190 | 5/60 | none | no |
| val-39 | validation | 0.8333 | 0.1473 | 3/60 | confident_mid | yes |
| val-40 | validation | 0.6667 | 0.3333 | 0/60 | none | no |
| val-41 | validation | 0.8167 | 0.1228 | 16/60 | mixed | yes |

## Outcome

- **Totals:** 85 candidates screened, **5,100 decisions** spent; **28 eligible / 57
  ineligible**. The roster selects 19 candidates (6 fit + 3 validation + 10 test); 66
  candidates are recorded under `dropped` (57 ineligible + 9 eligible but not selected).
- **Fit (23 candidates; 9 eligible, 14 ineligible):** selected by ascending `set_id` at 2 per
  stratum: easy **fit-10** (0.9667 acc / 0.0333 Brier, 0 low-top) and **fit-11** (0.9667 /
  0.0320, 0 low-top); mid **fit-09** (0.8667 / 0.1336, 1 low-top) and **fit-13** (0.8833 /
  0.1166, 0 low-top); hard_mixed **fit-17** (0.7333 / 0.1713, 33 low-top) and **fit-23**
  (0.7333 / 0.2555, 1 low-top). Eligible not selected: fit-12, fit-14, fit-18 (easy slots
  full).
- **Validation (41 candidates; 9 eligible, 32 ineligible):** selected lowest-id eligible per
  regime: easy **val-07** (0.9667 / 0.0333, 0 low-top); confident_mid **val-02** (0.8333 /
  0.1672, 1 low-top); mixed **val-41** (0.8167 / 0.1228, **16/60 low-top**; the first eligible
  mixed candidate, authored as the 56th fresh replacement). Eligible not selected: val-05,
  val-06, val-13, val-36, val-37, val-39 (respective regime slots full). Near misses included
  val-22 (0.8333 / 11 low-top), val-12 (0.8333 / 11), val-03 (0.8000 / 11), and val-28/val-14
  (16/60 low-top but accuracy 0.6667/0.5833 below the mixed floor); val-36 was eligible only as
  easy (0.9667, 17 low-top) and val-37/val-39 only as confident_mid.
- **Test (21 candidates; exactly 10 eligible, 11 ineligible):** selected all 10 eligible in
  ascending `set_id`: test-04, test-05, test-06, test-07, test-10, test-11, test-13, test-19,
  test-20, test-21. Descriptive pilot tags on selected test sets: 9 overconfident, 1 not
  overconfident (test-07); not an eligibility floor.
- **Shortfall:** none. `calibration/g7_roster.py check calibration/g7/roster.json` reports
  `OK — calibration/g7/roster.json reproduces (10 test / 6 fit / 3 validation)`. Roster file
  sha256 `05568b64f3625c4cc9e87b6ad373ac005d46ba95ddb44fd5db7bb5823313d5cd`.

## Realized test-roster scope (recorded 2026-12-24)

- All 10 selected test sets lie in the high-accuracy/high-confidence corner: pilot accuracy
  **0.8500–0.9667**, raw Brier **0.0304–0.1311**. The 11 ineligible test candidates all failed
  the pre-registered upper bounds: accuracy **0.9833–1.0000**, raw Brier **0.0000–0.0239**
  (`< 0.024`).
- The pre-registered test band (accuracy `[0.65, 0.97]`, raw Brier `[0.02, 0.28]`) is
  therefore wider than the realized roster: G7 contains **no mid- or low-accuracy test set**.
  Any G7 PASS / INCONCLUSIVE / FAIL statement is scoped to this high-accuracy/high-confidence
  corner of the screened regime and does not speak to mid- or low-accuracy test sets.
- Analytical implication (not measured; no arm delta computed or consulted): on these easy
  sets raw top probability is already close to `T_i`, so the headline condition
  `CI_upper(mean Δ(X, raw)) <= 0.00` is expected to be the comparatively tight/binding
  constraint relative to the Δ-vs-`T_i` conditions.

## Replacement history

- **Initial round (under cap 3,000): 21 fresh replacements** in four batches: 7
  (`d44d176`: fit-10..14, val-07..08), 5 test (`90cff4c`: test-15..19), 5 (`77345f3`:
  fit-15..16, val-09..11), 4 (`d37b7b9`: fit-17..18, test-20..21).
- **Post-cap rounds:** cap 3,240: fit-19, val-12 (`98c05aa`), fit-20, val-13 (`7e8a449`);
  cap 3,480: fit-21, val-14 (`2801b40`), fit-22, val-15 (`1cdc289`); cap 3,960: fit-23,
  val-16 (`88c67be`), val-17 (`c8a388d`), val-18 (`4ce0374`), val-19 (`e8ca40c`), val-20
  (`d53e63a`), val-21 (`7aa1048`), val-22 (`875b2bc`); cap 4,200: val-23 (`167dbcb`), val-24
  (`9a96f81`), val-25 (`f0b455c`), val-26 (`ee2a6e3`); cap 4,440: val-27 (`e3fb8e0`), val-28
  (`9a8eb9e`), val-29 (`5bf3e96`), val-30 (`4e7ee9a`); cap 4,680: val-31 (`0151d83`), val-32
  (`cac5765`), val-33 (`55c5324`), val-34 (`87b6280`); cap 4,920: val-35 (`1a11a25`), val-36
  (`9108625`), val-37 (`fa49b30`), val-38 (`41cbd05`); cap 5,400: val-39 (`11f9daa`), val-40
  (`5a99837`), val-41 (`eb861c6`). All 56 have fresh ids, globally disjoint 3-label
  vocabularies/rows, and Q1 pairwise-distinct initials; 5 fresh candidate slots of the 5,400
  cap remain unused.
- Screening commits are in the G7 pilot trail (`6599961` through `7d14a04`; cap amendments
  `5863b75`, `741dbbf`, `6674b72`, `2fc06f1`, `d62ef5a`, `da9dbdd`, `02bbaa7`, `a5499c0`,
  `9f2ac7e`, `0db30f1`). The prior 3,000-stop record is
  `reports/RR-W9G7PILOT-20261223.md`; final record is
  `reports/RR-W9G7PILOT-20261224.md`.

## Consequence and boundaries

- Roster is complete and frozen in `calibration/g7/roster.json`; the selection rule is frozen
  there and in `PILOT-PLAN.md`. This does NOT authorize corpus work. No corpus decode, corpus
  freeze (`calibration/g7/manifest.json` not written), scoring or verdict has run; a separate
  owner-authorized `calibration/g7/CAPTURE-PLAN.md` is required before the first corpus decode.
- Pilot rows never enter corpora; `make_corpus_g7.py` and the offline evaluator re-check
  pilot/corpus disjointness at build/load. Frozen G3–G6 artefacts, corpora and verdicts remain
  untouched. No push.
- Claim ceiling: synthetic agent-assisted single-author corpora (`blind-single-author`),
  screened-regime claim only; no cost/saving, paging-quality, model-quality, safety or
  model-output determinism claim beyond page-table derivation.

## Repro commands

```
python3 calibration/g7_authoring.py --check
python3 calibration/g7_authoring.py --check --replacements
for p in calibration/g7/pilot/*/screen.json; do
  python3 calibration/g7_screen.py check "$p" || exit 1
done
python3 -c 'import json,pathlib; r=[json.loads(p.read_text()) for p in pathlib.Path("calibration/g7/pilot").glob("*/screen.json")]; print(len(r), sum(x["stats"]["n"] for x in r), sum(x["stats"]["decoded"] for x in r), sum(x["eligible"] for x in r))'
python3 -c 'import json,pathlib; xs=[json.loads(p.read_text()) for p in pathlib.Path("calibration/g7/pilot").glob("test-*/screen.json")]; [print(e, len(s), min(x["accuracy"] for x in s), max(x["accuracy"] for x in s), min(x["raw_brier"] for x in s), max(x["raw_brier"] for x in s)) for e in (True,False) for s in [[x["stats"] for x in xs if x["eligible"] is e]]]'
python3 calibration/g7_roster.py check calibration/g7/roster.json
python3 calibration/g7_roster.py report
sha256sum calibration/g7/roster.json
bash tools/run-ci.sh
python3 tools/ci-rehearsal.py
```

Expected census output: `85 5100 5100 28`.

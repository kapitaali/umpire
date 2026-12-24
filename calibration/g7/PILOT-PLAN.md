# G7 pilot capture plan (frozen before decode; amended through 2026-12-24 before each further decode)

Status: **owner-authorized 2026-12-22, cap amended through 2026-12-24**, pilot stage only. No corpus
decode, corpus freeze, roster selection beyond the rule below, or scoring is authorized by this
file.

## Authorization

- Owner decision 2026-12-22: **pilot cap amended to 3,000 decisions** (originally 2,040; amended
  pre-freeze after the initial fit/validation screens left the roster short, before any
  replacement decode), covering up to 50 candidates x 60 dedicated pilot rows: the 29 committed
  initial candidates (14 test, 9 fit, 6 validation) plus up to **21 fresh replacement candidates**
  when any fit stratum, validation regime or test slot is short. Per-candidate cap: **60
  decisions**.
- Owner decision 2026-12-23: after the 3,000/3,000 cap was spent and the owner first chose "Stop
  at 3,000", the roster remained two slots short (one F-hard/mixed fit, one V-mixed validation).
  The owner authorized a further **240 decisions**, amending the pilot cap to **3,240 decisions**
  covering up to **54 candidates x 60 dedicated pilot rows**: the 29 initial candidates plus up
  to **25 fresh replacement candidates**. The 240-decision increment is for fresh candidates
  only; no screened candidate may be edited or re-piloted.
- Owner decision 2026-12-23 (second amendment): after 3,240/3,240 decisions the roster was still
  short the same two slots (`fit-20` ineligible, `val-13` eligible only as V-easy), so the owner
  authorized a further **240 decisions**, amending the pilot cap to **3,480 decisions** covering
  up to **58 candidates x 60 dedicated pilot rows**: the 29 initial candidates plus up to **29
  fresh replacement candidates**. The increment is for fresh candidates only; no screened
  candidate may be edited or re-piloted.
- Owner decision 2026-12-23 (third amendment): after 3,480/3,480 decisions the roster was still
  short the same two slots (`fit-22` and `val-15` both 1.0000 ineligible), so the owner
  authorized a further **480 decisions**, amending the pilot cap to **3,960 decisions** covering
  up to **66 candidates x 60 dedicated pilot rows**: the 29 initial candidates plus up to **37
  fresh replacement candidates**. The increment is for fresh candidates only; no screened
  candidate may be edited or re-piloted.
- Owner decision 2026-12-23 (fourth amendment): after 3,960/3,960 decisions fit and test were
  filled; validation mixed remained short (`val-22` 0.8333 accuracy but 11/60 low-top, need
  >= 15/60), so the owner authorized a further **240 decisions**, amending the pilot cap to
  **4,200 decisions** covering up to **70 candidates x 60 dedicated pilot rows**: the 29 initial
  candidates plus up to **41 fresh replacement candidates**. The increment is for fresh
  candidates only; no screened candidate may be edited or re-piloted.
- Owner decision 2026-12-23 (fifth amendment): after 4,200/4,200 decisions the roster was still
  short only the validation mixed slot (`val-26` 1.0000; `val-22` nearest with 0.8333 accuracy
  and 11/60 low-top), so the owner authorized a further **240 decisions**, amending the pilot
  cap to **4,440 decisions** covering up to **74 candidates x 60 dedicated pilot rows**: the 29
  initial candidates plus up to **45 fresh replacement candidates**. The increment is for fresh
  candidates only; no screened candidate may be edited or re-piloted.
- Owner decision 2026-12-23 (sixth amendment): after 4,440/4,440 decisions the roster was still
  short only the validation mixed slot (`val-30` 1.0000; `val-28` 0.6667 with 16/60 low-top;
  `val-22` nearest accuracy 0.8333 with 11/60 low-top), so the owner authorized a further
  **240 decisions**, amending the pilot cap to **4,680 decisions** covering up to **78
  candidates x 60 dedicated pilot rows**: the 29 initial candidates plus up to **49 fresh
  replacement candidates**. The increment is for fresh candidates only; no screened candidate
  may be edited or re-piloted.
- Owner decision 2026-12-24 (seventh amendment, after shutdown/resume): after 4,680/4,680
  decisions fit and test were filled; only validation mixed remained short (`val-34` 0.8000
  accuracy, 12 errors, but 8/60 low-top; `val-22` nearest 0.8333/11), so the owner authorized a
  further **240 decisions**, amending the pilot cap to **4,920 decisions** covering up to **82
  candidates x 60 dedicated pilot rows**: the 29 initial candidates plus up to **53 fresh
  replacement candidates**. The increment is for fresh candidates only; no screened candidate
  may be edited or re-piloted.
- Owner decision 2026-12-24 (eighth amendment): after 4,920/4,920 decisions fit and test were
  filled; validation mixed remained short (`val-36` eligible only as V-easy, `val-37` only
  V-confident-mid, `val-38` ineligible), so the owner authorized a further **480 decisions**,
  amending the pilot cap to **5,400 decisions** covering up to **90 candidates x 60 dedicated
  pilot rows**: the 29 initial candidates plus up to **61 fresh replacement candidates**. The
  increment is for fresh candidates only; no screened candidate may be edited or re-piloted.
- Replacement candidates must be authored fresh with new ids and disjoint labels/rows; a
  screened-out candidate is never edited and re-piloted into eligibility (prereg section 4.1).
  Unused replacement headroom is not transferred to corpora.
- Whole-experiment corpus authoring/freeze/capture and scoring are **not** authorized here; they
  need a separate owner cap after the roster freeze (prereg section 7).

## Pinned inputs (prereg section 3.1)

- pin `qwen3-1.7b`: runner `sha256:0f60e0483ee8aa39...`, GGUF `sha256:66a17017845b71fc...`,
  prompt template `sha256:548522885e4736c1...`, greedy sampling, local llama-server
  `127.0.0.1:8081`, seed 7, host `sha256:1e769fcd99223f5a`, `$0` CPU-only.
- Candidates: `calibration/g7/<role>/<set_id>/authoring.json` generated by
  `calibration/g7_authoring.py`; pilot files `calibration/g7/pilot/<set_id>/pilot.jsonl` with
  exactly 60 rows each, built by `calibration/make_corpus_g7.py build` from those authoring
  files; disjoint pilot/corpus rows and Q1 Option A pairwise-distinct initials are verified
  there. Authorship is synthetic agent-assisted single-author (`blind-single-author`, A4
  provenance visible, not verified).
- Screen tool of record: `calibration/g7_screen.py` (`umpire-g7-screen/0.1`), F-only, with Q1
  pairwise-distinct-initial fields, fit-stratum priority `easy > hard_mixed > mid`, validation
  regimes, and the descriptive overconfidence tag.
- Roster tool of record: `calibration/g7_roster.py` (`umpire-g7-roster/0.1`).

## Capture procedure

First generate and build (no model calls):

```
python3 calibration/g7_authoring.py
for s in fit/fit-0{1..9} validation/val-0{1..6} test/test-{01..14}; do
  python3 calibration/make_corpus_g7.py build --set calibration/g7/$s/authoring.json
done
```

For each candidate, in ascending `set_id` order (initial 29: fit-01..fit-09, val-01..val-06,
test-01..test-14; fresh replacements only if the roster is short):

```
python3 calibration/capture.py \
  --corpus calibration/g7/pilot/<set_id>/pilot.jsonl \
  --ledger calibration/g7/pilot/<set_id>/pilot.ledger.jsonl \
  --records calibration/g7/pilot/<set_id>/pilot.records.jsonl \
  --raw calibration/g7/pilot/<set_id>/pilot.raw.jsonl \
  --page-table calibration/g7/pilot/<set_id>/pilot.page-table.json \
  --meta calibration/g7/pilot/<set_id>/pilot.meta.json
python3 calibration/g7_screen.py write calibration/g7/pilot/<set_id>/screen.json \
  --role <fit|validation|test> \
  --pilot calibration/g7/pilot/<set_id>/pilot.jsonl \
  --capture calibration/g7/pilot/<set_id>/pilot.raw.jsonl \
  --meta calibration/g7/pilot/<set_id>/pilot.meta.json
```

Stop conditions: pin/hash drift aborts the candidate (screen tool refuses); a stopped capture
may `--resume` under the identical pin without re-spending decoded rows; total decoded pilots
must stay <= 5,400. Start the pinned server with `scripts/start-llama-server.sh` and stop it
with `scripts/start-llama-server.sh --stop` after the run.

## Roster selection rule (frozen here, applied after screening)

1. A candidate is selectable only if its `screen.json` has `eligible: true` under the frozen
   section 4.1 bands plus Q1 Option A pairwise-distinct initials, computed by
   `calibration/g7_screen.py` from raw/F statistics only.
2. Fit: 2 eligible candidates per stratum (`easy`, `mid`, `hard_mixed`), taking the two
   lowest-id eligible candidates in ascending `set_id` order within each stratum.
3. Validation: 1 eligible candidate per regime (`easy`, `confident_mid`, `mixed`), taking the
   lowest-id eligible candidate in ascending `set_id` order within each regime.
4. Test: the 10 lowest-id eligible candidates in ascending `set_id` order.
5. Every non-selected candidate is recorded in `calibration/g7/roster.json` under `dropped`,
   with its F-only pilot stats and reason. Ineligible candidates keep the screen tool's reason.
6. No calibration arm (A, D, Z, M, T_i) delta may be computed or consulted for eligibility or
   selection.
7. After selection, the roster and rule are frozen in `calibration/g7/roster.json`; corpora are
   finalized at the `freeze` manifest stage only after a separate corpus-capture authorization
   records its decision caps.

## Outputs

- `calibration/g7/pilot/<set_id>/`: `pilot.ledger.jsonl`, `pilot.records.jsonl`,
  `pilot.raw.jsonl`, `pilot.page-table.json`, `pilot.meta.json`, `screen.json`.
- `calibration/g7/roster.json`: selected fit/validation/test ids, fit strata and validation
  regimes, dropped entries with stats/reason, and the frozen selection rule.
- Screening records and pilot hashes are pinned by `calibration/g7/manifest.json` at freeze.

## Boundaries and claim ceiling

Synthetic agent-assisted single-author corpora (`blind-single-author`), screened-regime claim
only; no cost, cost-saving, paging-quality, model-quality, safety or model-output determinism
claim. Pilot rows never enter corpora; G3/G4/G5/G6 artifacts, corpora and verdicts remain
frozen. No push.

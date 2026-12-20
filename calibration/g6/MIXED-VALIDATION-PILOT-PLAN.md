# G6 second replacement pilot capture plan (dated amendment, 2026-12-20)

Status: **owner-authorized 2026-12-20**, replacement pilot stage only. This is a dated
amendment to `calibration/g6/PILOT-PLAN.md` (owner 2026-12-19, cap 1,560) and
`calibration/g6/REPLACEMENT-PILOT-PLAN.md` (owner 2026-12-19, cap 660). Both earlier caps are
fully spent and recorded; this file records a separate second replacement authorization. No
corpus decode, corpus freeze, scoring, or verdict is authorized here.

## Authorization

- Original pilot (cap 1,560): 26 candidates x 60 = 1,560 decisions, spent and committed `be69f87`.
- First replacement pilot (cap 660): 11 fresh candidates x 60 = 660 decisions, spent and
  committed `7e695d2`. Fit is complete (5 eligible candidates for 4 slots: fit-04, fit-05,
  fit-07, fit-10, fit-11). Validation has eligible `confident` candidates (val-10, val-11,
  val-13) but no eligible `mixed` candidate: val-12 reached 14/60 low-top rows at accuracy
  0.9167 (one short of the frozen >=15/60 Q2 mixed tag) and is ineligible as unclassified.
- Owner decision 2026-12-20 (second replacement round): **240 replacement pilot decisions cap**,
  covering the 4 fresh validation candidates committed as `0aaf7a7`:
  `val-15`, `val-16`, `val-17`, `val-18` (4 candidates x 60 rows = **240 decisions**;
  per-candidate cap **60 decisions**; no replacement headroom).
- Combined pilot decisions: 1,560 original + 660 first replacement + 240 second replacement =
  **2,460 total**, each cap recorded separately. A partial candidate is not screenable; a
  captured fresh candidate is never edited and re-piloted. If this round still leaves the
  roster short, another new owner authorization is required.
- Whole-experiment corpus capture and scoring remain **not authorized**; they need a separate
  owner cap after the roster freeze (prereg section 7).

## Pinned inputs (unchanged from PILOT-PLAN.md)

- Pin `qwen3-1.7b`: runner `sha256:0f60e0483ee8aa39...`, GGUF `sha256:66a17017845b71fc...`,
  prompt template `sha256:548522885e4736c1...`, greedy sampling, local llama-server
  `127.0.0.1:8081`, seed 7, host `sha256:1e769fcd99223f5a`, `$0` CPU-only.
- Fresh candidate corpora: `calibration/g6/validation/<set_id>/authoring.json`, built by
  `calibration/make_corpus_g6.py build` at commit `0aaf7a7`; each has 432 corpus + 60 dedicated
  pilot rows and repo-root-relative `checksums.sha256`. Pilot rows are
  `calibration/g6/pilot/<set_id>/pilot.jsonl` (60 rows each).
- Authorship is synthetic agent-assisted single-author (`blind-single-author`, A4 provenance
  visible, not verified), fresh ids/vocabularies/rows disjoint from all 37 earlier candidates
  and the support corpus; Q1 pairwise-distinct initials enforced. Authored in the
  `mixed_indirect` regime after inspecting only F-only screen records from the prior pilot
  rounds (no arm deltas, no model calls during authoring).
- Screen tool of record: `calibration/g6_screen.py` (`umpire-g6-screen/0.1`), F-only, Q1/Q2
  fields. Roster tool of record: `calibration/g6_roster.py` (`umpire-g6-roster/0.1`).

## Capture procedure

For each fresh candidate, in ascending `set_id` order (`val-15`, `val-16`, `val-17`, `val-18`):

```
python3 calibration/capture.py \
  --corpus calibration/g6/pilot/<set_id>/pilot.jsonl \
  --ledger calibration/g6/pilot/<set_id>/pilot.ledger.jsonl \
  --records calibration/g6/pilot/<set_id>/pilot.records.jsonl \
  --raw calibration/g6/pilot/<set_id>/pilot.raw.jsonl \
  --page-table calibration/g6/pilot/<set_id>/pilot.page-table.json \
  --meta calibration/g6/pilot/<set_id>/pilot.meta.json
python3 calibration/g6_screen.py write calibration/g6/pilot/<set_id>/screen.json \
  --role validation \
  --pilot calibration/g6/pilot/<set_id>/pilot.jsonl \
  --capture calibration/g6/pilot/<set_id>/pilot.raw.jsonl \
  --meta calibration/g6/pilot/<set_id>/pilot.meta.json
```

Stop conditions: pin/hash drift aborts the candidate (screen tool refuses); a stopped capture
may `--resume` under the identical pin without re-spending decoded rows; total second-round
decoded pilots must stay <= 240 (combined pilot total <= 2,460). Start the pinned server with
`scripts/start-llama-server.sh` and stop it with `scripts/start-llama-server.sh --stop` after the
run.

## Roster selection rule (unchanged, applied after screening)

1. A candidate is selectable only if its `screen.json` has `eligible: true` under the frozen
   section 3.2 bands plus Q1 pairwise-distinct initials (computed from raw/F statistics only).
2. Fit: first 4 eligible candidates in ascending `set_id` order across the whole pool.
3. Validation: 2 slots. First take the lowest-id eligible `confident` candidate (Q2 <= 6/60
   pilot rows with raw top < 0.95) and the lowest-id eligible `mixed` candidate (Q2 >= 15/60
   such rows); if slots remain, fill in ascending `set_id` order. The selected validation ids
   are stored in ascending order.
4. Test: first 8 eligible candidates in ascending `set_id` order (already selected from the
   original 26 screens).
5. Every non-selected candidate is recorded in `calibration/g6/roster.json` under `dropped`,
   with its F-only pilot stats, Q2 tag where applicable, and reason.
6. No arm delta (A/D/S/T_i) may be computed or consulted for eligibility or selection.
7. After selection, the roster and rule are frozen in `roster.json`; corpora are finalized at
   the `freeze` manifest stage only after a separate corpus-capture authorization records its
   decision caps.

## Outputs

- `calibration/g6/pilot/<set_id>/`: `pilot.ledger.jsonl`, `pilot.records.jsonl`,
  `pilot.raw.jsonl`, `pilot.page-table.json`, `pilot.meta.json`, `screen.json` for each of
  `val-15..val-18`.
- `calibration/g6/roster.json`: selected fit/validation/test ids, validation regimes, dropped
  entries with stats/reason, and the frozen selection rule.
- Screening records and pilot hashes are pinned by `calibration/g6/manifest.json` at freeze.

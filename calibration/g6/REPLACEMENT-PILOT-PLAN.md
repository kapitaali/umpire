# G6 replacement pilot capture plan (dated amendment, frozen before decode)

Status: **owner-authorized 2026-12-19**, replacement pilot stage only. This is a dated
amendment to `calibration/g6/PILOT-PLAN.md` (owner 2026-12-19, cap 1,560). That original cap is
fully spent on the 26 original candidates (commit `be69f87`) and has no replacement headroom.
This file records the separate replacement authorization; no corpus decode, corpus freeze,
scoring, or verdict is authorized here.

## Authorization

- Original pilot: 26 committed candidates (12 test, 8 fit, 6 validation) x 60 pilot rows =
  1,560 decisions, all decoded and screened; F-only screen found 3/8 eligible fit candidates
  (4 needed) and no `mixed` validation candidate.
- Owner decision 2026-12-19 (after those screens): **660 replacement pilot decisions cap**,
  covering the 11 fresh candidates committed as `613893d`:
  - fit: `fit-09`, `fit-10`, `fit-11` (3 candidates; need at least one additional eligible fit
    candidate to reach the 4 fit slots);
  - validation: `val-07`, `val-08`, `val-09`, `val-10`, `val-11`, `val-12`, `val-13`, `val-14`
    (8 candidates; all authored in the `mixed_indirect` regime to target the Q2 `mixed` tag
    >= 15/60 low-top rows while staying in the validation accuracy band).
  - 11 candidates x 60 rows = **660 decisions**; per-candidate cap **60 decisions**; no
    replacement headroom.
- Combined pilot decisions: 1,560 original + 660 replacement = 2,220 total, both caps recorded
  separately. A partial candidate is not screenable; a captured fresh candidate is never edited
  and re-piloted. If this replacement round still leaves a roster short, another new owner
  authorization is required.
- Whole-experiment corpus capture and scoring remain **not authorized**; they need a separate
  owner cap after the roster freeze (prereg section 7).

## Pinned inputs (unchanged from PILOT-PLAN.md)

- Pin `qwen3-1.7b`: runner `sha256:0f60e0483ee8aa39...`, GGUF `sha256:66a17017845b71fc...`,
  prompt template `sha256:548522885e4736c1...`, greedy sampling, local llama-server
  `127.0.0.1:8081`, seed 7, host `sha256:1e769fcd99223f5a`, `$0` CPU-only.
- Fresh candidate corpora: `calibration/g6/<role>/<set_id>/authoring.json`, built by
  `calibration/make_corpus_g6.py build` at commit `613893d`; each has 432 corpus + 60 dedicated
  pilot rows and repo-root-relative `checksums.sha256`. Pilot rows are
  `calibration/g6/pilot/<set_id>/pilot.jsonl` (60 rows each).
- Authorship is synthetic agent-assisted single-author (`blind-single-author`, A4 provenance
  visible, not verified), fresh ids/vocabularies/rows disjoint from all 26 original candidates
  and the support corpus; Q1 pairwise-distinct initials enforced.
- Screen tool of record: `calibration/g6_screen.py` (`umpire-g6-screen/0.1`), F-only, Q1/Q2
  fields. Roster tool of record: `calibration/g6_roster.py` (`umpire-g6-roster/0.1`).

## Capture procedure

For each fresh candidate, in ascending `set_id` order (`fit-09`, `fit-10`, `fit-11`, `val-07`,
`val-08`, `val-09`, `val-10`, `val-11`, `val-12`, `val-13`, `val-14`):

```
python3 calibration/capture.py \
  --corpus calibration/g6/pilot/<set_id>/pilot.jsonl \
  --ledger calibration/g6/pilot/<set_id>/pilot.ledger.jsonl \
  --records calibration/g6/pilot/<set_id>/pilot.records.jsonl \
  --raw calibration/g6/pilot/<set_id>/pilot.raw.jsonl \
  --page-table calibration/g6/pilot/<set_id>/pilot.page-table.json \
  --meta calibration/g6/pilot/<set_id>/pilot.meta.json
python3 calibration/g6_screen.py write calibration/g6/pilot/<set_id>/screen.json \
  --role <fit|validation> \
  --pilot calibration/g6/pilot/<set_id>/pilot.jsonl \
  --capture calibration/g6/pilot/<set_id>/pilot.raw.jsonl \
  --meta calibration/g6/pilot/<set_id>/pilot.meta.json
```

Stop conditions: pin/hash drift aborts the candidate (screen tool refuses); a stopped capture
may `--resume` under the identical pin without re-spending decoded rows; total replacement
decoded pilots must stay <= 660 (combined pilot total <= 2,220). Start the pinned server with
`scripts/start-llama-server.sh` and stop it with `scripts/start-llama-server.sh --stop` after the
run.

## Roster selection rule (unchanged, applied after replacement screening)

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
  `pilot.raw.jsonl`, `pilot.page-table.json`, `pilot.meta.json`, `screen.json` for each fresh
  candidate.
- `calibration/g6/roster.json`: selected fit/validation/test ids, validation regimes, dropped
  entries with stats/reason, and the frozen selection rule.
- Screening records and pilot hashes are pinned by `calibration/g6/manifest.json` at freeze.

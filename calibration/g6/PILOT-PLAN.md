# G6 pilot capture plan (frozen before decode)

Status: **owner-authorized 2026-12-19**, pilot stage only. No corpus decode, corpus freeze,
roster selection beyond the rule below, or scoring is authorized by this file.

## Authorization

- Owner decision 2026-12-19: **1,560 pilot decisions cap**, covering the 26 committed candidates
  (12 test, 8 fit, 6 validation) x 60 dedicated pilot rows. Per-candidate cap: **60 decisions**.
- No replacement headroom is included in this cap. A partial candidate is not screenable; a
  captured candidate is never edited and re-piloted. If screening leaves a roster short, fresh
  replacement candidates need a new owner authorization.
- Whole-experiment corpus capture and scoring are **not** authorized here; they need a separate
  owner cap after the roster freeze (prereg section 7).

## Pinned inputs (prereg section 3.1)

- pin `qwen3-1.7b`: runner `sha256:0f60e0483ee8aa39...`, GGUF `sha256:66a17017845b71fc...`,
  prompt template `sha256:548522885e4736c1...`, greedy sampling, local llama-server
  `127.0.0.1:8081`, seed 7, host `sha256:1e769fcd99223f5a`, `$0` CPU-only.
- Candidates: `calibration/g6/pilot/<set_id>/pilot.jsonl`, exactly 60 rows each, built by
  `calibration/make_corpus_g6.py build` from `calibration/g6/<role>/<set_id>/authoring.json`;
  disjoint pilot/corpus rows and Q1 pairwise-distinct initials are verified there.
  Authorship is synthetic agent-assisted single-author (`blind-single-author`, A4 provenance
  visible, not verified).
- Screen tool of record: `calibration/g6_screen.py` (`umpire-g6-screen/0.1`), F-only, with Q1
  pairwise-distinct-initial and Q2 integer-count regime fields.
- Roster tool of record: `calibration/g6_roster.py` (`umpire-g6-roster/0.1`).

## Capture procedure

For each candidate, in ascending `set_id` order (26 candidates: fit-01..fit-08, val-01..val-06,
test-01..test-12):

```
python3 calibration/capture.py \
  --corpus calibration/g6/pilot/<set_id>/pilot.jsonl \
  --ledger calibration/g6/pilot/<set_id>/pilot.ledger.jsonl \
  --records calibration/g6/pilot/<set_id>/pilot.records.jsonl \
  --raw calibration/g6/pilot/<set_id>/pilot.raw.jsonl \
  --page-table calibration/g6/pilot/<set_id>/pilot.page-table.json \
  --meta calibration/g6/pilot/<set_id>/pilot.meta.json
python3 calibration/g6_screen.py write calibration/g6/pilot/<set_id>/screen.json \
  --role <fit|validation|test> \
  --pilot calibration/g6/pilot/<set_id>/pilot.jsonl \
  --capture calibration/g6/pilot/<set_id>/pilot.raw.jsonl \
  --meta calibration/g6/pilot/<set_id>/pilot.meta.json
```

Stop conditions: pin/hash drift aborts the candidate (screen tool refuses); a stopped capture
may `--resume` under the identical pin without re-spending decoded rows; total decoded pilots
must stay <= 1,560. Start the pinned server with `scripts/start-llama-server.sh` and stop it with
`scripts/start-llama-server.sh --stop` after the run.

## Roster selection rule (frozen here, applied after screening)

1. A candidate is selectable only if its `screen.json` has `eligible: true` under the frozen
   section 3.2 bands plus Q1 pairwise-distinct initials (computed by `calibration/g6_screen.py`
   from raw/F statistics only).
2. Fit: first 4 eligible candidates in ascending `set_id` order.
3. Validation: 2 slots. First take the lowest-id eligible `confident` candidate (Q2 <= 6/60
   pilot rows with raw top < 0.95) and the lowest-id eligible `mixed` candidate (Q2 >= 15/60
   such rows); if slots remain, fill in ascending `set_id` order. The selected validation ids
   are stored in ascending order.
4. Test: first 8 eligible candidates in ascending `set_id` order.
5. Every non-selected candidate is recorded in `calibration/g6/roster.json` under `dropped`,
   with its F-only pilot stats, Q2 tag where applicable, and reason. Ineligible candidates keep
   the screen tool's reason.
6. No arm delta (A/D/S/T_i) may be computed or consulted for eligibility or selection.
7. After selection, the roster and rule are frozen in `roster.json`; corpora are finalized at
   the `freeze` manifest stage only after a separate corpus-capture authorization records its
   decision caps.

## Outputs

- `calibration/g6/pilot/<set_id>/`: `pilot.ledger.jsonl`, `pilot.records.jsonl`,
  `pilot.raw.jsonl`, `pilot.page-table.json`, `pilot.meta.json`, `screen.json`.
- `calibration/g6/roster.json`: selected fit/validation/test ids, validation regimes, dropped
  entries with stats/reason, and the frozen selection rule.
- Screening records and pilot hashes are pinned by `calibration/g6/manifest.json` at freeze.

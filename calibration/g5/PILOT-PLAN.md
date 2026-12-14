# G5 pilot capture plan (frozen before decode)

Status: **owner-authorized 2026-12-14**, pilot stage only. No corpus decode, freeze, roster
selection beyond the rule below, or scoring is authorized by this file.

## Authorization

- Owner decision: **1,560 pilot decisions cap** (21 committed candidates × 60 = 1,260, plus up
  to 5 fresh replacement candidates × 60 = 300).
- Per-candidate cap: **60 decisions**. A partial candidate is not screenable and a captured
  candidate is never edited and re-piloted; replacements are authored fresh with new ids/labels.
- Whole-experiment corpus capture is **not** authorized here; it needs a separate owner cap after
  the roster freeze (prereg section 7).

## Pinned inputs (prereg section 3.1)

- pin `qwen3-1.7b`: runner `sha256:0f60e0483ee8aa39…`, GGUF `sha256:66a17017845b71fc…`,
  prompt template `sha256:548522885e4736c1…`, greedy sampling, local llama-server
  `127.0.0.1:8081`, seed 7, host `sha256:1e769fcd99223f5a`.
- Candidates: `calibration/g5/pilot/<set_id>/pilot.jsonl`, exactly 60 rows each, disjoint from
  the candidate corpora (builder guarantees; evaluator re-checks after freeze).
- Screen tool of record: `calibration/g5_screen.py` (`umpire-g5-screen/0.1`), F-only.

## Capture procedure

For each candidate, in ascending `set_id` order:

```
python3 calibration/capture.py \
  --corpus calibration/g5/pilot/<set_id>/pilot.jsonl \
  --ledger calibration/g5/pilot/<set_id>/pilot.ledger.jsonl \
  --records calibration/g5/pilot/<set_id>/pilot.records.jsonl \
  --raw calibration/g5/pilot/<set_id>/pilot.raw.jsonl \
  --page-table calibration/g5/pilot/<set_id>/pilot.page-table.json \
  --meta calibration/g5/pilot/<set_id>/pilot.meta.json
python3 calibration/g5_screen.py write calibration/g5/pilot/<set_id>/screen.json \
  --role <fit|validation|test> \
  --pilot calibration/g5/pilot/<set_id>/pilot.jsonl \
  --capture calibration/g5/pilot/<set_id>/pilot.raw.jsonl \
  --meta calibration/g5/pilot/<set_id>/pilot.meta.json
```

Stop conditions: pin/hash drift aborts the candidate (screen tool refuses); a stopped capture may
`--resume` under the identical pin without re-spending decoded rows; total decoded pilots must
stay ≤ 1,560. Server is stopped after the run.

## Roster selection rule (frozen here, applied after screening)

1. A candidate is selectable only if its `screen.json` has `eligible: true` under the frozen
   section 3.2 bands (computed by `calibration/g5_screen.py` from raw/F statistics only).
2. Within each role, eligible candidates are selected in **ascending `set_id` order** until the
   slots fill: 8 test, 4 fit, 1 validation.
3. Ineligible candidates and eligible-but-not-selected candidates are recorded in
   `calibration/g5/roster.json` under `dropped`, each with its F-only pilot stats and reason.
4. No arm delta (A/D/S/T_i) may be computed or consulted for eligibility or selection.
5. After selection, the roster and rule are frozen in `roster.json`; corpora are finalized at the
   `freeze` stage only after a separate corpus-capture authorization is recorded.

## Outputs

- `calibration/g5/pilot/<set_id>/`: pilot corpus, capture ledger/records/raw/page-table/meta,
  and `screen.json` (F-only eligibility record).
- `calibration/g5/roster.json`: selected fit/validation/test ids + dropped entries + frozen rule.
- The screen records and pilot hashes are pinned by `calibration/g5/manifest.json` at freeze.

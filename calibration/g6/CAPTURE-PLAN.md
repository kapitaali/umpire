# G6 corpus freeze/capture plan (frozen before corpus decode, 2026-12-20)

Status: **owner-authorized 2026-12-20**, corpus stage (freeze manifest + capture + scoring
under the ratified rule). This is the separate authorization required by
`design/W9-G6-PREREG.md` sections 3.4 and 7 after the pilot/roster stage. It does not authorize
any new candidate, roster change, re-screen, or post-freeze corpus edit.

## Authorization

- Owner decision 2026-12-20 (after G6 pilot screen complete and roster frozen at `e934b0c`):
  **per-corpus cap 432 decisions; corpus capture cap 6,048 decisions** (14 selected corpora ×
  432 rows), with no replacement headroom. Pilot decisions already spent and recorded under
  five caps: 2,820 (1,560 + 660 + 240 + 180 + 180). Cumulative whole-experiment cap counting
  pilots + corpora = **8,868 decisions** (planned corpus spend 6,048; planned cumulative total
  8,868 if fully used).
- Scope: the frozen roster only — fit `fit-04, fit-05, fit-07, fit-10`; validation `val-04`
  (confident) and `val-24` (mixed); test `test-01…test-08`. No new sets, no edits to screened
  candidates, no re-freeze of changed corpora.
- Scoring and verdict are authorized after all 14 captures complete and are committed, under
  the ratified `spec/g6_eval.py` contract (Q1 Option A, Q2 validation tags, Q3 minimax λ over
  the validation roster, unchanged G3 decision rule; no tuning, no arm-delta consultation
  during capture).
- Pinned inputs (same as pilot): `qwen3-1.7b` (runner `sha256:0f60e048…`, GGUF
  `sha256:66a17017…`, prompt template `sha256:54852288…`), seed 7, host
  `sha256:1e769fcd99223f5a`, local llama-server `127.0.0.1:8081`, $0 CPU-only.

## Freeze (before first corpus decode)

`calibration/g6/manifest.json` at `stage: freeze` pins the 14 selected corpus/split/policy/
checksum files, the frozen roster and validation regimes, pilot corpus/raw/meta and eligible
screen records, the artifact, apply path (+deps), `spec/g6_eval.py`, `calibration/g6_screen.py`,
and the decision caps above (per-set 432, run cap 8,868 cumulative including spent pilots).
`sha256sum -c calibration/g6/checksums.sha256` must pass from the repo root; re-freeze is
idempotent; a drift probe on a copy must fail. Post-freeze corpus edits are forbidden — a
changed set needs a new set id and new authorization.

## Capture procedure

Per selected corpus, in ascending `set_id` order within role (fit, validation, test):

```
python3 calibration/capture.py \
  --corpus calibration/g6/<role>/<set_id>/corpus.jsonl \
  --ledger calibration/g6/<role>/<set_id>/ledger.jsonl \
  --records calibration/g6/<role>/<set_id>/records.jsonl \
  --raw calibration/g6/<role>/<set_id>/raw.jsonl \
  --page-table calibration/g6/<role>/<set_id>/page-table.json \
  --meta calibration/g6/<role>/<set_id>/capture.meta.json
```

- Stop at the per-corpus cap (432 rows per corpus) and the corpus/cumulative caps
  (6,048 corpus decisions; 8,868 cumulative including 2,820 spent pilots).
- Pin/hash drift aborts that capture; `--resume` is allowed only under the identical pin and
  does not re-spend decoded rows; `capture.meta.json` must show `capture.complete: true` with
  432/432.
- After all 14 sets: stop the server, run `make_corpus_g6.py finalize --stage capture` with the
  same caps, verify `sha256sum -c calibration/g6/checksums.sha256`, commit, then score.
- No verdict, arm delta or selection decision is computed during capture; scoring uses the
  frozen evaluator only after capture is complete and committed.

## Boundaries and claim ceiling

Synthetic agent-assisted single-author corpora (`blind-single-author`), screened-regime claim
only; no cost, cost-saving, paging-quality, model-quality, safety or model-output determinism
claim; page-table derivation determinism only where stated elsewhere. Pilot rows never enter
corpora; G3/G4/G5 artifacts and verdicts remain frozen. No push.

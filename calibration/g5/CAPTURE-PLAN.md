# G5 corpus capture plan (frozen before corpus decode)

Status: **owner-authorized 2026-12-15**, corpus stage. Scoring remains a separate step; do not
run `spec/g5_eval.py write` against test captures until capture is complete and committed.

## Authorization

- Owner decision 2026-12-15: **per-corpus cap 450 decisions; whole-experiment cap 7,200
  decisions**, counting the 1,560 pilot decisions already spent plus fit + validation + test
  captures. Planned corpus spend: 13 selected sets × 432 = **5,616**; whole-experiment total
  7,176, leaving 24 decisions of headroom inside the cap.
- Scope: the frozen roster only — fit `fit-04, fit-05, fit-08, fit-09`; validation `val-02`;
  test `test-01, test-02, test-03, test-04, test-05, test-06, test-07, test-08`.
  No re-screening, no candidate edits, no new sets without a new authorization.
- Pinned inputs (same as pilot): `qwen3-1.7b` (runner `sha256:0f60e048…`, GGUF
  `sha256:66a17017…`, prompt template `sha256:54852288…`), seed 7, host
  `sha256:1e769fcd99223f5a`, local llama-server `127.0.0.1:8081`, $0 CPU-only.

## Freeze (before first corpus decode)

`calibration/g5/manifest.json` at `stage: freeze` pins every selected set's corpus/split/policy,
the frozen roster, pilot corpus/raw/meta + eligible screen records, the artifact, apply path
(+deps), `spec/g5_eval.py`, `calibration/g5_screen.py`, and the two decision caps above.
`sha256sum -c calibration/g5/checksums.sha256` must pass; re-freeze is idempotent; a drift probe
on a copy must fail. Post-freeze corpus edits are forbidden — a changed set needs a new set id.

## Capture procedure

Per selected set, in ascending set_id order within role (fit, validation, test):

```
python3 calibration/capture.py \
  --corpus calibration/g5/<role>/<set_id>/corpus.jsonl \
  --ledger calibration/g5/<role>/<set_id>/ledger.jsonl \
  --records calibration/g5/<role>/<set_id>/records.jsonl \
  --raw calibration/g5/<role>/<set_id>/raw.jsonl \
  --page-table calibration/g5/<role>/<set_id>/page-table.json \
  --meta calibration/g5/<role>/<set_id>/capture.meta.json
```

- Stop at the per-corpus cap (432 rows per set, below 450) and the whole-experiment cap
  (5,616 corpus decisions remaining under 7,200; running total 7,176).
- Pin/hash drift aborts that capture; `--resume` is allowed only under the identical pin and
  does not re-spend decoded rows; `capture.meta.json` must show `capture.complete: true` with
  432/432.
- After all 13 sets: stop the server, `make_corpus_g5.py finalize --stage capture` with the same
  caps, verify `sha256sum -c calibration/g5/checksums.sha256`, commit, then score in a separate
  step. No verdict, arm delta or selection decision is computed during capture.

## Boundaries

Synthetic agent-assisted single-author corpora (`blind-single-author`); searched/screened-regime
claim only; no cost, cost-saving, paging-quality, model-quality, safety or model-output
determinism claim; page-table derivation determinism only where stated elsewhere. Nothing
leaves the machine unredacted.

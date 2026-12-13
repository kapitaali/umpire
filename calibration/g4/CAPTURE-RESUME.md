# G4 capture resume note (written 2026-12-13, machine shutdown imminent)

State at writing: val-01 capture in progress (row ~110/432 in raw.jsonl at last check).
Completed and committed privately (never push):
fit-01 `c9eb499`, fit-02 `51244c3`, fit-03 `a5cdffc`, fit-04 `4ab50ad` — each 432/432.
Frozen corpora commit: `a0b47a6` (freeze manifest sha256 `5e2433c076369ac29e75c7514e8e8011bb099aa30efcc205793f2f105d3af604`).

## Resume after reboot (in order)

1. Verify tree: `git log --oneline -5` in umpire; `sha256sum -c calibration/g4/checksums.sha256` (frozen files must still verify).
2. Restart the pinned server (it does not survive reboot), exact invocation from umpire root:
   `./runners/src/build/bin/llama-server -m models/Qwen3-1.7B-Q8_0.gguf -c 2048 --host 127.0.0.1 --port 8081 --threads 4`
   Wait for `GET /health` → 200. Runner sha256 must be `0f60e0483ee8aa394f2fadf487dcdcc7799abdd5941127952f17277ebe4ec61c` (capture.py verifies pin before any call; a different hash = DRIFT abort).
3. Find the first incomplete set: the first of
   validation/val-01, test/test-01…test-08 without a committed `capture.meta.json` with `complete: true`.
   - If it has partial artifacts (raw/ledger/records present, no complete meta): resume it:
     `python3 calibration/capture.py --server http://127.0.0.1:8081 --pin qwen3-1.7b --seed 7 --resume --corpus calibration/g4/<section>/<id>/corpus.jsonl --ledger …/ledger.jsonl --records …/records.jsonl --raw …/raw.jsonl --page-table …/page-table.json --meta …/capture.meta.json`
     (--resume refuses if raw/ledger/records counts disagree — a crash landed between writes; then move the three files aside, decide with the owner how to account the already-spent decisions against the 450/set cap before recapturing that set. Do not silently recapture.)
   - If it has no artifacts: capture fresh (no --resume), same command without --resume.
4. Per finished set: verify `capture.meta.json` complete=true, captured=432; confirm frozen checksums still OK; commit only that set's 5 artifacts via private index (attribution kapitaali <teppo@kapitaali.com>); reset shared index (`git read-tree HEAD`). Never push.
5. After all 13 sets: `python3 calibration/make_corpus_g4.py finalize --stage capture --cap-decisions 6000 --per-set-cap-decisions 450`, then `sha256sum -c calibration/g4/checksums.sha256`, `bash tools/run-ci.sh`. Do NOT score (separate owner step). Stop the server afterwards.
6. Caps: 450/set, 6,000/run (frozen manifest budget). Per-set wall ≈ 62–73 min at observed rates; remaining after val-01 ≈ 8 test sets ≈ 9 h.

Authorization: owner G4 capture prompt (2026-12-13) + agent-started server as chosen for G3.
Nothing scored. Synthetic agent-assisted single-author ceiling stands.

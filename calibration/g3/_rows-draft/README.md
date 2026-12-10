# G3 rows — gap report, updated 2026-12-10 (agent-assisted authoring, owner-authorized)

Status: **D5 target reached in authoring.json; not built, not frozen, not captured.**
Rows are agent-assisted authored under explicit owner authorization; the single-author ceiling
is declared (`blind-single-author`, no second reviewer; A4 provenance is visible, not verified).
No `(case N)` variants, no case/punctuation flips: every row's normalized text is unique in its
set (verified below), and the builder's near-duplicate guard fired **0 times** at import.

## Counts (verified against authoring.json via load_authoring + split_rows, no build writes)

| set | rows | per label | fit | held-out | gap to D5 (432) |
|---|---|---|---|---|---|
| g3-01 | 432 | approve 144 / request_changes 144 / comment 144 | 288 | 144 | 0 |
| g3-02 | 432 | defect 144 / feature 144 / inquiry 144 | 288 | 144 | 0 |
| g3-03 | 432 | policy 144 / procedure 144 / reference 144 | 288 | 144 | 0 |
| g3-04 | 432 | reply 144 / escalate 144 / no_action 144 | 288 | 144 | 0 |
| g3-05 | 432 | critical 144 / high 144 / low 144 | 288 | 144 | 0 |
| **total** | **2,160** | | | | **0** |

Seeds imported earlier: 52/50/48/52/48 = 250 (unchanged, prefix of each rows list).
New agent-assisted rows: 1,910 (`g3-0X.new.jsonl` = new rows only; `g3-0X.merged.jsonl` =
seeds+new as imported via `tools/g3_rows_import.py --merge`, which replaces rows after a
load_authoring probe).

## Exclusions

Authoring exclusions (ambiguous candidates rejected rather than labelled): **0**.
Candidates were constructed to be unambiguous under each set's written policy; generator-side
normalized collisions with seeds were skipped before selection (not authoring exclusions, and
the guard still fired 0 times at import).

## Provenance honesty

- Population: synthetic for all five sets (tagged in each `known_limitations`/`population_note`;
  g3-04 switched from "real if available" to synthetic because no real de-identified source was named).
- `authored_by`: `kapitaali <teppo@kapitaali.com>` (owner attribution, unchanged).
  `reviewed_by`: `none (no second reviewer; blind-single-author)`.
  Dates: `authored_on`/`attested_on` 2026-12-10. Claim ceiling (D1/D10) applies: one party,
  blind to artifact output — not independent validation.
- Artifact-blind: no model calls, no capture/decode/spend; the artifact was never run or read
  against candidate rows (A3).

## Next (owner's step, not done here)

```
python3 calibration/make_corpus_g3.py build --set calibration/g3/g3-01/authoring.json  # per set
python3 calibration/make_corpus_g3.py finalize --stage freeze
sha256sum -c calibration/g3/checksums.sha256
```
Then capture/decode only with separate owner authorization (Q4 caps 450/set, 2,200/run).

## Final mechanics (2026-12-10): built and frozen, capture NOT run

- Build: 5/5 sets built - 288 fit / 144 held-out each (48 held-out per label, held-out floor 100 passes); near-duplicate guard silent.
- Freeze: `calibration/g3/manifest.json` (stage `freeze`, k=5, Q4 budget 450/set + 2,200/run) pins the artifact, apply path + deps, evaluator, and every set file. `sha256sum -c calibration/g3/checksums.sha256` - all OK. Re-running finalize is idempotent (same manifest hash).
- Manifest sha256: b6d7b386367d0f8134595bde6c83a70edeb894c81df4759d0281b720620b4919. Corpus sha256: g3-01 8899f4c4..., g3-02 db0acec8..., g3-03 9a4d7d3f..., g3-04 9d24b182..., g3-05 68d4ce8f... (full hashes in checksums.sha256).
- Drift probe: one flipped byte in g3-01/corpus.jsonl made the evaluator die with `DRIFT on set g3-01 corpus` (rc 1); the file was restored byte-identically and checksums verify again.
- Evaluator dry-run: `spec/g3_eval.py report` (and `--help`, which is not a supported flag) refuse with "set g3-01 has no pinned 'capture' - the capture stage ... is required before scoring". No scoring occurred. Confirmed readings are implemented in the evaluator header/constants: cross-fit = mean of 5 leave-one-fold-out maps; attempted/decoded/excluded + `unexpected_rows`; excluded fraction limit 0.02 -> INCONCLUSIVE.
- CI: `bash tools/run-ci.sh` - ALL GATES GREEN.

**Capture, decode and scoring were NOT run.** Capture needs the owner's separate authorization
(Q4 caps; owner-run pinned CPU server). Hand back for that decision.

Claim ceiling: synthetic agent-assisted single-author corpus (`blind-single-author`, no second
reviewer; A4 provenance visible not verified); per-set results primary, aggregate supporting;
INCONCLUSIVE is never PASS; no cost, paging-quality, model-quality, safety, availability,
redaction or model-determinism claim. Page-table derivation determinism only, where stated.
Post-freeze edits = new set id.

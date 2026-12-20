# G6 fourth replacement pilot capture plan (dated amendment, 2026-12-20)

Status: **owner-authorized 2026-12-20**, replacement pilot stage only. This dated amendment
follows `calibration/g6/PILOT-PLAN.md` (2026-12-19, cap 1,560),
`calibration/g6/REPLACEMENT-PILOT-PLAN.md` (2026-12-19, cap 660),
`calibration/g6/MIXED-VALIDATION-PILOT-PLAN.md` (2026-12-20, cap 240), and
`calibration/g6/THIRD-ROUND-PILOT-PLAN.md` (2026-12-20, cap 180). All four earlier caps are
fully spent and recorded. No corpus decode, corpus freeze, scoring, or verdict is authorized
here.

## Authorization

- Spent and recorded before this round: original 1,560 (`be69f87`) + first replacement 660
  (`7e695d2`) + second replacement 240 (`abf2921`) + third replacement 180 (`5722478`) =
  **2,640 pilot decisions**.
- Third round F-only results: val-19 eligible (low 5/60, accuracy 0.8333), val-20 ineligible
  (accuracy 1.0), val-21 ineligible (accuracy 0.70 exactly, outside strict >0.70). Fit roster
  remains complete; validation still has confident eligible candidates but no eligible mixed
  candidate.
- Owner decision 2026-12-20 (fourth replacement round): **180 replacement pilot decisions cap**,
  covering the 3 fresh validation candidates committed as `0c289df`:
  `val-22`, `val-23`, `val-24` (3 candidates x 60 rows = **180 decisions**; per-candidate cap
  **60 decisions**; no replacement headroom).
- Combined pilot decisions if fully spent: 1,560 + 660 + 240 + 180 + 180 = **2,820 total**, each
  cap recorded separately. A partial candidate is not screenable; a captured fresh candidate is
  never edited and re-piloted. If this round still leaves the roster short, another new owner
  authorization is required.
- Whole-experiment corpus capture and scoring remain **not authorized**; they need a separate
  owner cap after the roster freeze (prereg section 7).

## Pinned inputs (unchanged)

- Pin `qwen3-1.7b`: runner `sha256:0f60e0483ee8aa39...`, GGUF `sha256:66a17017845b71fc...`,
  prompt template `sha256:548522885e4736c1...`, greedy sampling, local llama-server
  `127.0.0.1:8081`, seed 7, host `sha256:1e769fcd99223f5a`, `$0` CPU-only.
- Candidate corpora: `calibration/g6/validation/<set_id>/authoring.json`, built by
  `calibration/make_corpus_g6.py build` at commit `0c289df`; each has 432 corpus + 60 dedicated
  pilot rows and repo-root-relative `checksums.sha256`. Pilot rows are
  `calibration/g6/pilot/<set_id>/pilot.jsonl` (60 rows each).
- Authorship is synthetic agent-assisted single-author (`blind-single-author`, A4 provenance
  visible, not verified), fresh ids/vocabularies/rows disjoint from all earlier candidates and
  the support corpus; Q1 pairwise-distinct initials enforced. All three use `mixed_indirect`:
  risky cues have zero content-word overlap with any guide cue in the candidate and use
  abstract/formal status-quo or indirect wording (F-only-evidenced from val-12/val-17), while
  the third label stays clear; no arm deltas consulted.
- Screen tool: `calibration/g6_screen.py` (`umpire-g6-screen/0.1`), F-only, Q1/Q2 fields.
  Roster tool: `calibration/g6_roster.py` (`umpire-g6-roster/0.1`).

## Capture procedure

For each fresh candidate in ascending `set_id` order (`val-22`, `val-23`, `val-24`):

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
may `--resume` under the identical pin without re-spending decoded rows; total fourth-round
decoded pilots must stay <= 180 (combined pilot total <= 2,820). Start the pinned server with
`scripts/start-llama-server.sh` and stop it with `scripts/start-llama-server.sh --stop` after the
run.

## Roster selection rule (unchanged)

1. Selectable only if `screen.json` has `eligible: true` under section 3.2 bands + Q1.
2. Fit: first 4 eligible in ascending `set_id` across the whole pool.
3. Validation: 2 slots; lowest-id eligible `confident` (Q2 <= 6/60 low-top) first, then
   lowest-id eligible `mixed` (Q2 >= 15/60 low-top), then ascending `set_id` if slots remain;
   selected ids stored ascending.
4. Test: first 8 eligible in ascending `set_id` (original 26 screens).
5. Every non-selected candidate is recorded under `dropped` with F-only stats, tag where
   applicable, and reason.
6. No arm delta may be computed or consulted during screening/selection.
7. Roster and rule frozen in `roster.json`; corpus freeze follows only a separate owner cap.

## Outputs

- `calibration/g6/pilot/<set_id>/`: `pilot.ledger.jsonl`, `pilot.records.jsonl`,
  `pilot.raw.jsonl`, `pilot.page-table.json`, `pilot.meta.json`, `screen.json` for
  `val-22..val-24`.
- `calibration/g6/roster.json`: selected fit/validation/test ids, validation regimes, dropped
  entries with stats/reason, and the frozen selection rule.
- Pilot hashes and screen records are pinned by `calibration/g6/manifest.json` at freeze.

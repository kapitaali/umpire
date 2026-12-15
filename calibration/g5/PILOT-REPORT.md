# G5 pilot capture and screen report (2026-12-14/15) — pre-freeze, no corpus decode

Authorization: owner decision 2026-12-14, **pilot decision cap 1,560**, per-candidate cap 60,
pilot stage only (`calibration/g5/PILOT-PLAN.md`, selection rule frozen before the first decode).
**Decisions spent: 1,560 / 1,560** — 21 original pool candidates plus 5 fresh fit replacements,
60 dedicated pilot rows each (26 candidates). Server: pinned local llama-server, localhost only,
$0, stopped after the run.

Pinned inputs verified per capture and re-checked by `calibration/g5_screen.py`
(`umpire-g5-screen/0.1`, F-only): pin `qwen3-1.7b`, runner
`sha256:0f60e0483ee8aa39…`, GGUF `sha256:66a17017845b71fc…`, prompt template
`sha256:548522885e4736c1…`, seed 7, host `sha256:1e769fcd99223f5a`.
One reboot interrupted `test-10` at 46/60; raw/records/declares agreed at 46/46/46 and the capture
resumed with `--resume` under the identical pin, spending no row twice. Latency varied with host
load (~10–44 s/decision); latency does not enter eligibility.

## Screening table (F-only: raw accuracy and raw Brier of the top probability)

| candidate | role | accuracy | raw Brier | screen | roster |
|---|---|---|---|---|---|
| fit-01 | fit | 0.6833 | 0.2915 | ineligible | dropped |
| fit-02 | fit | 0.7167 | 0.2165 | ineligible | dropped |
| fit-03 | fit | 0.7333 | 0.2490 | ineligible | dropped |
| fit-04 | fit | 0.9000 | 0.0907 | eligible | selected |
| fit-05 | fit | 0.9500 | 0.0305 | eligible | selected |
| fit-06 | fit | 0.8000 | 0.2166 | ineligible | dropped |
| fit-07 | fit | 0.7833 | 0.2034 | ineligible | dropped |
| fit-08 | fit | 0.9333 | 0.1708 | eligible | selected |
| fit-09 | fit | 0.9500 | 0.1669 | eligible | selected |
| fit-10 | fit | 0.8667 | 0.1175 | eligible | dropped |
| fit-11 | fit | 0.9333 | 0.0606 | eligible | dropped |
| test-01 | test | 0.9667 | 0.0315 | eligible | selected |
| test-02 | test | 0.7000 | 0.2975 | eligible | selected |
| test-03 | test | 0.7333 | 0.2202 | eligible | selected |
| test-04 | test | 0.7333 | 0.2084 | eligible | selected |
| test-05 | test | 0.8500 | 0.1426 | eligible | selected |
| test-06 | test | 0.9667 | 0.1856 | eligible | selected |
| test-07 | test | 0.9167 | 0.0763 | eligible | selected |
| test-08 | test | 0.7667 | 0.2046 | eligible | selected |
| test-09 | test | 0.9167 | 0.0620 | eligible | dropped |
| test-10 | test | 0.7000 | 0.2757 | eligible | dropped |
| test-11 | test | 0.7833 | 0.1679 | eligible | dropped |
| test-12 | test | 0.8833 | 0.1015 | eligible | dropped |
| val-01 | validation | 0.7000 | 0.3444 | ineligible | dropped |
| val-02 | validation | 0.7333 | 0.2626 | eligible | selected |
| val-03 | validation | 0.8000 | 0.1788 | eligible | dropped |

Roster (frozen rule: eligible only, ascending `set_id`, 8 test / 4 fit / 1 validation):
`fit`: fit-04, fit-05, fit-08, fit-09 · `validation`: val-02 ·
`test`: test-01, test-02, test-03, test-04, test-05, test-06, test-07, test-08.
`calibration/g5/roster.json` sha256 `60c760da2eaa95475d4cc52b321a61200effe474fd7daf58d58aa6690a75d297`.

## Drops (13, all recorded in `roster.json` with stats and reason)

- **Ineligible (6):** fit-01 (0.6833), fit-02 (0.7167), fit-03 (0.7333), fit-06 (0.8000 exactly —
  outside the strict `(0.80, 0.98)` band), fit-07 (0.7833), val-01 (0.7000 exactly — outside the
  strict `(0.70, 0.98)` band).
- **Eligible but not selected (7):** fit-10, fit-11 (fit slots full); test-09, test-10, test-11,
  test-12 (test slots full); val-03 (validation slot full).

No screened candidate was edited or re-piloted. No arm delta (A/D/S/T_i) was computed or consulted.

## Replacement record

The original fit pool screened 2/6 eligible (fit-04, fit-05), short of the 4 fit slots. Under the
owner's 300-decision headroom, five **fresh** fit candidates were authored (`fit-07`…`fit-11`,
commit `9628261`): new set ids, new 3-label vocabularies and new rows, globally disjoint from the
whole pool and the support corpus (78 labels, 11,232 authored corpus rows, 1,560 authored pilot
rows; checked by `calibration/g5_authoring.py --check`). Four of the five screened eligible
(fit-08, fit-09, fit-10, fit-11), bringing eligible fit domains to six; the frozen ascending-id
rule selected fit-04, fit-05, fit-08, fit-09. The cap is now exhausted; no further pilot decode is
authorized.

## Fit regime note

Selected fit pilot F statistics: fit-04 0.9000 acc / 0.0907 Brier (authored hard);
fit-05 0.9500 / 0.0305 (clear); fit-08 0.9333 / 0.1708 (clear); fit-09 0.9500 / 0.1669 (clear).
All four are non-saturated and inside the strict band, and their raw-Brier spread is 0.0305–0.1708.
Limitation: the selected accuracy range is narrow (0.90–0.95, with two at 0.95); the prereg
required fit regimes to differ not merely in vocabulary, and under the pre-frozen rule the
regime diversity achieved rests on the authored difficulty plus the Brier-at-accuracy spread,
not a wide accuracy separation.

## Boundaries

Pilot rows are disjoint from the candidate corpora (ids and normalised texts) and never enter
any corpus, fit, validation or test set; `make_corpus_g5.py` and `spec/g5_eval.py` re-check this
at freeze/load. Corpus capture and scoring have **not** run; no verdict exists. Whole-experiment
corpus capture requires a separate owner authorization with decision caps; corpus freeze follows
that authorization so the manifest pins the owner-set caps. Claim ceiling unchanged: synthetic
agent-assisted single-author corpora, screened-regime claim only, no cost/safety/paging/model
quality claims, and no model-output determinism claim.

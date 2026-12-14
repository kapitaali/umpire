# G4 capture report (2026-12-13/14) — capture complete, scoring NOT run

Authorization: owner G4 agent task prompt (2026-12-13). Frozen corpora `a0b47a6`
(freeze manifest sha256 `5e2433c076369ac29e75c7514e8e8011bb099aa30efcc205793f2f105d3af604`).
Capture-stage manifest sha256: `3b52e0931ae7b623ad4b5a4be6cc3dfc7e30defd6548cef00b9a3544f1daf990`.
`sha256sum -c calibration/g4/checksums.sha256` — all OK after capture-stage finalize.
Caps frozen in manifest: 450 decisions/set, 6,000/run. Total decisions: 5,616 (13 × 432).
Server: pinned local llama-server (runner sha256 `0f60e0483ee8aa39…` per `harness/pins.json`,
verified by capture.py before every set), localhost only, $0. Server stopped after capture.
One restart interruption (test-03 at 73/432) resumed with `--resume` (counts agreed exactly);
no decisions re-spent. test-03's meta wall_seconds covers only the resumed segment.

| corpus | captured | accuracy | wall s | median latency ms |
|---|---|---|---|---|
| fit/fit-01 | 432/432 | 1.0000 | 3716.5 | 8283 |
| fit/fit-02 | 432/432 | 0.9653 | 3806.2 | 8525 |
| fit/fit-03 | 432/432 | 0.9977 | 3898.0 | 8828 |
| fit/fit-04 | 432/432 | 1.0000 | 4385.2 | 9304 |
| validation/val-01 | 432/432 | 1.0000 | 4518.2 | 8982 |
| test/test-01 | 432/432 | 0.7940 | 4262.8 | 8353 |
| test/test-02 | 432/432 | 0.9745 | 3860.1 | 8795 |
| test/test-03 | 432/432 | 0.9491 | 4045.0* | 9193 |
| test/test-04 | 432/432 | 0.7454 | 5575.2 | 10731 |
| test/test-05 | 432/432 | 1.0000 | 4040.7 | 8710 |
| test/test-06 | 432/432 | 0.4884 | 4204.3 | 8167 |
| test/test-07 | 432/432 | 0.9421 | 4521.6 | 9581 |
| test/test-08 | 432/432 | 1.0000 | 3854.2 | 8862 |

*resumed segment only. Exclusions/unexpected rows are computed at scoring time (§4.2);
every capture is complete (432/432, attempted = decoded by construction of capture.py output).

**Scoring was NOT run** (separate owner step). No verdict exists yet.

Claim ceiling: synthetic agent-assisted single-author corpora (`blind-single-author`; agent-assisted
authoring declared per set; A4 provenance visible, not verified); per-set primary at scoring;
INCONCLUSIVE ≠ PASS; no cost/cost-saving/safety/determinism claims beyond page-table derivation.
Nothing leaves the machine unredacted.

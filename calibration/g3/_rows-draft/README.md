# G3 rows draft — gap report (2026-12-10)

Status: **seeds only; no rows generated to fill the gap.** The imported seeds are the genuinely
authored distinct texts. `(case N)` scaffold variants were measured, discarded and then mechanically
refused by the builder's near-duplicate guard; punctuation/case-only duplicates were likewise removed
at import (normalised-text collision).

## Counts (after import, verified against `authoring.json`)

| set | seeds imported | buildable minimum (306/set) | D5 target (432/set) | gap to minimum | gap to D5 |
|---|---|---|---|---|---|
| g3-01 | 52 | 306 | 432 | 254 | 380 |
| g3-02 | 50 | 306 | 432 | 256 | 382 |
| g3-03 | 48 | 306 | 432 | 258 | 384 |
| g3-04 | 52 | 306 | 432 | 254 | 380 |
| g3-05 | 48 | 306 | 432 | 258 | 384 |
| **total** | **250** | **1,530** | **2,160** | **1,280** | **1,910** |

Held-out ≥ 100/set requires ≥ 102 rows/label at the 2:1 split (306/set); D5 wants 144/label (432/set).
`build` refuses each set today (`held-out rows 17 < floor 100` for g3-01) — that is the expected state.

## Statement

No rows were generated, padded or renamed to close this gap: the count above is the count of distinct
authored seed texts, and the near-duplicate guard (`make_corpus_g3.py`, `load_authoring`) refuses
variants mechanically. The single-author ceiling (D1/D10) and A4 visible-not-verified caveat apply.

## Owner-only fallback paths (not taken here)

1. **Author distinct rows** to ≥306/set (432 at D5), then build → `finalize --stage freeze` → checksums.
2. **Pre-freeze O2 size condition** with the Q4 cap re-set before capture (never in-run).
3. **external-import under D3** only for genuinely independent, documented, artifact-blind sets
   (still disjoint by id+hash and attested); substituting imports for authored sets needs a Q2 re-rule.

Capture, decode and spend remain separately owner-authorized.

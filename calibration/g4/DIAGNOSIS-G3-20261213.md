# G4 §0.1 offline diagnosis of the G3 captures (2026-12-13)

Free offline analysis of `calibration/g3/*/raw.jsonl` + `calibration/g3/verdict.json`
(G3 manifest `316cdfd` freeze / capture `a52a01c`). No capture, no model call.
Purpose per `design/W9-G4-PREREG.md` §0.1: inform the diverse-fit design; it does
not select the G4 test roster by G3 outcome deltas.

Support reference mean top-probability (raw-v3 test split, n=120): **0.9485**.
Near-domain formula (prereg §3.2): |set mean top − support mean top| ≤ 0.05.

| set | held acc | raw mean top | artifact mean conf | T_i mean conf | dist to support | near? |
|---|---|---|---|---|---|---|
| g3-01 | 0.868 | 0.9979 | 0.9444 | 0.8857 | 0.0494 | yes |

**g3-01 raw calibration by equal-width top-probability bins (held-out n=144):**

| bin | n | mean top | accuracy | mean artifact conf |
|---|---|---|---|---|
| [0.7,0.8) | 1 | 0.715 | 0.000 | 0.458 |
| [0.9,1.0) | 143 | 1.000 | 0.874 | 0.948 |

| g3-02 | 0.882 | 0.9926 | 0.8637 | 0.8732 | 0.0441 | yes |

**g3-02 raw calibration by equal-width top-probability bins (held-out n=144):**

| bin | n | mean top | accuracy | mean artifact conf |
|---|---|---|---|---|
| [0.6,0.7) | 2 | 0.691 | 0.500 | 0.458 |
| [0.9,1.0) | 142 | 0.997 | 0.887 | 0.869 |

| g3-03 | 0.931 | 0.6266 | 0.3523 | 0.9288 | 0.3219 | no |

**g3-03 raw calibration by equal-width top-probability bins (held-out n=144):**

| bin | n | mean top | accuracy | mean artifact conf |
|---|---|---|---|---|
| [0.3,0.4) | 3 | 0.356 | 0.333 | 0.167 |
| [0.4,0.5) | 103 | 0.499 | 0.922 | 0.167 |
| [0.8,0.9) | 2 | 0.881 | 1.000 | 0.458 |
| [0.9,1.0) | 36 | 0.999 | 1.000 | 0.893 |

| g3-04 | 0.743 | 0.9680 | 0.8522 | 0.7002 | 0.0195 | yes |

**g3-04 raw calibration by equal-width top-probability bins (held-out n=144):**

| bin | n | mean top | accuracy | mean artifact conf |
|---|---|---|---|---|
| [0.5,0.6) | 5 | 0.558 | 0.600 | 0.458 |
| [0.6,0.7) | 2 | 0.660 | 0.000 | 0.458 |
| [0.7,0.8) | 4 | 0.755 | 1.000 | 0.458 |
| [0.8,0.9) | 2 | 0.851 | 0.000 | 0.458 |
| [0.9,1.0) | 131 | 0.997 | 0.763 | 0.891 |

| g3-05 | 0.938 | 0.9670 | 0.7464 | 0.9231 | 0.0185 | yes |

**g3-05 raw calibration by equal-width top-probability bins (held-out n=144):**

| bin | n | mean top | accuracy | mean artifact conf |
|---|---|---|---|---|
| [0.5,0.6) | 2 | 0.573 | 1.000 | 0.458 |
| [0.6,0.7) | 3 | 0.667 | 0.667 | 0.458 |
| [0.7,0.8) | 5 | 0.749 | 0.800 | 0.458 |
| [0.8,0.9) | 5 | 0.860 | 1.000 | 0.458 |
| [0.9,1.0) | 129 | 0.993 | 0.946 | 0.780 |

## Reading

- The support map pushes confidences toward the support corpus's high-confidence regime;
  on sets whose raw accuracy-at-confidence curve differs (notably g3-03), that push is
  badly miscalibrated. This is the mechanism the G4 diverse-fit arm must span: fit domains
  should cover differing accuracy-at-confidence curves, not merely differing vocabularies.
- Near-domain classification by the frozen formula is reported in the table; it is a
  descriptive stratum for G4 reporting, not a selection rule for the G4 roster.


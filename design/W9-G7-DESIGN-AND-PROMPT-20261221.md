# W9-G7 Design & Agent Prompt — Post-G6 Calibration Transfer Setup (PROPOSED, 2026-12-21)

**Status: PROPOSED follow-up design and ready-to-run agent prompt (2026-12-21).**
G6 (`design/W9-G6-PREREG.md`, freeze `cbdb313`, capture in progress `e33f581`) is **not** modified
by this document and runs untouched to its frozen verdict. G3, G4, and G5 remain frozen historical
verdicts (all FAIL under their frozen rules). Nothing in this file authorizes model calls, capture,
or spend; G7 begins only after (1) G6 finishes and its verdict is committed, and (2) the owner
ratifies the G7 decisions (`Q1–Q5` in §5).

---

## 1. Why G6 Still Risks INCONCLUSIVE / FAIL — Offline Audit on Frozen G3–G5 Data

An offline, read-only check across all **15 collision-free, in-band (`accuracy ∈ [0.55, 0.98]` and
`raw Brier ∈ [0.02, 0.30]`) corpora** from frozen G3, G4, and G5 confirms the G6 risk diagnosis
and exposes one deeper constraint that a G7 design must respect.

Partitioning those 15 frozen corpora into **4 diverse fit domains**
(`g4:fit:fit-02` acc 0.965, `g5:fit:fit-04` acc 0.921, `g4:test:test-01` acc 0.794,
`g3:sets:g3-04` acc 0.713; 1,728 fit rows), **3 validation domains spanning easy/mid/hard Brier**
(`g4:test:test-07` Brier 0.036, `g3:sets:g3-02` Brier 0.115, `g5:validation:val-02` Brier 0.234),
and **8–9 disjoint held-out test sets** (`n_heldout = 144` each; `g3-01`, `g3-05`, `g4:test-03`,
`g5:test-01,02,03,05,07,08`; bootstrap `n=2000, seed=42`) yields four concrete findings:

### 1.1 The 8-way per-set `Δ vs raw` CI conjunction rejects zero-effect noise at `n = 144`
At `n_heldout = 144`, paired bootstrap 95% CI half-widths on `Δ(X, raw)` are `~0.015–0.022`. On
easy sets where `raw` is already close to `T_i`, even a well-behaved map breaches
`CI_upper(X − raw_i) ≤ +0.02` by sampling noise alone:
- On `g5:test-07` (`raw` Brier `0.0743`, `T_i` `0.0710`), 2-parameter logit-Platt has point
  `Δ(Platt, raw) = +0.0021` and `Δ(Platt, T_i) = +0.0054`, yet its 95% CI upper bound vs raw is
  `+0.0221 > +0.02` → **INCONCLUSIVE** under the G3–G6 rule.
- On `g5:test-01` (`raw` `0.0354`, `T_i` `0.0321`), `Δ(Platt, raw) = +0.0070`, yet
  `CI_upper = +0.0222 > +0.02` → **INCONCLUSIVE**.

### 1.2 Smooth low-DOF pooled maps outperform `cal-v1` (`A`) and pooled isotonic (`D`)
`cal-v1` (`A`, fitted on 70.8%-accurate 4-label `corpus-v2`) has sharp step discontinuities in
`[0.9786, 0.99999]` (`0.9786 → 0.6316`, `0.9991 → 0.6512`, `0.99987 → 0.7143`) that systematically
under-predict clean 3-label domains. Pooled isotonic (`D`) still fits discrete boundary jumps.
Across all 12 held-out collision-free sets (`g3-01,02,04,05`, `g4:test-03,07`,
`g5:test-01,02,03,05,07,08`), fitting on `['g4:fit:fit-02', 'g5:fit:fit-04', 'g5:validation:val-02', 'g4:test:test-01']`:

| Candidate map (zero-shot, `m = 0`) | Mean `Δ(X, T_i)` | Cluster 95% CI vs `T_i` | `max_i Δ(X, T_i)` | Mean `Δ(X, raw)` | Cluster 95% CI vs `raw` | `max_i Δ(X, raw)` |
|---|---:|---|---:|---:|---|---:|
| `raw` (`F`) | `+0.0389` | `[+0.0197, +0.0601]` | `+0.1144` | `0.0000` | `[0.0, 0.0]` | `0.0000` |
| `A` (`cal-v1` support isotonic) | `+0.0152` | `[+0.0084, +0.0234]` | `+0.0435` | `−0.0237` | `[−0.0447, −0.0038]` | `+0.0402` |
| `D` (4-domain pooled isotonic) | `+0.0143` | `[+0.0071, +0.0235]` | `+0.0492` | `−0.0247` | `[−0.0465, −0.0038]` | `+0.0459` |
| `Temp` (1-param 3-label `p^(1/T)`, `T*=6.36`) | `+0.0122` | **`[+0.0058, +0.0200]`** | `+0.0404` | `−0.0267` | **`[−0.0477, −0.0070]`** | `+0.0371` |
| `Platt` (2-param `σ(a·logit(top)+b)`) | `+0.0128` | `[+0.0066, +0.0201]` | **`+0.0368`** | `−0.0261` | **`[−0.0463, −0.0075]`** | **`+0.0334`** |

### 1.3 Raw-level minimax `λ` ignores easy validation domains; regret minimax fixes it
Under Q3 raw-Brier minimax `argmin_λ max_v Brier_v(λ)`, adding a low-Brier validation domain
(`Brier ~0.04–0.08`) does **not** constrain `λ` because a harder domain (`Brier ~0.15–0.24`)
dominates `max_v Brier_v(λ)` at every `λ ∈ [0, 1]`. Selecting `λ` (or prior regularization) on
**excess-Brier regret**:
$$R(\lambda) = \max_{v \in \mathcal{V}} \max\!\Big(\text{Brier}_v(\lambda) - \text{Brier}_v(T_v),\; \text{Brier}_v(\lambda) - \text{Brier}_v(\text{raw}_v)\Big)$$
puts easy and hard validation domains on the same `ΔBrier` scale as the test decision rule.

### 1.4 The Bayes prior-shift limit on zero-shot (`m = 0`) vs. few-shot prior-transfer (`m = 36`)
At the exact same raw confidence band `top ∈ [0.95, 0.9999)`, empirical accuracy is **`0.391`** on
`g5:test-08` (mean overconfidence `+0.235`) and **`0.925`** on `g3:sets:g3-05` (mean overconfidence
`+0.029`, `25/144` rows `< 0.95` at `93.8%` overall accuracy). No zero-shot scalar function
`f(top)` can predict both `0.391` and `0.925` at the same input:
- **Zero-shot `Platt` (`m = 0`) on the 8 overconfident test sets (`mean_top ≥ 0.975`)**:
  `mean Δ(X, T_i) = +0.0108`, cluster CI **`[+0.0041, +0.0178]`**, `max_i Δ(X, T_i) = +0.0285`,
  `max_i Δ(X, raw) = +0.0110` — **cleanly inside `≤ +0.02` / `≤ +0.04`**.
- **Zero-shot `Platt` (`m = 0`) when the already-calibrated soft domain `g3-05` is included (9 sets)**:
  `mean Δ(X, T_i) = +0.0147 [+0.0066, +0.0246]`, `max_i Δ(X, T_i) = +0.0417` — straddles the
  `+0.02` / `+0.04` boundary even with Rule Amendment 1.
- **Few-shot MAP-Platt prior-transfer (`m = 24..48` target check rows, matching `00-SPEC.md` §3's
  shipped caller contract *"check it on a sample of your own labelled rows"*)**: transferring the
  cross-domain prior `(a_0, b_0)` learned on the 4 fit domains and MAP-adapting `(a_i, b_i)` via
  `∑_{j=1}^m (σ(a·logit(p_j)+b) − y_j)^2 + τ_a(a − a_0)^2 + τ_b(b − b_0)^2` (`τ_a=4.0, τ_b=0.5`)
  across **all 9 test sets (including `g3-05`) over 30 random calibration draws at `n_heldout = 144`**:
  - `m = 24` (8/label): `90%` PASS under Rule 1 (`mean Δ vs T_i ≈ +0.0054 [+0.0014, +0.0107]`)
    vs `50%` for unregularized Platt and `7%` for from-scratch isotonic;
  - `m = 36` (12/label): `90%` PASS under Rule 1 (`mean Δ vs T_i ≈ +0.0054 [+0.0009, +0.0108]`)
    vs `77%` unregularized Platt and `20%` from-scratch isotonic;
  - `m = 48` (16/label): **`100%` (30/30) PASS** under Rule 1 vs `90%` unregularized Platt and
    `37%` from-scratch isotonic.

---

## 2. Recommended G7 Experiment Setup (Falsifiable, High-Power, Non-Fragile)

G7 keeps all integrity invariants of G3–G6 (pre-freeze pilot screen with zero arm-delta
consultation, Q1 pairwise-distinct initials, global vocabulary and normalized-row disjointness,
hash-pinned manifest + drift probe, separate owner capture-cap authorizations, byte-stable offline
evaluator, `0.02` / `0.04` margins unchanged, negative result = publishable result) while fixing
the six structural causes of G3–G6 fragility:

### Change 1 — Separate the transfer-equivalence gate from per-set raw-noise conjunction
Keep margins `MARGIN = 0.02` and `PER_SET_GUARD = 0.04` unchanged. For primary metric **Brier**
(co-primary log-loss, secondary 10-bin ECE reported alongside), candidate arm `X` achieves:
- **PASS** iff all `K` test sets (`K ≥ 8`, target `K = 10`) are evaluated (`≤ 2%` excluded rows per
  set) and:
  1. **Aggregate equivalence to in-domain ceiling `T_i`:** cluster-bootstrap 95% CI upper bound of
     mean `Δ_i(X, T_i) ≤ +0.02` (`n = 2000, seed = 42`);
  2. **Per-set ceiling anti-masking guard:** no single set has point estimate
     `Δ_i(X, T_i) > +0.04`;
  3. **Aggregate superiority/non-inferiority vs raw (`F`):** cluster-bootstrap 95% CI upper bound
     of mean `Δ_i(X, raw) ≤ 0.00` *(strictly beats or ties raw in aggregate; owner option `≤ +0.02`)*;
  4. **Per-set raw anti-catastrophe guard:** no single set has point estimate
     `Δ_i(X, raw_i) > +0.04` *(symmetric with Condition 2; catches `+0.23..+0.45` negative-transfer
     failures while eliminating false INCONCLUSIVEs from `+0.002` noise on easy sets)*.
- **FAIL** iff `CI_lower(agg Δ(X, T_i)) > +0.02`, OR `CI_lower(agg Δ(X, raw)) > +0.02`, OR any
  single set has paired-bootstrap `CI_lower(X − raw_i) > +0.04`.
- **INCONCLUSIVE** otherwise (never reported as PASS).
- Every per-set paired-bootstrap 95% CI for `Δ_i(X, T_i)` and `Δ_i(X, raw_i)` (plus transfer gain
  `Δ_i(X, scratch_m)` for few-shot arms) is still computed and reported descriptively.

### Change 2 — Stage 0 offline bake-off on frozen G3–G6 before G7 freeze (no post-test picking)
Before freezing G7, run one committed read-only script (`calibration/g7_offline_bakeoff.py`) on the
frozen collision-free corpora of **G3 + G4 + G5 + G6** (zero new model calls) comparing:
- `Z_platt`: shrunk 2-parameter logit-Platt `λ · σ(a_0 · logit(top) + b_0) + (1 − λ) · top`
  (`m = 0` target labels);
- `Z_temp`: shrunk 1-parameter 3-label temperature scaling (`m = 0` target labels);
- `D_iso`: shrunk pooled isotonic (`m = 0` target labels);
- `M_platt36`: MAP-regularized logit-Platt adapting `(a_0, b_0)` on a dedicated disjoint `m = 36`
  target-check split per test set (with `scratch_iso36` and `scratch_platt36` reported to measure
  true cross-domain prior benefit).

The owner ratifies **one** primary headline arm (`Z_platt` for a zero-shot screened-overconfidence
claim, OR `M_platt36` for a 36-row caller-checked prior-transfer claim matching `00-SPEC.md` §3)
before G7 corpora are frozen. Both `Z` and `M` arms are evaluated on the same captured corpora at
**zero extra model-call cost** (the 36-row check subset is a deterministic pre-frozen sub-split of
each test set's 288-row `fit` partition, never touching held-out rows).

### Change 3 — Efficient 2× power upgrade (`1:2` fit:held-out split, `K = 10` test sets)
- Per test set: **`864` corpus rows = `288` fit + `576` held-out** (`1:2` ratio instead of `2:1`),
  plus `60` disjoint pilot rows.
  - Why `288 + 576` instead of `1,152 + 576 = 1,728`? `n_fit = 288` keeps the in-domain ceiling
    `T_i` at the exact same bias/variance definition as G3–G6 while **quadrupling `n_heldout`
    (`144 → 576`, halving per-set CI half-widths `~0.018 → ~0.009`) at half the decode budget**.
- Increase test roster from `K = 8` to **`K = 10` test sets** (candidate pool `≥ 14`) to tighten
  the set-level cluster-bootstrap interval `agg_CI` as well as within-set CIs.

### Change 4 — Stratified 6-domain fit roster spanning the full accuracy/confidence curve
Replace G6's single high-accuracy fit band `(0.80, 0.98)` with **6 fit domains (`432` rows each =
`2,592` pooled fit rows), 2 per F-only pilot stratum**:
- **Stratum F-easy (2 domains):** pilot accuracy `∈ [0.90, 0.98)` and `≤ 6/60` rows with `top < 0.95`;
- **Stratum F-mid (2 domains):** pilot accuracy `∈ [0.80, 0.90)`;
- **Stratum F-hard/mixed (2 domains):** pilot accuracy `∈ [0.65, 0.80)` or (`accuracy ∈ [0.72, 0.88)`
  with `≥ 12/60` rows `top < 0.95`).

This forces the global prior `(a_0, b_0)` (and secondary `D`) to see low-, mid-, and high-accuracy
regimes during fitting rather than extrapolating downward from `0.87–0.97`.

### Change 5 — 3-regime validation roster + excess-Brier regret minimax
Use **3 validation domains (`432` rows each)** selected by F-only pilot statistics:
1. **V-easy:** pilot accuracy `∈ [0.90, 0.98)` and pilot raw Brier `∈ [0.02, 0.08]`;
2. **V-confident-mid:** pilot accuracy `∈ (0.75, 0.90)` and `≤ 6/60` low-top rows;
3. **V-mixed:** pilot accuracy `∈ (0.70, 0.90)` and `≥ 15/60` low-top rows.

Select `λ ∈ {0.0, 0.1, …, 1.0}` (for `Z`) and `(τ_a, τ_b)` from a small frozen grid (for `M`) by
**excess-Brier regret minimax** `argmin max_v max(Brier_v − T_v, Brier_v − raw_v)` (ties → smallest
`λ` / strongest prior shrinkage, tolerance `1e-12`, manifest-id order).

### Change 6 — F-only pilot regime-overlap screen (applied if zero-shot `Z` is headline)
- Keep Q1 Option A (`pairwise-distinct first characters` on all 3-label vocabularies; Option B
  full-label likelihood stays a separate harness infrastructure card).
- Test pilot F-only eligibility: `accuracy ∈ [0.65, 0.97]` and `raw Brier ∈ [0.02, 0.28]`.
- If **zero-shot `Z`** is chosen as the primary headline, add one F-only overconfidence-overlap
  check on the 60-row pilot: `mean_top_pilot − accuracy_pilot ≥ +0.03` (scoping the zero-shot claim
  to overconfident raw-enum label sets and screening out already-calibrated anomalies like `g3-05`
  using raw/F statistics only, zero arm-delta consultation). If **few-shot `M_platt36`** is chosen
  as primary headline, omit the overconfidence floor so both calibrated and overconfident domains
  remain in scope.

---

## 3. Decision & Wall-Clock Budget Estimate (`$0` Local CPU)

| Stage | Items | Decisions | Est. wall-clock (~10 s/dec) |
|---|---|---:|---:|
| Stage 0 offline bake-off (G3–G6) | Read-only Python over frozen G3–G6 | `0` | `< 5 s` |
| G7 pilot screen (overfilled pool) | ~28 candidates (`14 test + 9 fit + 5 val`) × `60` | `1,680` | `~4.7 h` |
| G7 fit + validation corpora | `(6 fit + 3 val)` × `432` | `3,888` | `~10.8 h` |
| G7 test corpora (`1:2` split) | `10 test` × `864` (`288 fit + 576 held-out`) | `8,640` | `~24.0 h` |
| **Total G7 planned** | Pilot + 19 frozen corpora | **`14,208`** | **`~39.5 h` (~1.6 days, `$0`)** |

*(Smaller fast-option if desired: `K = 8` test sets × `720` rows (`288 fit + 432 held-out`, `3×`
G6 held-out size) = `5,760` test decisions → `11,088` total decisions, `~31 h` CPU.)*

---

## 4. Repro Command for §1 Offline Numbers

Run from `/home/theb/Documents/umpire` (read-only over committed G3–G5 artifacts; `< 1 s`):

```bash
python3 - <<'PY'
import json, math, sys
sys.path.insert(0, "spec")
from g6_eval import (
    brier, cluster_bootstrap, cross_fitted_confidences,
    isotonic_apply, isotonic_fit, percentile_ci, top_probability,
)

art = json.load(open("calibration/umpire-cal-v3.json"))
pts_A = art["isotonic"]["points"]
has_coll = lambda labs: len({l[0] for l in labs}) != len(labs)
logit = lambda p: math.log(min(max(p, 1e-12), 1 - 1e-12) / (1 - min(max(p, 1e-12), 1 - 1e-12)))
sig = lambda z: 1.0 / (1.0 + math.exp(-z)) if z >= 0 else math.exp(z) / (1.0 + math.exp(z))

sets = {}
for g in ("g3", "g4", "g5"):
    m = json.load(open(f"calibration/{g}/manifest.json"))
    for role in (("sets",) if "sets" in m else ("fit", "validation", "test")):
        for e in m[role]:
            if has_coll(e["labels"]):
                continue
            c_by = {r["id"]: r for r in map(json.loads, open(e["corpus"]["path"]))}
            r_by = {r["id"]: r for r in map(json.loads, open(e["raw"]["path"]))}
            ids = [i for i in c_by if i in r_by]
            all_r = [r_by[i] for i in ids]
            acc = sum(1 for r in all_r if r["correct"]) / len(all_r)
            br = brier([top_probability(r["record"]) for r in all_r],
                       [1.0 if r["correct"] else 0.0 for r in all_r])
            if not (0.55 <= acc <= 0.98 and 0.02 <= br <= 0.30):
                continue
            fit_r = [r_by[i] for i in ids if c_by[i]["split"] == "train"]
            held_r = [r_by[i] for i in ids if c_by[i]["split"] == "test"]
            seed = json.load(open(e["split"]["path"]))["per_set_seed"]
            sets[f"{g}:{role}:{e['id']}"] = {
                "all": all_r, "fit": fit_r, "held": held_r, "seed": seed,
                "ti": cross_fitted_confidences(fit_r, held_r, seed),
            }

fit_keys = ["g4:fit:fit-02", "g5:fit:fit-04", "g5:validation:val-02", "g4:test:test-01"]
test_keys = [k for k in sorted(sets) if k not in fit_keys]
fit_rows = [r for k in fit_keys for r in sets[k]["all"]]
pts_D = isotonic_fit([(top_probability(r["record"]), 1.0 if r["correct"] else 0.0) for r in fit_rows])
_, a_pl, b_pl = min(
    (sum((sig(ia * 0.05 * logit(top_probability(r["record"])) + ib * 0.1)
          - (1.0 if r["correct"] else 0.0)) ** 2 for r in fit_rows) / len(fit_rows),
     ia * 0.05, ib * 0.1)
    for ia in range(1, 31) for ib in range(-20, 21)
)
for name, fn in [
    ("A (cal-v1)", lambda rs: [isotonic_apply(pts_A, top_probability(r["record"])) for r in rs]),
    ("D (iso)", lambda rs: [isotonic_apply(pts_D, top_probability(r["record"])) for r in rs]),
    ("Platt", lambda rs: [sig(a_pl * logit(top_probability(r["record"])) + b_pl) for r in rs]),
]:
    d_ti, d_raw = [], []
    for k in test_keys:
        s = sets[k]
        ys = [1.0 if r["correct"] else 0.0 for r in s["held"]]
        rc = [top_probability(r["record"]) for r in s["held"]]
        c = fn(s["held"])
        d_ti.append(brier(c, ys) - brier(s["ti"], ys))
        d_raw.append(brier(c, ys) - brier(rc, ys))
    print(name, "d_Ti:", round(sum(d_ti) / len(d_ti), 4), percentile_ci(cluster_bootstrap(d_ti)),
          "max_Ti:", round(max(d_ti), 4), "d_raw:", round(sum(d_raw) / len(d_raw), 4),
          percentile_ci(cluster_bootstrap(d_raw)), "max_raw:", round(max(d_raw), 4))
PY
```

---

## 5. Owner Decisions Needed Before G7 Starts (`Q1–Q5`)

| ID | Decision | Recommended choice | Alternative |
|---|---|---|---|
| **Q1** | Headline claim & arm (chosen after Stage 0 G3–G6 offline bake-off, frozen before G7 pilot/corpora) | **Option M (`M_platt36`)** — cross-domain Platt prior `(a_0, b_0)` + 36-row target check split (directly tests `00-SPEC.md` §3 caller workflow; highest empirical PASS stability `~90–100%` without needing an overconfidence screen; `Z_platt` zero-shot reported alongside as co-evaluated arm) | **Option Z (`Z_platt`)** — pure zero-shot (`m = 0`) shrunk smooth map with F-only pilot overconfidence screen `mean_top − acc ≥ +0.03` (`M_platt36` reported secondary) |
| **Q2** | PASS raw-comparison condition (data-informed amendment from G3–G6, declared openly) | **Aggregate `CI_upper(Δ vs raw) ≤ 0.00` + per-set point guard `max_i Δ(X, raw_i) ≤ +0.04`** (per-set raw CIs descriptive; per-set `CI_lower(X − raw_i) > +0.04` = FAIL) | Drop raw from PASS entirely (descriptive contrast only), OR aggregate `CI_upper(Δ vs raw) ≤ +0.02` + `+0.04` point guard |
| **Q3** | Test power & split | **`K = 10` test sets × `864` rows (`288 fit + 576 held-out`, `1:2` split)** | Fast option: `K = 8` test sets × `720` rows (`288 fit + 432 held-out`) |
| **Q4** | Fit & validation rosters | **6 fit domains (2 easy / 2 mid / 2 hard-mixed) + 3 validation domains (easy / confident-mid / mixed)** with **excess-Brier regret minimax** | Equal-weight mean Brier across the 3 validation domains |
| **Q5** | Attribution rule | **Keep Q1 Option A** (pairwise-distinct first-character initials; zero harness/pin drift) | Pause G7 for separate harness card implementing full-label likelihood (`harvest_probs` Option B) first |

---

## 6. Copy-Paste Agent Prompt for G7 (Use After G6 Completes)

Copy and paste the prompt block below to start the G7 workstream once G6 has finished capturing and
its verdict (`RR-W9G6`) is committed:

````markdown
We are in `/home/theb/Documents/umpire` (check `AGENTS.md` first, plus `design/W9-G7-DESIGN-AND-PROMPT-20261221.md`).

### Ground rules (non-negotiable)
1. Verify first that G6 capture is finished, the pinned `llama-server` is stopped, and G6's verdict + `RR-W9G6` report + `reports/LOG.md` row are committed and green under `bash tools/run-ci.sh`. Never alter or re-score G3, G4, G5, or G6; their manifests, corpora, and verdicts are frozen history.
2. Never push (`git push` is owner-only). Do not stage or touch unrelated untracked files (such as `design/umpire-adoption-steps.md`). When sharing a worktree, commit safely without sweeping untracked files.
3. Every number in a report must be reproducible by a committed command in this repo (state n, seed, model pin, host, and bootstrap intervals). A negative result is a publishable result — never tune on test captures or adjust rules post-freeze.
4. Model decodes require **separate explicit owner authorizations with hard decision caps** at two gates: (a) G7 pilot capture cap, and (b) G7 corpus freeze + capture cap. Do not start `llama-server` or run `calibration/capture.py` without asking via `question` and recording a committed `*-PLAN.md` cap file first.
5. Claim ceiling: synthetic agent-assisted single-author corpora (`blind-single-author`), screened-regime claim only (`Q1` pairwise-distinct initials unless Option B was separately landed), no cost-saving, safety, paging-quality, model-quality, or model-output determinism claims (page-table replay determinism only).

### Step 1 — Stage 0 offline bake-off on frozen G3–G6 (0 model calls)
1. Write a deterministic, stdlib-only read-only script `calibration/g7_offline_bakeoff.py` (and unit test) that loads all collision-free, in-band (`acc ∈ [0.55, 0.98]`, `raw Brier ∈ [0.02, 0.30]`) corpora across frozen **G3, G4, G5, and G6** without modifying any G3–G6 file.
2. Partition the frozen sets cleanly into diverse fit domains, 3-regime validation domains (easy / confident-mid / mixed), and disjoint held-out test sets. Compare:
   - `A` (`cal-v1` reference),
   - `D_iso` (shrunk pooled isotonic),
   - `Z_temp` (shrunk 1-parameter 3-label temperature scaling),
   - `Z_platt` (shrunk 2-parameter logit-Platt `λ · σ(a_0 · logit(top) + b_0) + (1 − λ) · top`, `m = 0`),
   - `M_platt36` (cross-domain Platt prior `(a_0, b_0)` MAP-adapted on a deterministic 36-row sub-split of each test set's fit partition, evaluated against `T_i`, `raw`, `scratch_iso36`, and `scratch_platt36`),
   and compare excess-Brier regret minimax vs equal-weight validation mean.
3. Present the Stage 0 table to the owner and ask via `question` to ratify `Q1–Q5` from `design/W9-G7-DESIGN-AND-PROMPT-20261221.md` §5 before writing the ratified preregistration.

### Step 2 — Ratified G7 preregistration & offline machinery (0 model calls)
1. Write `design/W9-G7-PREREG.md` recording the owner's ratified `Q1–Q5`, declaring openly that the PASS rule and smooth/prior-transfer map were informed by the frozen G3–G6 post-mortems and frozen prior to any G7 decode:
   - Margins unchanged (`0.02` absolute, `+0.04` per-set anti-masking point guard);
   - PASS conjunction per ratified `Q2`: `CI_upper(agg Δ(X, T_i)) ≤ +0.02`, `max_i Δ(X, T_i) ≤ +0.04`, `CI_upper(agg Δ(X, raw)) ≤ 0.00` (or ratified bound), and `max_i Δ(X, raw_i) ≤ +0.04`, with all `K` test sets evaluated (`≤ 2%` exclusions) and all per-set CIs reported descriptively;
   - FAIL iff `CI_lower(agg Δ(X, T_i)) > +0.02`, `CI_lower(agg Δ(X, raw)) > +0.02`, or any set `CI_lower(X − raw_i) > +0.04`; else INCONCLUSIVE;
   - Power per ratified `Q3` (default `K = 10` test sets × `864` rows = `288 fit + 576 held-out` at `1:2` split, plus `60` disjoint pilot rows; if `M_platt36` is included, pin a deterministic 36-row `check` subset inside the 288-row `fit` split at build time so held-out rows are never touched);
   - Stratified 6-domain fit roster (`2 F-easy + 2 F-mid + 2 F-hard/mixed`, `432` rows each) and 3-regime validation roster (`V-easy + V-confident-mid + V-mixed`, `432` rows each) with excess-Brier regret minimax selection.
2. Implement and unit-test offline:
   - `calibration/g7_screen.py` (F-only pilot eligibility, Q1 distinct initials, stratified fit/validation regime tags, optional F-only overconfidence-overlap tag; refuses on pin/hash drift; never computes arm deltas);
   - `calibration/g7_roster.py` (deterministic stratified ascending-id selector recording all drops with F-only stats and reason);
   - `calibration/g7_authoring.py` + `calibration/make_corpus_g7.py` (overfilled candidate pool `≥ 14 test, ≥ 9 fit, ≥ 6 validation`, globally disjoint 3-label vocabularies across all of G7 + support corpus, Q1 distinct initials, globally normalized-unique rows across corpus + pilot, repo-root-relative checksums);
   - `spec/g7_eval.py` (`report | write | check`, stdlib + `spec/calibration_tools.py`, byte-stable, drift-refusing, testing `λ=0`/`λ=1` identities, regret-minimax tie-breaking, and transfer-vs-scratch contrasts).
3. Wire all G7 unit tests and conditional `roster.json` / `verdict.json` checks into `tools/run-ci.sh`. Run `bash tools/run-ci.sh` and `python3 tools/ci-rehearsal.py`, commit cleanly.

### Step 3 — Owner-gated G7 pilot capture & roster freeze
1. Request owner authorization via `question` for the exact G7 pilot decision cap (`N_candidates × 60`).
2. On approval, commit `calibration/g7/PILOT-PLAN.md`, start pinned `qwen3-1.7b` (`bash scripts/start-llama-server.sh`, seed 7), capture pilots sequentially, write F-only `screen.json` files, freeze `calibration/g7/roster.json` (if any stratum is short, stop and request a fresh-candidate replacement cap — never edit/re-pilot a screened candidate), stop the server, write `calibration/g7/PILOT-REPORT.md` + `reports/RR-W9G7PILOT-<date>.md` + `reports/LOG.md` row, verify CI + rehearsal, and commit.

### Step 4 — Owner-gated G7 corpus freeze, capture, and verdict
1. Request separate owner authorization via `question` for the G7 corpus decision caps (per-set cap + cumulative experiment cap).
2. On approval, commit `calibration/g7/CAPTURE-PLAN.md`, run `make_corpus_g7.py finalize --stage freeze`, verify `sha256sum -c calibration/g7/checksums.sha256`, verify idempotent re-freeze and a failing drift probe on a temp copy, and commit the frozen manifest before the first corpus decode.
3. Start pinned `llama-server`, capture all selected fit, validation, and test corpora sequentially (supporting `--resume` under identical pin hashes on interruption, committing completed sets at safe boundaries, never computing arm deltas mid-capture), stop the server, finalize `--stage capture`, verify checksums, and commit captures before scoring.
4. In a separate final step, run `python3 spec/g7_eval.py write calibration/g7/verdict.json` and `check`, write `reports/RR-W9G7-<date>.md` and append to `reports/LOG.md`, run `bash tools/run-ci.sh` and `python3 tools/ci-rehearsal.py`, and report the honest verdict.
````

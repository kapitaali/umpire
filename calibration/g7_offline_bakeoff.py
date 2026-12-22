#!/usr/bin/env python3
"""Stage 0 offline bake-off for W9-G7 (read-only over frozen G3–G6 captures).

Implements the Stage 0 comparison required by `design/W9-G7-PREREG.md` (ratified
2026-12-22) before G7 authoring/freeze. It makes **zero model calls** and never writes to
any G3–G6 file. It compares, on collision-free in-band corpora from frozen G3–G6:

  * `A`       reference support-fit isotonic artifact (`calibration/umpire-cal-v3.json`);
  * `D_iso`   shrunk pooled isotonic fit on the Stage 0 fit pool;
  * `Z_temp`  shrunk 1-parameter 3-label temperature scaling;
  * `Z_platt` shrunk 2-parameter logit-Platt `lambda*sigmoid(a0*logit(top)+b0)+(1-lambda)*top`;
  * `M_platt36` MAP-regularized logit-Platt adapting `(a0,b0)` on a deterministic 36-row
    target check sub-split of each set's fit partition;
  * `scratch_iso36`, `scratch_platt36` same-check-row from-scratch controls.

The partition and grids are exploratory and committed for reproducibility; G7's actual
roster is frozen separately before any G7 decode. Output is a markdown summary table.

USAGE:
    python3 calibration/g7_offline_bakeoff.py
"""

import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "spec"))
from g6_eval import (  # noqa: E402
    brier,
    cluster_bootstrap,
    cross_fitted_confidences,
    isotonic_apply,
    isotonic_fit,
    percentile_ci,
    top_probability,
)

FIT_KEYS = [
    "g4:fit:fit-02",
    "g5:fit:fit-04",
    "g4:test:test-01",
    "g3:sets:g3-04",
    "g6:fit:fit-04",
    "g6:fit:fit-05",
]
VAL_KEYS = [
    "g4:test:test-07",
    "g3:sets:g3-02",
    "g5:validation:val-02",
]
LAMBDA_GRID = [i / 10 for i in range(11)]
TAU_GRID = [
    (0.5, 0.25), (1.0, 0.25), (2.0, 0.25), (4.0, 0.25), (8.0, 0.25),
    (0.5, 0.5), (1.0, 0.5), (2.0, 0.5), (4.0, 0.5), (8.0, 0.5),
    (0.5, 1.0), (1.0, 1.0), (2.0, 1.0), (4.0, 1.0), (8.0, 1.0),
]
A_GRID = [round(0.04 * i, 2) for i in range(1, 36)]
B_GRID = [round(-3.0 + 0.1 * j, 2) for j in range(61)]
TEMP_GRID = [round(0.5 + 0.05 * i, 2) for i in range(191)]  # 0.50 .. 10.00
CHECK_PER_LABEL = 12  # 36-row check split = 12 per label from each 288-row fit partition


def logit(p):
    p = min(max(p, 1e-12), 1.0 - 1e-12)
    return math.log(p / (1.0 - p))


def sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def has_collision(labels):
    return len({l[0] for l in labels}) != len(labels)


def _load_manifest_sets():
    sets = {}
    for g in ("g3", "g4", "g5", "g6"):
        m = json.load(open(ROOT / "calibration" / g / "manifest.json", encoding="utf-8"))
        roles = ("sets",) if "sets" in m else ("fit", "validation", "test")
        for role in roles:
            for e in m[role]:
                if has_collision(e["labels"]):
                    continue
                corpus = {r["id"]: r for r in map(
                    json.loads, open(ROOT / e["corpus"]["path"], encoding="utf-8"))}
                raw = {r["id"]: r for r in map(
                    json.loads, open(ROOT / e["raw"]["path"], encoding="utf-8"))}
                ids = [i for i in corpus if i in raw]
                if not ids:
                    continue
                all_rows = [raw[i] for i in ids]
                acc = sum(1 for r in all_rows if r["correct"]) / len(all_rows)
                br = brier([top_probability(r["record"]) for r in all_rows],
                           [1.0 if r["correct"] else 0.0 for r in all_rows])
                if not (0.55 <= acc <= 0.98 and 0.02 <= br <= 0.30):
                    continue
                fit_rows = [raw[i] for i in ids if corpus[i]["split"] == "train"]
                held_rows = [raw[i] for i in ids if corpus[i]["split"] == "test"]
                split = json.load(open(ROOT / e["split"]["path"], encoding="utf-8"))
                sets[f"{g}:{role}:{e['id']}"] = {
                    "key": f"{g}:{role}:{e['id']}",
                    "all": all_rows,
                    "fit": fit_rows,
                    "held": held_rows,
                    "seed": split["per_set_seed"],
                    "ti": cross_fitted_confidences(fit_rows, held_rows, split["per_set_seed"]),
                    "labels": e["labels"],
                }
    return sets


def check_subset(fit_rows, labels):
    """Deterministic 36-row check subset: 12 evenly spaced rows per label in id order."""
    by_label = {lab: [] for lab in labels}
    for r in sorted(fit_rows, key=lambda x: x.get("id", "")):
        lab = r.get("gold") or r.get("label")
        if lab in by_label:
            by_label[lab].append(r)
    out = []
    for lab in labels:
        rows = by_label[lab]
        if len(rows) < CHECK_PER_LABEL:
            raise SystemExit(f"g7-bakeoff: label {lab!r} has only {len(rows)} fit rows for check split")
        step = len(rows) / CHECK_PER_LABEL
        idxs = [int(i * step) for i in range(CHECK_PER_LABEL)]
        out.extend(rows[i] for i in idxs)
    if len(out) != CHECK_PER_LABEL * len(labels):
        raise SystemExit("g7-bakeoff: check subset size mismatch")
    return out


def fit_platt(rows):
    """Global Platt prior (a0,b0) minimizing Brier on the pooled fit rows (grid search)."""
    xs = [logit(top_probability(r["record"])) for r in rows]
    ys = [1.0 if r["correct"] else 0.0 for r in rows]
    best = None
    for a in (round(0.02 * i, 2) for i in range(1, 61)):
        for b in (round(-2.0 + 0.05 * j, 2) for j in range(81)):
            sse = 0.0
            for x, y in zip(xs, ys):
                d = sigmoid(a * x + b) - y
                sse += d * d
            if best is None or sse < best[0] - 1e-15:
                best = (sse, a, b)
    return best[1], best[2]


def fit_temperature(rows):
    """1-parameter 3-label temperature scaling on full probability vectors (grid search)."""
    records = [r for r in rows]
    ys = [1.0 if r["correct"] else 0.0 for r in records]
    probs = []
    for r in records:
        vec = [float(v) for v in r["record"]["probabilities"].values()]
        probs.append(vec)
    best = None
    for t in TEMP_GRID:
        confs = []
        for vec in probs:
            scaled = [max(v, 1e-12) ** (1.0 / t) for v in vec]
            total = sum(scaled)
            confs.append(max(scaled) / total)
        br = brier(confs, ys)
        if best is None or br < best[0] - 1e-15:
            best = (br, t)
    return best[1]


def apply_temperature(r, t):
    vec = [max(float(v), 1e-12) for v in r["record"]["probabilities"].values()]
    scaled = [v ** (1.0 / t) for v in vec]
    return max(scaled) / sum(scaled)


def adapt_platt_map(check_rows, prior, tau):
    """MAP-regularized logit-Platt on check rows with penalty tau_a*(a-a0)^2+tau_b*(b-b0)^2."""
    a0, b0 = prior
    ta, tb = tau
    xs = [logit(top_probability(r["record"])) for r in check_rows]
    ys = [1.0 if r["correct"] else 0.0 for r in check_rows]
    best = None
    for a in A_GRID:
        for b in B_GRID:
            sse = 0.0
            for x, y in zip(xs, ys):
                d = sigmoid(a * x + b) - y
                sse += d * d
            sse += ta * (a - a0) ** 2 + tb * (b - b0) ** 2
            if best is None or sse < best[0] - 1e-15:
                best = (sse, a, b)
    return best[1], best[2]


def fit_platt_scratch(rows):
    a, b = fit_platt(rows)
    return a, b


def apply_platt(rows, a, b, lam=1.0):
    out = []
    for r in rows:
        top = top_probability(r["record"])
        p = sigmoid(a * logit(top) + b)
        out.append(lam * p + (1.0 - lam) * top)
    return out


def apply_iso(rows, points, lam=1.0):
    out = []
    for r in rows:
        top = top_probability(r["record"])
        p = isotonic_apply(points, top)
        out.append(lam * p + (1.0 - lam) * top)
    return out


def delta_vs(rows, confs, target):
    ys = [1.0 if r["correct"] else 0.0 for r in rows]
    return brier(confs, ys) - target


def evaluate_arm(sets, keys, conf_fn):
    d_ti, d_raw, ti_pts, raw_pts = [], [], [], []
    for key in keys:
        s = sets[key]
        ys = [1.0 if r["correct"] else 0.0 for r in s["held"]]
        confs = conf_fn(s)
        ti = brier(s["ti"], ys)
        raw = brier([top_probability(r["record"]) for r in s["held"]], ys)
        d_ti.append(brier(confs, ys) - ti)
        d_raw.append(brier(confs, ys) - raw)
        ti_pts.append(brier(confs, ys) - ti)
        raw_pts.append(brier(confs, ys) - raw)
    return {
        "mean_ti": sum(d_ti) / len(d_ti),
        "ci_ti": percentile_ci(cluster_bootstrap(d_ti)),
        "max_ti": max(d_ti),
        "mean_raw": sum(d_raw) / len(d_raw),
        "ci_raw": percentile_ci(cluster_bootstrap(d_raw)),
        "max_raw": max(d_raw),
        "per_set_ti": d_ti,
        "per_set_raw": d_raw,
    }


def choose_lambda_regret(curves, targets):
    """curves[v] is list over lambda grid; targets[v] = (T_v, raw_v)."""
    domains = sorted(curves)
    best_lam, best = None, None
    for idx, lam in enumerate(LAMBDA_GRID):
        regret = max(max(curves[v][idx] - targets[v][0], curves[v][idx] - targets[v][1])
                     for v in domains)
        if best is None or regret < best - 1e-12:
            best_lam, best = lam, regret
    return best_lam, best


def choose_lambda_mean(curves):
    """Equal-weight validation mean Brier; ties -> smallest lambda (grid order)."""
    domains = sorted(curves)
    best_lam, best = None, None
    for idx, lam in enumerate(LAMBDA_GRID):
        mean = sum(curves[v][idx] for v in domains) / len(domains)
        if best is None or mean < best - 1e-12:
            best_lam, best = lam, mean
    return best_lam, best


def main():
    sets = _load_manifest_sets()
    missing = [k for k in FIT_KEYS + VAL_KEYS if k not in sets]
    if missing:
        raise SystemExit(f"g7-bakeoff: missing expected fit/val set(s): {missing}")
    test_keys = sorted(k for k in sets if k not in FIT_KEYS and k not in VAL_KEYS)
    fit_rows = [r for k in FIT_KEYS for r in sets[k]["all"]]
    print(f"Stage 0 G7 offline bake-off (exploratory; frozen G3–G6; no model calls)")
    print(f"fit domains: {len(FIT_KEYS)} ({len(fit_rows)} rows) | validation: {len(VAL_KEYS)} | "
          f"test sets: {len(test_keys)} (n_heldout 144 each)")
    print()

    a0, b0 = fit_platt(fit_rows)
    temp_t = fit_temperature(fit_rows)
    iso_points = isotonic_fit([(top_probability(r["record"]), 1.0 if r["correct"] else 0.0)
                               for r in fit_rows])
    print(f"global Platt prior: a0={a0:.2f}, b0={b0:.2f} | temperature T*={temp_t:.2f} | "
          f"iso points={len(iso_points)}")

    # Validation targets (T_v, raw_v) and curves for lambda arms.
    val_targets = {}
    val_curves = {"Z_platt": {}, "Z_temp": {}, "D_iso": {}}
    for key in VAL_KEYS:
        s = sets[key]
        ys = [1.0 if r["correct"] else 0.0 for r in s["held"]]
        raw_b = brier([top_probability(r["record"]) for r in s["held"]], ys)
        ti_b = brier(s["ti"], ys)
        val_targets[key] = (ti_b, raw_b)
        val_curves["Z_platt"][key] = [
            brier(apply_platt(s["held"], a0, b0, lam), ys) for lam in LAMBDA_GRID]
        val_curves["Z_temp"][key] = [
            brier([lam * apply_temperature(r, temp_t) + (1 - lam) * top_probability(r["record"])
                   for r in s["held"]], ys) for lam in LAMBDA_GRID]
        val_curves["D_iso"][key] = [
            brier(apply_iso(s["held"], iso_points, lam), ys) for lam in LAMBDA_GRID]

    selected = {}
    selected_mean = {}
    for arm in ("Z_platt", "Z_temp", "D_iso"):
        lam, regret = choose_lambda_regret(val_curves[arm], val_targets)
        lam_mean, mean_val = choose_lambda_mean(val_curves[arm])
        selected[arm] = lam
        selected_mean[arm] = lam_mean
        print(f"{arm}: validation regret-minimax lambda={lam:.1f} (regret={regret:+.4f}); "
              f"equal-weight-mean lambda={lam_mean:.1f} (mean Brier={mean_val:.4f})")

    # M: validation regret over tau grid; check subset on every val/test set.
    val_m_curves = {tau: {} for tau in TAU_GRID}
    check_cache = {}
    for key in VAL_KEYS + test_keys:
        s = sets[key]
        check = check_subset(s["fit"], s["labels"])
        check_cache[key] = check
        a_map = {}
        for tau in TAU_GRID:
            a_i, b_i = adapt_platt_map(check, (a0, b0), tau)
            a_map[tau] = (a_i, b_i)
        if key in VAL_KEYS:
            ys = [1.0 if r["correct"] else 0.0 for r in s["held"]]
            for tau in TAU_GRID:
                a_i, b_i = a_map[tau]
                val_m_curves[tau][key] = brier(apply_platt(s["held"], a_i, b_i), ys)
        if key in test_keys:
            s["_m_maps"] = a_map
    best_tau, best_regret = None, None
    for tau in TAU_GRID:
        regret = max(max(val_m_curves[tau][v] - val_targets[v][0],
                         val_m_curves[tau][v] - val_targets[v][1]) for v in VAL_KEYS)
        if best_regret is None or regret < best_regret - 1e-12:
            best_tau, best_regret = tau, regret
    best_tau_mean, best_mean = None, None
    for tau in TAU_GRID:
        mean = sum(val_m_curves[tau][v] for v in VAL_KEYS) / len(VAL_KEYS)
        if best_mean is None or mean < best_mean - 1e-12:
            best_tau_mean, best_mean = tau, mean
    print(f"M_platt36: validation regret-minimax tau={best_tau} (regret={best_regret:+.4f}); "
          f"equal-weight-mean tau={best_tau_mean} (mean Brier={best_mean:.4f})")
    print()

    # Build test evaluators (parameterized so regret-minimax and mean selections can be compared).
    def make_Z_platt(lam):
        return lambda s: apply_platt(s["held"], a0, b0, lam)

    def make_Z_temp(lam):
        return lambda s: [lam * apply_temperature(r, temp_t) + (1 - lam) * top_probability(r["record"])
                          for r in s["held"]]

    def make_D_iso(lam):
        return lambda s: apply_iso(s["held"], iso_points, lam)

    def make_M(tau):
        def fn(s):
            a_i, b_i = s["_m_maps"][tau]
            return apply_platt(s["held"], a_i, b_i)
        return fn

    def arm_A(s):
        pts = json.load(open(ROOT / "calibration" / "umpire-cal-v3.json", encoding="utf-8"))["isotonic"]["points"]
        return apply_iso(s["held"], pts)

    def arm_scratch_iso(s):
        check = check_cache[s["key"]]
        pts = isotonic_fit([(top_probability(r["record"]), 1.0 if r["correct"] else 0.0)
                            for r in check])
        return apply_iso(s["held"], pts)

    def arm_scratch_platt(s):
        check = check_cache[s["key"]]
        a_i, b_i = fit_platt_scratch(check)
        return apply_platt(s["held"], a_i, b_i)

    arms = [
        ("A (cal-v1)", arm_A),
        ("D_iso", make_D_iso(selected["D_iso"])),
        ("Z_temp", make_Z_temp(selected["Z_temp"])),
        ("Z_platt", make_Z_platt(selected["Z_platt"])),
        ("M_platt36", make_M(best_tau)),
        ("scratch_iso36", arm_scratch_iso),
        ("scratch_platt36", arm_scratch_platt),
    ]
    print("| arm | mean Δ vs Tᵢ [CI95] | max Δ vs Tᵢ | mean Δ vs raw [CI95] | max Δ vs raw |")
    print("|---|---:|---:|---:|---:|")
    for name, fn in arms:
        res = evaluate_arm(sets, test_keys, fn)
        print(f"| {name} | {res['mean_ti']:+.4f} [{res['ci_ti'][0]:+.4f}, {res['ci_ti'][1]:+.4f}] | "
              f"{res['max_ti']:+.4f} | {res['mean_raw']:+.4f} "
              f"[{res['ci_raw'][0]:+.4f}, {res['ci_raw'][1]:+.4f}] | {res['max_raw']:+.4f} |")
    print()
    print("Selection-rule comparison on test sets (validation selection -> test metrics):")
    print("| arm | regret-minimax choice | equal-weight-mean choice | mean ΔTᵢ (regret / mean) | "
          "max Δraw (regret / mean) |")
    print("|---|---|---|---:|---:|")
    mean_arms = [
        ("D_iso", selected["D_iso"], selected_mean["D_iso"], make_D_iso, False),
        ("Z_temp", selected["Z_temp"], selected_mean["Z_temp"], make_Z_temp, False),
        ("Z_platt", selected["Z_platt"], selected_mean["Z_platt"], make_Z_platt, False),
        ("M_platt36", best_tau, best_tau_mean, make_M, False),
    ]
    for name, choice_r, choice_m, maker, _ in mean_arms:
        rr = evaluate_arm(sets, test_keys, maker(choice_r))
        rm = evaluate_arm(sets, test_keys, maker(choice_m))
        print(f"| {name} | {choice_r} | {choice_m} | "
              f"{rr['mean_ti']:+.4f} / {rm['mean_ti']:+.4f} | "
              f"{rr['max_raw']:+.4f} / {rm['max_raw']:+.4f} |")
    print()
    print("Note: Stage 0 is exploratory and uses frozen G3–G6 captures at n_heldout=144; "
          "it is not a G7 verdict and does not enter G7 PASS/FAIL.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

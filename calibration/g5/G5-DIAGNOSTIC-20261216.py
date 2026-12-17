#!/usr/bin/env python3
"""G5 post-verdict diagnostic (read-only on umpire; exploratory, not a verdict change).

Question: why did arm S (= A, λ=1.0) fail on test-04 (Brier 0.4412) and test-06 (0.4246)
while six sets sat near T_i? Candidate mechanism: the support-fit isotonic map
(calibration/umpire-cal-v3.json) was learned on the 4-label support corpus where a raw top
probability of ~0.5 meant very low accuracy (0.1667); if a G5 set produces many top=0.5 rows
that are actually ~0.8 accurate, the map's 0.5→0.1667 step is catastrophic.

Run:  python3 calibration/g5/G5-DIAGNOSTIC-20261216.py
"""
import bisect
import json
import pathlib
import random
import statistics as st
import sys

U = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(U / "spec"))
from calibration_tools import brier, ece, isotonic_apply, isotonic_fit  # noqa: E402

manifest = json.loads((U / "calibration/g5/manifest.json").read_text())
verdict = json.loads((U / "calibration/g5/verdict.json").read_text())
artifact = json.loads((U / manifest["artifact"]["path"]).read_text())
PTS = artifact["isotonic"]["points"]
VBY = {s["id"]: s for s in verdict["sets"]}


def load(p):
    return [json.loads(l) for l in (U / p).read_text().splitlines() if l.strip()]


def top(r):
    return max(r["record"]["probabilities"].values())


def cross_fit(fit_rows, held_rows, seed):
    rng = random.Random(f"{seed}:folds")
    order = list(range(len(fit_rows)))
    rng.shuffle(order)
    folds = {i: pos % 5 for pos, i in enumerate(order)}
    ht = [top(r) for r in held_rows]
    per = []
    for f in range(5):
        pairs = [(top(fit_rows[i]), 1.0 if fit_rows[i]["correct"] else 0.0)
                 for i in order if folds[i] != f]
        pts = isotonic_fit(pairs)
        per.append([isotonic_apply(pts, x) for x in ht])
    return [sum(c) / 5 for c in zip(*per)]


def decompose(conf, y, bins=10):
    """Brier = reliability - resolution + uncertainty, equal-width bins."""
    n = len(y)
    ybar = sum(y) / n
    rel = res = 0.0
    rows = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, c in enumerate(conf)
               if (lo <= c < hi) or (b == bins - 1 and c >= hi)]
        if not idx:
            continue
        nb = len(idx)
        cb = sum(conf[i] for i in idx) / nb
        yb = sum(y[i] for i in idx) / nb
        rel += nb / n * (cb - yb) ** 2
        res += nb / n * (yb - ybar) ** 2
        rows.append((f"[{lo:.1f},{hi:.1f})", nb, round(cb, 3), round(yb, 3)))
    unc = ybar * (1 - ybar)
    return round(rel, 4), round(res, 4), round(unc, 4), rows


print("artifact:", artifact.get("data_version"), "| map shape:")
for x in (0.4, 0.48, 0.5, 0.52, 0.55, 0.6, 0.7, 0.9, 0.98, 0.99, 0.999, 1.0):
    print(f"  map({x}) = {isotonic_apply(PTS, x):.4f}")

print("\nPer-set (held-out rows only, split=='test'):")
hdr = (f"{'set':7s} {'n':>3s} {'acc':>6s} {'Brier raw':>9s} {'A':>7s} {'Ti':>7s} "
       f"{'top=0.5':>7s} {'acc@0.5':>7s} {'top>=.999':>9s} {'acc@~1':>7s} "
       f"{'A<0.3':>6s} {'acc@A<.3':>8s}")
print(hdr)
for e in manifest["test"]:
    sid = e["id"]
    corpus = {r["id"]: r for r in load(e["corpus"]["path"])}
    raw = load(e["raw"]["path"])
    held = [r for r in raw if corpus.get(r["id"], {}).get("split") == "test"]
    fit = [r for r in raw if corpus.get(r["id"], {}).get("split") == "train"]
    y = [1.0 if r["correct"] else 0.0 for r in held]
    t = [top(r) for r in held]
    a = [isotonic_apply(PTS, x) for x in t]
    sm = json.loads((U / e["split"]["path"]).read_text())
    ti = cross_fit(fit, held, sm["per_set_seed"])
    v = VBY[sid]
    n = len(held)
    c05 = [i for i in range(n) if abs(t[i] - 0.5) < 0.01]
    c1 = [i for i in range(n) if t[i] >= 0.999]
    cl = [i for i in range(n) if a[i] < 0.3]
    def acc(idxs):
        return sum(y[i] for i in idxs) / len(idxs) if idxs else float("nan")
    print(f"{sid:7s} {n:3d} {sum(y)/n:6.4f} {brier(t,y):9.4f} {brier(a,y):7.4f} "
          f"{brier(ti,y):7.4f} {len(c05):7d} {acc(c05):7.3f} {len(c1):9d} {acc(c1):7.3f} "
          f"{len(cl):6d} {acc(cl):8.3f}")
    assert abs(brier(a, y) - v["artifact"]["brier"]) < 2e-3, (sid, brier(a, y), v["artifact"]["brier"])

print("\nBrier decomposition (reliability / resolution / uncertainty), 10 bins:")
for e in manifest["test"]:
    sid = e["id"]
    corpus = {r["id"]: r for r in load(e["corpus"]["path"])}
    raw = load(e["raw"]["path"])
    held = [r for r in raw if corpus.get(r["id"], {}).get("split") == "test"]
    fit = [r for r in raw if corpus.get(r["id"], {}).get("split") == "train"]
    y = [1.0 if r["correct"] else 0.0 for r in held]
    t = [top(r) for r in held]
    a = [isotonic_apply(PTS, x) for x in t]
    sm = json.loads((U / e["split"]["path"]).read_text())
    ti = cross_fit(fit, held, sm["per_set_seed"])
    rr, rsa, u, _ = decompose(t, y)
    ar, as_, _, _ = decompose(a, y)
    tr, ts, _, _ = decompose(ti, y)
    print(f"{sid}: raw rel={rr:.3f} res={rsa:.3f} | A rel={ar:.3f} res={as_:.3f} | "
          f"Ti rel={tr:.3f} res={ts:.3f} | unc={u:.3f}")

print("\nFor the two failing sets, accuracy by raw top band (mapping region):")
for sid in ("test-04", "test-06"):
    e = next(x for x in manifest["test"] if x["id"] == sid)
    corpus = {r["id"]: r for r in load(e["corpus"]["path"])}
    raw = load(e["raw"]["path"])
    held = [r for r in raw if corpus.get(r["id"], {}).get("split") == "test"]
    y = [1.0 if r["correct"] else 0.0 for r in held]
    t = [top(r) for r in held]
    a = [isotonic_apply(PTS, x) for x in t]
    buckets = [(0, 0.55, "map->0.1667 (<0.55)"), (0.55, 0.98, "map->0.4583 (0.55-0.98)"),
               (0.98, 0.9999, "map->0.6316 (0.98-0.9999)"), (0.9999, 1.01, "map->1.0 (>=0.9999)")]
    for lo, hi, name in buckets:
        idx = [i for i in range(len(t)) if lo <= t[i] < hi]
        if idx:
            print(f"  {sid} {name:28s} n={len(idx):3d} acc={sum(y[i] for i in idx)/len(idx):.3f} "
                  f"meanA={st.mean(a[i] for i in idx):.3f}")
    # errors at 0.5
    c05 = [i for i in range(len(t)) if abs(t[i] - 0.5) < 0.01]
    if c05:
        print(f"  {sid} top=0.5 rows n={len(c05)} acc={sum(y[i] for i in c05)/len(c05):.3f}")
        # what the map does to those rows: their artifact confidence
        print(f"    map(0.5)={isotonic_apply(PTS, 0.5):.4f}, raw brier contrib="
              f"{sum((0.5-y[i])**2 for i in c05)/len(t):.4f}, "
              f"artifact contrib={sum((isotonic_apply(PTS,0.5)-y[i])**2 for i in c05)/len(t):.4f}")

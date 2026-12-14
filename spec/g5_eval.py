#!/usr/bin/env python3
"""G5 evaluator — shrunk-map calibration transfer on screened sets (umpire-side).

Implements `design/W9-G5-PREREG.md` (ratified 2026-12-14), carrying forward the ratified
G3 decision rule (`design/W9-G3-PREREG.md` §6.1, erratum E1–E4) with candidate arm S
(support-fit shrunk toward identity) as headline and D (diverse-fit) as secondary.
G3's and G4's evaluators and verdicts are untouched.

THE CONTRACT (card section 3.5, frozen):
  * modes  report | write PATH | check PATH  (the same three-mode shape as
    `spec/calibration_ci.py` and `spec/transfer_eval.py`);
  * offline; stdlib-only, PLUS the repository's own `spec/calibration_tools.py` — that module IS
    the apply path (erratum E2): the artifact's confidence is produced by
    `isotonic_apply(points, top_probability)` with `artifact["isotonic"]["points"]`, exactly the
    call `spec/transfer_eval.py:78` makes for the existing probe. The manifest pins that file's
    sha256, and this evaluator's own sha256;
  * idempotent and byte-stable: the same inputs give the same bytes;
  * fixed constants inside — no environment variable, no CLI knob:
        bootstrap n=2000, seed=42; ECE bins=10; log-loss clip 1e-6;
        margin 0.02 absolute in each metric's own units (E1);
        per-set guard +0.04; K >= 5; cross-fit folds=5; excluded fraction limit 2%;
    the metric formulas are the card's section 4.1;
  * per-set rows in the output, plus an aggregate recomputed FROM the per-set records;
    arms F (raw), A (support-fit reference), D (diverse-fit, secondary),
    S (shrunk toward identity, lambda pinned on the validation domain; PRIMARY headline
    candidate) and T_i (within-set cross-fitted ceiling) — see design/W9-G5-PREREG.md
    sections 3 and 5. If the pinned lambda is 0, S is the raw map and any PASS is reported
    as a raw-transfer claim (card section 1);
  * refuses to score a set whose pilot screen record is missing, drifted, ineligible, or
    outside the card's section 3.2 bands; the screen is F-only and is never consulted for
    arm deltas;
  * refuses to score if any input's hash differs from the pinned manifest.

THE DECISION RULE (card section 6.1, ratified — equivalence bound, not the inherited
non-inferiority shape):

  PASS  iff, for the primary metric (Brier; log-loss co-primary, ECE secondary):
             1. the cluster-bootstrap 95% interval of the aggregate delta has upper bound <= +0.02;
             2. no single set has a point-estimate delta above +0.04;
             3. the artifact is not worse than the raw top probability beyond the margin on any
                set (condition 1 applied per set: the per-set interval's upper bound <= +0.02);
             4. all K sets are evaluated and reported (no set excluded, no set dropped);
  FAIL  iff the aggregate interval's lower bound > +0.02, or the artifact is worse than raw
             beyond the margin on any set (per-set interval lower bound > +0.02);
  INCONCLUSIVE otherwise — and INCONCLUSIVE is NOT a PASS.

  The headline verdict is the PRIMARY metric's and the headline candidate is S. The co-primary,
  secondary and D/A verdicts are computed and reported beside it; they never override the
  headline (the card does not give them that power), and a disagreement is flagged rather than
  silently absorbed.

INTERPRETATIONS (stated because the card's wording admits more than one reading; BOTH READINGS WERE
CONFIRMED BY THE OWNER ON 2026-12-07 and are recorded in `design/W9-G3-RATIFICATION-20261204.md`
section 7 and in `ctxvm/reports/RR-G3-READINGS-CONFIRMED-20261207.md`):
  * section 3.3 cross-fitting — the fit part is divided into 5 folds; for each fold an isotonic/1
    map is fitted on the OTHER four folds; each held-out row's T_i confidence is the MEAN of the
    five leave-one-fold-out maps applied to it. No held-out row is in the fit part, and no fit-part
    row is scored by a map that saw it. The card's phrase "out-of-fold prediction set" is read as
    this cross-fitted prediction. Fold assignment is derived from the set's own recorded seed.
    CONFIRMED BY THE OWNER 2026-12-07.
  * section 4.2 exclusions — "attempted" is the number of corpus rows, "decoded" the number of
    corpus ids present in the capture, "excluded" the difference; raw rows with no corpus id are
    reported separately as `unexpected_rows`. A set with more than 2% excluded rows is
    INCONCLUSIVE, and it is not evaluated, so it cannot contribute to the aggregate.
    CONFIRMED BY THE OWNER 2026-12-07.
  * the within-set bootstrap uses the card's literal constants (n=2000, seed=42) for every set, so
    two sets of equal length share an index pattern; the resampled units are different rows, so
    this is harmless, and the card's constants are honoured literally.

NO COST, PAGING-QUALITY, MODEL-QUALITY, SAFETY, AVAILABILITY, REDACTION OR MODEL-DETERMINISM
CLAIM. The only determinism asserted is byte-stable recomputation of this evaluator's own output.
"""

import json
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from calibration_tools import brier, ece, isotonic_apply, isotonic_fit  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "calibration" / "g5" / "manifest.json"
LAMBDA_GRID = [i / 10 for i in range(11)]  # S arm: shrink weight, validation-pinned
HEADLINE_CANDIDATE = "S"                    # card section 3: S is the headline, D secondary
CANDIDATE_ARMS = ("A", "D", "S")
SCREEN_ROLES = ("fit", "validation", "test")
# card section 3.2 eligibility bands (inclusive flags are part of the frozen rule)
SCREEN_BANDS = {
    "test": {
        "accuracy": {"min": 0.55, "max": 0.98, "min_inclusive": True, "max_inclusive": True},
        "raw_brier": {"min": 0.02, "max": 0.30, "min_inclusive": True, "max_inclusive": True},
    },
    "fit": {
        "accuracy": {"min": 0.80, "max": 0.98, "min_inclusive": False, "max_inclusive": False},
    },
    "validation": {
        "accuracy": {"min": 0.70, "max": 0.98, "min_inclusive": False, "max_inclusive": False},
    },
}

# ---- frozen constants (card sections 2, 3.3, 3.5, 4.1, 4.2, 6.1) --------------------
BOOTSTRAP_N = 2000
BOOTSTRAP_SEED = 42
ECE_BINS = 10
LOG_LOSS_CLIP = 1e-6
MARGIN = 0.02             # absolute, in the metric's own units (E1)
PER_SET_GUARD = 0.04      # twice the margin; an anti-masking guard, NOT multiplicity control
MIN_SETS = 5
CROSS_FIT_FOLDS = 5
EXCLUDED_FRACTION_LIMIT = 0.02
DIGITS = 6
PRIMARY = "brier"
CO_PRIMARY = "logloss"
SECONDARY = "ece"
METRICS = (PRIMARY, CO_PRIMARY, SECONDARY)


class Drift(SystemExit):
    pass


# ---- small helpers -------------------------------------------------------------------
def sha256_file(path: pathlib.Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: pathlib.Path) -> list:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def top_probability(record: dict) -> float:
    return float(max(record["probabilities"].values()))


def logloss(confidences: list, correctness: list) -> float:
    """Card section 4.1: -mean[ y ln c + (1-y) ln(1-c) ], c clipped to [1e-6, 1-1e-6]."""
    total = 0.0
    for c, y in zip(confidences, correctness):
        cc = min(max(c, LOG_LOSS_CLIP), 1.0 - LOG_LOSS_CLIP)
        total += y * __import__("math").log(cc) + (1.0 - y) * __import__("math").log(1.0 - cc)
    return -total / len(confidences)


def metrics(confidences: list, correctness: list) -> dict:
    return {
        "ece": ece(confidences, correctness, bins=ECE_BINS),
        "brier": brier(confidences, correctness),
        "logloss": logloss(confidences, correctness),
        "accuracy": sum(1 for y in correctness if y) / len(correctness),
    }


def percentile_ci(values: list, n: int = BOOTSTRAP_N) -> list:
    values = sorted(values)
    return [round(values[int(0.025 * (n - 1))], DIGITS), round(values[int(0.975 * (n - 1))], DIGITS)]


def paired_bootstrap(conf_a: list, correct_a: list, conf_b: list, correct_b: list,
                     metric, n: int = BOOTSTRAP_N, seed: int = BOOTSTRAP_SEED) -> list:
    """Percentile bootstrap over ROWS (within a set). Returns the bootstrap deltas b - a."""
    rng = random.Random(seed)
    size = len(conf_a)
    out = []
    for _ in range(n):
        idx = [rng.randrange(size) for _ in range(size)]
        a = metric([conf_a[i] for i in idx], [correct_a[i] for i in idx])
        b = metric([conf_b[i] for i in idx], [correct_b[i] for i in idx])
        out.append(b - a)
    return out


def cluster_bootstrap(per_set_deltas: list, n: int = BOOTSTRAP_N, seed: int = BOOTSTRAP_SEED) -> list:
    """Percentile bootstrap over SETS (the headline interval). The aggregate is recomputed from
    the resampled per-set records: the mean of the resampled per-set deltas."""
    rng = random.Random(seed)
    k = len(per_set_deltas)
    out = []
    for _ in range(n):
        picks = [per_set_deltas[rng.randrange(k)] for _ in range(k)]
        out.append(sum(picks) / k)
    return out


# ---- the within-set fit T_i (card section 3.3) -----------------------------------------
def cross_fitted_confidences(fit_rows: list, heldout_rows: list, seed) -> list:
    """Cross-fitted isotonic/1 predictions for the held-out rows.

    The fit part is split into CROSS_FIT_FOLDS folds by the set's own recorded seed; for each fold
    an isotonic/1 map is fitted on the OTHER folds and applied to the held-out rows; each held-out
    row's confidence is the mean of those maps' outputs."""
    rng = random.Random(f"{seed}:folds")
    order = list(range(len(fit_rows)))
    rng.shuffle(order)
    folds = {i: pos % CROSS_FIT_FOLDS for pos, i in enumerate(order)}
    heldout_top = [top_probability(r["record"]) for r in heldout_rows]
    per_fold = []
    for f in range(CROSS_FIT_FOLDS):
        pairs = [(top_probability(fit_rows[i]["record"]), 1.0 if fit_rows[i]["correct"] else 0.0)
                 for i in order if folds[i] != f]
        points = isotonic_fit(pairs)
        per_fold.append([isotonic_apply(points, x) for x in heldout_top])
    return [sum(col) / len(col) for col in zip(*per_fold)]


# ---- the corpus manifest --------------------------------------------------------------
def verify_pinned(root: pathlib.Path, entry: dict, what: str) -> pathlib.Path:
    path = (root / entry["path"]).resolve()
    if not path.exists():
        raise SystemExit(f"g5-eval: pinned input missing: {entry['path']} ({what})")
    actual = sha256_file(path)
    if actual != entry["sha256"]:
        raise SystemExit(f"g5-eval: DRIFT on {what} {entry['path']}\n"
                         f"  manifest sha256 {entry['sha256']}\n"
                         f"  file     sha256 {actual}")
    return path


def load_manifest(root: pathlib.Path = ROOT) -> dict:
    if not MANIFEST.exists():
        raise SystemExit(f"g5-eval: corpus manifest missing: {MANIFEST}\n"
                         "         the corpus must be frozen and manifested before any scoring")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    # the apply path (E2), this evaluator and the screen tool are pinned too
    verify_pinned(root, manifest["artifact"], "artifact")
    verify_pinned(root, manifest["apply_path"], "apply-path module")
    deps = manifest.get("apply_path_deps") or []
    if not deps:
        raise SystemExit("g5-eval: the manifest must pin the apply path's import chain "
                         "(apply_path_deps) — the numbers come through it")
    for dep in deps:
        verify_pinned(root, dep, "apply-path dependency")
    verify_pinned(root, manifest["evaluator"], "evaluator")
    if "screen_tool" not in manifest:
        raise SystemExit("g5-eval: the manifest must pin the pilot screen tool (screen_tool) — "
                         "the card's section 3.5 gate")
    verify_pinned(root, manifest["screen_tool"], "screen tool")
    for section in SCREEN_ROLES:
        entries = manifest.get(section)
        if entries is None:
            raise SystemExit(f"g5-eval: manifest has no '{section}' section — "
                             "the G5 manifest must pin fit, validation and test corpora")
        for s in entries:
            for key in ("corpus", "split", "policy", "capture", "raw",
                        "pilot", "pilot_capture", "pilot_meta", "screen"):
                if key not in s:
                    raise SystemExit(f"g5-eval: set {s['id']} has no pinned '{key}' — "
                                     "the capture + pilot-screen stages of the corpus manifest are "
                                     "required before scoring")
                verify_pinned(root, s[key], f"set {s['id']} {key}")
            check_screen_record(root, section, s)
    if not manifest["fit"]:
        raise SystemExit("g5-eval: the diverse-fit corpus is empty — arm D cannot be fitted")
    if len(manifest["validation"]) != 1:
        raise SystemExit(f"g5-eval: expected exactly one validation domain, found {len(manifest['validation'])}")
    if not manifest["test"]:
        raise SystemExit("g5-eval: the test roster is empty")
    check_disjointness(root, manifest)
    return manifest


def _sha_hex(value: str) -> str:
    return value.removeprefix("sha256:")


def _band_ok(spec: dict, value: float) -> bool:
    lo = value >= spec["min"] if spec["min_inclusive"] else value > spec["min"]
    hi = value <= spec["max"] if spec["max_inclusive"] else value < spec["max"]
    return lo and hi


def screen_bands_ok(role: str, accuracy: float, raw_brier: float) -> tuple:
    """Card section 3.2: F-only eligibility. Returns (ok, reason)."""
    bands = SCREEN_BANDS[role]
    if not _band_ok(bands["accuracy"], accuracy):
        lo, hi = bands["accuracy"]["min"], bands["accuracy"]["max"]
        shape = ("[" if bands["accuracy"]["min_inclusive"] else "(") + f"{lo}, {hi}" + \
                ("]" if bands["accuracy"]["max_inclusive"] else ")")
        return False, f"accuracy {accuracy:.6f} outside {shape}"
    if "raw_brier" in bands and not _band_ok(bands["raw_brier"], raw_brier):
        lo, hi = bands["raw_brier"]["min"], bands["raw_brier"]["max"]
        shape = ("[" if bands["raw_brier"]["min_inclusive"] else "(") + f"{lo}, {hi}" + \
                ("]" if bands["raw_brier"]["max_inclusive"] else ")")
        return False, f"raw Brier {raw_brier:.6f} outside {shape}"
    return True, "eligible"


def screen_stats(root: pathlib.Path, entry: dict) -> dict:
    """Recompute the card section 3.2 F-only pilot statistics from the pinned pilot capture."""
    pilot = load_jsonl(root / entry["pilot"]["path"])
    raw = load_jsonl(root / entry["pilot_capture"]["path"])
    by_id = {r["id"]: r for r in raw}
    decoded = [r for r in pilot if r["id"] in by_id]
    if len(decoded) != len(pilot) or len(by_id) != len(pilot):
        raise SystemExit(f"g5-eval: pilot capture for set {entry['id']} is incomplete or has "
                         f"unexpected rows (pilot={len(pilot)}, decoded={len(decoded)}, raw={len(by_id)})")
    correct = [1.0 if by_id[r["id"]]["correct"] else 0.0 for r in pilot]
    tops = [top_probability(by_id[r["id"]]["record"]) for r in pilot]
    return {"n": len(pilot), "decoded": len(decoded),
            "accuracy": sum(correct) / len(correct),
            "raw_brier": brier(tops, correct)}


def check_screen_record(root: pathlib.Path, section: str, entry: dict) -> None:
    """Refuse to score a set whose pilot screen record is drifted, ineligible or outside band."""
    record = json.loads((root / entry["screen"]["path"]).read_text(encoding="utf-8"))
    if record.get("schema") != "umpire-g5-screen/0.1":
        raise SystemExit(f"g5-eval: set {entry['id']} screen record has schema "
                         f"{record.get('schema')!r}, expected 'umpire-g5-screen/0.1'")
    if record.get("role") != section or record.get("set_id") != entry["id"]:
        raise SystemExit(f"g5-eval: set {entry['id']} screen record is for "
                         f"{record.get('set_id')!r}/{record.get('role')!r}")
    for key, pinned in (("pilot_corpus", "pilot"), ("pilot_capture", "pilot_capture"),
                        ("capture_meta", "pilot_meta")):
        if _sha_hex(record.get(key, {}).get("sha256", "")) != _sha_hex(entry[pinned]["sha256"]):
            raise SystemExit(f"g5-eval: DRIFT on set {entry['id']} screen {key} — the screen "
                             "record does not pin the manifest's file")
    stats = screen_stats(root, entry)
    recorded = record.get("stats") or {}
    for key in ("n", "decoded"):
        if recorded.get(key) != stats[key]:
            raise SystemExit(f"g5-eval: set {entry['id']} screen {key} drifted "
                             f"(record {recorded.get(key)!r}, recomputed {stats[key]!r})")
    for key in ("accuracy", "raw_brier"):
        if abs(float(recorded.get(key, -1)) - stats[key]) > 1e-6:
            raise SystemExit(f"g5-eval: set {entry['id']} screen {key} drifted "
                             f"(record {recorded.get(key)!r}, recomputed {stats[key]:.6f})")
    ok, reason = screen_bands_ok(section, stats["accuracy"], stats["raw_brier"])
    if record.get("eligible") is not True or not ok:
        raise SystemExit(f"g5-eval: set {entry['id']} is NOT eligible on the pilot screen "
                         f"({record.get('reason') or reason}) — the roster must be frozen before scoring")


def _norm_text(text: str) -> str:
    """Normalized row text for cross-corpus disjointness (same rule as the builder)."""
    import re as _re
    n = _re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    n = _re.sub(r"\s+", " ", n).strip()
    return _re.sub(r"\s*case \d+\s*$", "", n).strip()


def check_disjointness(root: pathlib.Path, manifest: dict) -> None:
    """Re-refuse at load: vocabularies and corpus rows disjoint across fit/validation/test."""
    label_seen: dict = {}
    row_seen: dict = {}
    for section in ("fit", "validation", "test"):
        for entry in manifest[section]:
            for lab in entry["labels"]:
                if lab in label_seen:
                    raise SystemExit(f"g5-eval: DISJOINTNESS label {lab!r} in both {label_seen[lab]} and "
                                     f"{entry['id']} ({section}) — test/fit/validation vocabularies must be disjoint")
                label_seen[lab] = f"{entry['id']} ({section})"
            for key in ("corpus", "pilot"):
                for row in load_jsonl(root / entry[key]["path"]):
                    n = _norm_text(row.get("message", ""))
                    if n and n in row_seen:
                        raise SystemExit(f"g5-eval: DISJOINTNESS row text collides between {row_seen[n]} and "
                                         f"{entry['id']} ({section}, {key}) row {row.get('id')!r}")
                    if n:
                        row_seen[n] = f"{entry['id']} ({section}, {key})"


def fit_diverse_map(root: pathlib.Path, manifest: dict) -> list:
    """Arm D: pooled isotonic fit over every captured diverse-fit row (all splits)."""
    pairs = []
    for entry in manifest["fit"]:
        for row in load_jsonl(root / entry["raw"]["path"]):
            pairs.append((top_probability(row["record"]), 1.0 if row["correct"] else 0.0))
    if not pairs:
        raise SystemExit("g5-eval: no diverse-fit capture rows — arm D cannot be fitted")
    return isotonic_fit(pairs)


def select_lambda(root: pathlib.Path, manifest: dict, points: list) -> float:
    """Arm S: Brier-minimal shrink weight on the validation domain only (ties -> smallest lambda)."""
    entry = manifest["validation"][0]
    rows = load_jsonl(root / entry["raw"]["path"])
    tops = [top_probability(r["record"]) for r in rows]
    correct = [1.0 if r["correct"] else 0.0 for r in rows]
    best_lam, best = LAMBDA_GRID[0], None
    for lam in LAMBDA_GRID:
        confs = [lam * isotonic_apply(points, x) + (1.0 - lam) * x for x in tops]
        score = brier(confs, correct)
        if best is None or score < best - 1e-12:
            best_lam, best = lam, score
    return best_lam


def verdict_candidate(agg_ci, ti_points, raw_cis, all_evaluated, n_sets) -> str:
    """The ratified G3 rule, applied to one candidate arm's deltas (same check order)."""
    if n_sets < MIN_SETS or not all_evaluated:
        return "INCONCLUSIVE"
    if agg_ci is None:
        return "INCONCLUSIVE"
    if agg_ci[0] > MARGIN:
        return "FAIL"
    if any(ci[0] > MARGIN for ci in raw_cis):
        return "FAIL"
    if agg_ci[1] > MARGIN:
        return "INCONCLUSIVE"
    if any(d > PER_SET_GUARD for d in ti_points):
        return "INCONCLUSIVE"
    if any(ci[1] > MARGIN for ci in raw_cis):
        return "INCONCLUSIVE"
    return "PASS"


# ---- per-set evaluation ---------------------------------------------------------------
def evaluate_set(root: pathlib.Path, s: dict, points: list, d_points: list, lam: float) -> dict:
    corpus = load_jsonl(root / s["corpus"]["path"])
    raw = load_jsonl(root / s["raw"]["path"])
    corpus_by_id = {r["id"]: r for r in corpus}
    raw_by_id = {r["id"]: r for r in raw}

    decoded_ids = [i for i in corpus_by_id if i in raw_by_id]
    unexpected = [i for i in raw_by_id if i not in corpus_by_id]
    attempted = len(corpus_by_id)
    decoded = len(decoded_ids)
    excluded = attempted - decoded
    excluded_fraction = (excluded / attempted) if attempted else 1.0

    fit_rows = [raw_by_id[i] for i in decoded_ids if corpus_by_id[i]["split"] == "train"]
    held_rows = [raw_by_id[i] for i in decoded_ids if corpus_by_id[i]["split"] == "test"]
    split_meta = json.loads((root / s["split"]["path"]).read_text(encoding="utf-8"))
    seed = split_meta["per_set_seed"]

    record = {
        "id": s["id"],
        "labels": s.get("labels"),
        "population": s.get("population"),
        "independence": s.get("independence"),
        "n_corpus_rows": attempted,
        "decoded": decoded,
        "attempted": attempted,
        "excluded": excluded,
        "excluded_fraction": round(excluded_fraction, 6),
        "unexpected_rows": len(unexpected),
        "n_fit_rows": len(fit_rows),
        "n_heldout_rows": len(held_rows),
        "per_set_seed": seed,
    }

    if excluded_fraction > EXCLUDED_FRACTION_LIMIT:
        record["status"] = "not evaluable (>2% excluded rows)"
        record["verdict"] = "INCONCLUSIVE"
        return record
    if len(held_rows) == 0 or len(fit_rows) == 0:
        record["status"] = "not evaluable (no held-out or no fit rows)"
        record["verdict"] = "INCONCLUSIVE"
        return record

    correct = [1.0 if r["correct"] else 0.0 for r in held_rows]
    top = [top_probability(r["record"]) for r in held_rows]
    artifact_conf = [isotonic_apply(points, x) for x in top]          # E2 apply path (arm A)
    diverse_conf = [isotonic_apply(d_points, x) for x in top]         # arm D (primary)
    shrunk_conf = [lam * a + (1.0 - lam) * x for a, x in zip(artifact_conf, top)]  # arm S
    ti_conf = cross_fitted_confidences(fit_rows, held_rows, seed)

    arms = {"A": artifact_conf, "D": diverse_conf, "S": shrunk_conf}
    arm_metrics = {k: metrics(v, correct) for k, v in arms.items()}
    ti = metrics(ti_conf, correct)
    raw_m = metrics(top, correct)

    record["artifact"] = {k: round(v, DIGITS) for k, v in arm_metrics["A"].items()}
    record["diverse_fit"] = {k: round(v, DIGITS) for k, v in arm_metrics["D"].items()}
    record["shrunk"] = {k: round(v, DIGITS) for k, v in arm_metrics["S"].items()}
    record["lambda_shrunk"] = lam
    record["t_i_cross_fitted"] = {k: round(v, DIGITS) for k, v in ti.items()}
    record["raw_top_probability"] = {k: round(v, DIGITS) for k, v in raw_m.items()}

    record["candidates"] = {}
    for cand, confs in arms.items():
        cm = arm_metrics[cand]
        cand_rec = {"delta_vs_t_i": {}, "delta_vs_raw": {}}
        for name in METRICS:
            fn = {"ece": lambda c, y: ece(c, y, bins=ECE_BINS), "brier": brier, "logloss": logloss}[name]
            cand_rec["delta_vs_t_i"][name] = {
                "delta": round(cm[name] - ti[name], DIGITS),
                "ci95": percentile_ci(paired_bootstrap(ti_conf, correct, confs, correct, fn)),
            }
            cand_rec["delta_vs_raw"][name] = {
                "delta": round(cm[name] - raw_m[name], DIGITS),
                "ci95": percentile_ci(paired_bootstrap(top, correct, confs, correct, fn)),
            }
        record["candidates"][cand] = cand_rec
    # top-level deltas are the PRIMARY candidate (S), for the shared verdict/report machinery
    record["delta_vs_t_i"] = record["candidates"]["S"]["delta_vs_t_i"]
    record["delta_vs_raw"] = record["candidates"]["S"]["delta_vs_raw"]
    record["status"] = "evaluated"
    return record


# ---- the decision rule (card section 6.1) ----------------------------------------------
def verdict_for(metric: str, aggregate: dict, sets: list) -> str:
    """PASS / FAIL / INCONCLUSIVE for one metric, from the per-set records and the aggregate."""
    if len(sets) < MIN_SETS:
        return "INCONCLUSIVE"
    if any(s.get("status") != "evaluated" for s in sets):
        return "INCONCLUSIVE"
    if aggregate[metric]["ci95"][0] > MARGIN:
        return "FAIL"
    if any(s["delta_vs_raw"][metric]["ci95"][0] > MARGIN for s in sets):
        return "FAIL"
    if aggregate[metric]["ci95"][1] > MARGIN:
        return "INCONCLUSIVE"
    if any(s["delta_vs_t_i"][metric]["delta"] > PER_SET_GUARD for s in sets):
        return "INCONCLUSIVE"
    if any(s["delta_vs_raw"][metric]["ci95"][1] > MARGIN for s in sets):
        return "INCONCLUSIVE"
    return "PASS"


def _aggregate(sets: list, cand: str, metric: str) -> dict:
    deltas = []
    for s in sets:
        if s.get("status") == "evaluated":
            deltas.append(s["candidates"][cand]["delta_vs_t_i"][metric]["delta"])
    if not deltas:
        return {"delta": None, "ci95": None, "n_sets": 0}
    return {"delta": round(sum(deltas) / len(deltas), DIGITS),
            "ci95": percentile_ci(cluster_bootstrap(deltas)), "n_sets": len(deltas)}


def _candidate_verdicts(sets: list, aggregates: dict, cand: str) -> dict:
    all_ev = all(s.get("status") == "evaluated" for s in sets) and len(sets) > 0
    out = {}
    for metric in METRICS:
        agg = aggregates[cand][metric]
        ti_points = [s["candidates"][cand]["delta_vs_t_i"][metric]["delta"]
                     for s in sets if s.get("status") == "evaluated"]
        raw_cis = [s["candidates"][cand]["delta_vs_raw"][metric]["ci95"]
                   for s in sets if s.get("status") == "evaluated"]
        out[metric] = verdict_candidate(agg["ci95"], ti_points, raw_cis, all_ev, len(sets))
    return out


def compute(root: pathlib.Path = ROOT) -> dict:
    manifest = load_manifest(root)
    artifact = json.loads((root / manifest["artifact"]["path"]).read_text(encoding="utf-8"))
    points = artifact["isotonic"]["points"]
    d_points = fit_diverse_map(root, manifest)
    lam = select_lambda(root, manifest, points)

    sets = [evaluate_set(root, s, points, d_points, lam) for s in manifest["test"]]
    evaluated = [s for s in sets if s.get("status") == "evaluated"]

    aggregates = {cand: {name: _aggregate(sets, cand, name) for name in METRICS}
                  for cand in CANDIDATE_ARMS}
    candidate_verdicts = {cand: _candidate_verdicts(sets, aggregates, cand)
                          for cand in CANDIDATE_ARMS}
    verdicts = candidate_verdicts[HEADLINE_CANDIDATE]
    headline = verdicts[PRIMARY]

    return {
        "schema": "umpire-g5-verdict/0.1",
        "design": "design/W9-G5-PREREG.md (ratified 2026-12-14); rule carried from W9-G3 §6.1",
        "artifact": artifact.get("data_version"),
        "corpus_manifest_sha256": sha256_file(root / "calibration" / "g5" / "manifest.json"),
        "apply_path": manifest["apply_path"]["path"],
        "bootstrap": {"n": BOOTSTRAP_N, "seed": BOOTSTRAP_SEED,
                      "within_set": "percentile, rows", "across_sets": "percentile, clusters (sets)"},
        "constants": {"margin": MARGIN, "margin_units": "absolute, in each metric's own units (E1)",
                      "per_set_guard": PER_SET_GUARD, "per_set_guard_note":
                      "anti-masking guard, not a multiplicity correction",
                      "ece_bins": ECE_BINS, "log_loss_clip": LOG_LOSS_CLIP,
                      "min_sets": MIN_SETS, "cross_fit_folds": CROSS_FIT_FOLDS,
                      "excluded_fraction_limit": EXCLUDED_FRACTION_LIMIT,
                      "lambda_grid": LAMBDA_GRID, "lambda_shrunk": lam,
                      "screen_bands": SCREEN_BANDS},
        "primary": PRIMARY, "co_primary": CO_PRIMARY, "secondary": SECONDARY,
        "headline_candidate": HEADLINE_CANDIDATE,
        "k_declared": manifest.get("k"), "k_evaluated": len(evaluated),
        "k_fit_declared": manifest.get("k_fit"), "k_validation_declared": manifest.get("k_validation"),
        "sets": sets,
        "aggregate": aggregates[HEADLINE_CANDIDATE],
        "aggregates": aggregates,
        "verdicts": verdicts,
        "candidate_verdicts": candidate_verdicts,
        "verdict": headline,
        "co_primary_disagrees": verdicts[CO_PRIMARY] != headline,
        "claim_ceiling": ("screened-regime claim only (card sections 2 and 8); if lambda=0 the "
                          "headline PASS is a raw-transfer claim (card section 1); nothing wider"),
    }


# ---- modes ----------------------------------------------------------------------------
def report(res: dict) -> int:
    print(f"artifact {res['artifact']} | bootstrap n={res['bootstrap']['n']} seed={res['bootstrap']['seed']} "
          f"| margin {res['constants']['margin']} (absolute, per metric)")
    for s in res["sets"]:
        print(f"\n=== {s['id']}  [{s['status']}]  held-out n={s['n_heldout_rows']} "
              f"fit n={s['n_fit_rows']}  decoded/attempted/excluded = "
              f"{s['decoded']}/{s['attempted']}/{s['excluded']}")
        if s.get("status") != "evaluated":
            continue
        for name in METRICS:
            sh = s["candidates"]["S"]["delta_vs_t_i"][name]
            sr = s["candidates"]["S"]["delta_vs_raw"][name]
            d = s["candidates"]["D"]["delta_vs_t_i"][name]
            a = s["candidates"]["A"]["delta_vs_t_i"][name]
            print(f"    {name:8s} S {s['shrunk'][name]:.4f}  D {s['diverse_fit'][name]:.4f}  "
                  f"A {s['artifact'][name]:.4f}  T_i {s['t_i_cross_fitted'][name]:.4f}  "
                  f"ΔS(T_i) {sh['delta']:+.4f} [{sh['ci95'][0]:+.4f}, {sh['ci95'][1]:+.4f}]   "
                  f"ΔS(raw) {sr['delta']:+.4f} [{sr['ci95'][0]:+.4f}, {sr['ci95'][1]:+.4f}]   "
                  f"ΔD(T_i) {d['delta']:+.4f}  ΔA(T_i) {a['delta']:+.4f}")
    print()
    for name in METRICS:
        agg = res["aggregate"][name]
        ci = agg["ci95"]
        ci_txt = f"[{ci[0]:+.4f}, {ci[1]:+.4f}]" if ci else "[not computable]"
        d_txt = f"{agg['delta']:+.4f}" if agg["delta"] is not None else "n/a"
        print(f"aggregate(S) {name:8s} Δ {d_txt} {ci_txt}  over {agg['n_sets']} set(s)  "
              f"-> {res['verdicts'][name]}")
    print(f"\nVERDICT (headline candidate S, primary {PRIMARY}): {res['verdict']}")
    if res["constants"]["lambda_shrunk"] == 0:
        print("NOTE: lambda=0 pinned on validation — S is the raw map; any PASS is a "
              "raw-transfer claim (card section 1).")
    if res["co_primary_disagrees"]:
        print(f"NOTE: the co-primary ({CO_PRIMARY}) verdict differs: {res['verdicts'][CO_PRIMARY]} "
              "— reported, not absorbed (the card gives the headline to the primary only).")
    return 0


def main(argv: list) -> int:
    mode = argv[0] if argv else "report"
    res = compute()

    if mode == "report":
        return report(res)

    if mode in ("write", "check") and len(argv) > 1:
        path = pathlib.Path(argv[1])
        if mode == "write":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(f"wrote {path}")
            return 0
        if not path.exists():
            print(f"no committed verdict at {path}", file=sys.stderr)
            return 2
        committed = json.loads(path.read_text(encoding="utf-8"))
        if committed.get("sets") != res["sets"] or committed.get("aggregate") != res["aggregate"] \
                or committed.get("verdicts") != res["verdicts"] \
                or committed.get("candidate_verdicts") != res["candidate_verdicts"] \
                or committed.get("constants", {}).get("lambda_shrunk") != res["constants"].get("lambda_shrunk") \
                or committed.get("headline_candidate") != res["headline_candidate"] \
                or committed.get("verdict") != res["verdict"] \
                or committed.get("k_evaluated") != res["k_evaluated"]:
            print("g5-eval: DRIFT", file=sys.stderr)
            old_sets = committed.get("sets")
            if isinstance(old_sets, dict):
                old_by_id = old_sets
            elif isinstance(old_sets, list):
                old_by_id = {s.get("id"): s for s in old_sets if isinstance(s, dict)}
            else:
                old_by_id = {}
            for s in res["sets"]:
                if old_by_id.get(s["id"]) != s:
                    print(f"  - set {s['id']} differs", file=sys.stderr)
            if committed.get("aggregate") != res["aggregate"]:
                print("  - aggregate differs", file=sys.stderr)
            if committed.get("verdicts") != res["verdicts"]:
                print("  - verdicts differ", file=sys.stderr)
            if committed.get("verdict") != res["verdict"]:
                print("  - headline verdict differs", file=sys.stderr)
            return 1
        print(f"g5-eval: OK — {len(res['sets'])} set(s) reproduce; verdict {res['verdict']}")
        return 0

    print("usage: g5_eval.py [report | write PATH | check PATH]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""G7 evaluator — post-G6 calibration transfer with a 36-row caller check (umpire-side).

RATIFIED MACHINERY for `design/W9-G7-PREREG.md` (RATIFIED 2026-12-22; Q1-Q5, pre-capture
amendment 2026-12-22 pinning fit-stratum overlap priority easy > hard_mixed > mid). This
card authorizes no capture, decode, model call, spend or verdict by itself; a separate
owner capture authorization is still required. The module makes the ratified evaluator
testable offline.

Contract carried from G3-G6 plus the ratified G7 card:
  * modes: report | write PATH | check PATH;
  * offline; stdlib-only PLUS `spec/calibration_tools.py` (the apply path; the manifest
    pins it, its import dependency, this evaluator, the screen tool, the roster and the
    artifact);
  * idempotent and byte-stable: same inputs give the same bytes; fixed constants inside;
  * bootstrap n=2000, seed=42; ECE bins=10; log-loss clip 1e-6; margin 0.02; per-set
    guard +0.04; aggregate raw CI upper 0.00; K=10 test sets; cross-fit folds=5; excluded
    fraction limit 2%; check subset = 36 rows (12 per label from the 288-row fit
    partition); selection tie tolerance 1e-12;
  * arms: `M_platt36` (PRIMARY, headline), `Z_platt`, `Z_temp`, `D_iso`, `A`,
    `scratch_iso36`, `scratch_platt36`, `F` (raw), `T_i` (within-set cross-fitted
    ceiling). `scratch_m` for M's descriptive contrast is `scratch_platt36`;
  * Q1 Option A: every vocabulary has pairwise-distinct first-character initials; the
    F-only pilot screen, fit strata, validation regimes, Q1 fields and descriptive
    overconfidence tag are recomputed and re-checked here;
  * refuses to score when the manifest/roster/screen/check-subset or any pinned input
    drifted, or when labels or normalized rows overlap across corpora and pilots.

THE DECISION RULE (G7 prereg section 6, per metric; Brier primary, log-loss co-primary,
ECE secondary):
  PASS iff all K=10 test sets are evaluated (<= 2% excluded rows per set) and
       1. CI_upper(mean_i Delta_i(X, T_i)) <= +0.02;
       2. max_i Delta_i(X, T_i) <= +0.04 (point estimates);
       3. CI_upper(mean_i Delta_i(X, raw_i)) <= 0.00;
       4. max_i Delta_i(X, raw_i) <= +0.04 (point estimates).
  FAIL iff CI_lower(mean_i Delta_i(X, T_i)) > +0.02, OR
       CI_lower(mean_i Delta_i(X, raw_i)) > +0.02, OR any set has
       CI_lower(Delta_i(X, raw_i)) > +0.04.
  INCONCLUSIVE otherwise — and INCONCLUSIVE is NEVER a PASS.
  A Brier PASS is never reported as an unqualified G7 PASS when the co-primary log-loss
  verdict is FAIL; a Brier PASS with log-loss INCONCLUSIVE is stated in those words.

NO COST, COST-SAVING, PAGING-QUALITY, MODEL-QUALITY, SAFETY, AVAILABILITY, REDACTION OR
MODEL-OUTPUT-DETERMINISM CLAIM. The only determinism asserted is byte-stable
recomputation of this evaluator's own output (and page-table derivation where stated
elsewhere). The claim ceiling is screened synthetic agent-assisted single-author sets.
"""

import json
import math
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from calibration_tools import brier, ece, isotonic_apply, isotonic_fit  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMA = "umpire-g7-verdict/0.1"
MANIFEST_SCHEMA = "umpire-g7-corpus/0.1"
SCREEN_SCHEMA = "umpire-g7-screen/0.1"
ROSTER_SCHEMA = "umpire-g7-roster/0.1"
CHECK_SCHEMA = "umpire-g7-check/0.1"
SEED = 7
EXPECTED_HOST_SHA256 = "sha256:1e769fcd99223f5a"
EXPECTED_ARTIFACT_VERSION = "cal-v1:057a5a35a9d4ec71"
PILOT_N = 60
LOW_CONF_TOP = 0.95
CONFIDENT_MAX_LOW = 6
MIXED_MIN_LOW = 15
HARD_MIXED_MIN_LOW = 12
OVERCONFIDENCE_MARGIN = 0.03
CHECK_PER_LABEL = 12
CHECK_ROWS = 36
EXPECTED_K_TEST = 10
EXPECTED_K_FIT = 6
EXPECTED_K_VALIDATION = 3
FIT_STRATA = ("easy", "mid", "hard_mixed")
FIT_STRATA_PRIORITY = ("easy", "hard_mixed", "mid")
FIT_PER_STRATUM = {"easy": 2, "mid": 2, "hard_mixed": 2}
VALIDATION_REGIMES = ("easy", "confident_mid", "mixed")
SUPPORT_LABELS = {"billing", "other", "sales", "technical"}
CANDIDATE_ARMS = ("M_platt36", "Z_platt", "Z_temp", "D_iso", "A",
                  "scratch_iso36", "scratch_platt36")
HEADLINE_CANDIDATE = "M_platt36"
SCRATCH_M_ARM = "scratch_platt36"

# ---- frozen grids (prereg section 3.1) ------------------------------------------------
LAMBDA_GRID = [i / 10 for i in range(11)]  # 0.0 .. 1.0
TAU_GRID = [
    (0.5, 0.25), (1.0, 0.25), (2.0, 0.25), (4.0, 0.25), (8.0, 0.25),
    (0.5, 0.5), (1.0, 0.5), (2.0, 0.5), (4.0, 0.5), (8.0, 0.5),
    (0.5, 1.0), (1.0, 1.0), (2.0, 1.0), (4.0, 1.0), (8.0, 1.0),
]
A0_GRID = [round(0.02 * i, 2) for i in range(1, 61)]       # 0.02 .. 1.20
B0_GRID = [round(-2.0 + 0.05 * j, 2) for j in range(81)]   # -2.00 .. 2.00
A_MAP_GRID = [round(0.04 * i, 2) for i in range(1, 36)]    # 0.04 .. 1.40
B_MAP_GRID = [round(-3.0 + 0.1 * j, 2) for j in range(61)]  # -3.00 .. 3.00
TEMP_GRID = [round(0.5 + 0.05 * i, 2) for i in range(191)]  # 0.50 .. 10.00

# ---- frozen decision constants (prereg section 6) -------------------------------------
BOOTSTRAP_N = 2000
BOOTSTRAP_SEED = 42
ECE_BINS = 10
LOG_LOSS_CLIP = 1e-6
MARGIN = 0.02
PER_SET_GUARD = 0.04
RAW_AGG_CI_UPPER = 0.00
TIE_TOL = 1e-12
FIT_TIE_TOL = 1e-15
CROSS_FIT_FOLDS = 5
EXCLUDED_FRACTION_LIMIT = 0.02
DIGITS = 6
PRIMARY = "brier"
CO_PRIMARY = "logloss"
SECONDARY = "ece"
METRICS = (PRIMARY, CO_PRIMARY, SECONDARY)

# ---- screen rules (must match calibration/g7_screen.py; differential test) -------------
Q1_RULE = "Option A: every label has a pairwise-distinct first character"
FIT_STRATUM_RULE = (
    "F-only fit strata with priority easy > hard_mixed > mid: "
    "easy iff accuracy in [0.90,0.98) and low-top <= 6/60; "
    "mid iff accuracy in [0.80,0.90); "
    "hard_mixed iff accuracy in [0.65,0.80) or (accuracy in [0.72,0.88) and low-top >= 12/60)"
)
VALIDATION_REGIME_RULE = (
    "F-only validation regimes: easy iff accuracy in [0.90,0.98) and raw Brier in [0.02,0.08]; "
    "confident_mid iff accuracy in (0.75,0.90) and low-top <= 6/60; "
    "mixed iff accuracy in (0.70,0.90) and low-top >= 15/60"
)
OVERCONFIDENCE_RULE = (
    "F-only descriptive tag: mean raw top probability - pilot accuracy >= +0.03 "
    "(not an eligibility floor for M_platt36)"
)
TEST_BAND = {
    "accuracy": {"min": 0.65, "max": 0.97, "min_inclusive": True, "max_inclusive": True},
    "raw_brier": {"min": 0.02, "max": 0.28, "min_inclusive": True, "max_inclusive": True},
}
FIT_RULES = {
    "easy": {
        "accuracy": {"min": 0.90, "max": 0.98, "min_inclusive": True, "max_inclusive": False},
        "low_top_max": CONFIDENT_MAX_LOW,
    },
    "mid": {
        "accuracy": {"min": 0.80, "max": 0.90, "min_inclusive": True, "max_inclusive": False},
    },
    "hard_mixed": {
        "any_of": [
            {"accuracy": {"min": 0.65, "max": 0.80, "min_inclusive": True, "max_inclusive": False}},
            {"accuracy": {"min": 0.72, "max": 0.88, "min_inclusive": True, "max_inclusive": False},
             "low_top_min": HARD_MIXED_MIN_LOW},
        ],
    },
}
VALIDATION_RULES = {
    "easy": {
        "accuracy": {"min": 0.90, "max": 0.98, "min_inclusive": True, "max_inclusive": False},
        "raw_brier": {"min": 0.02, "max": 0.08, "min_inclusive": True, "max_inclusive": True},
    },
    "confident_mid": {
        "accuracy": {"min": 0.75, "max": 0.90, "min_inclusive": False, "max_inclusive": False},
        "low_top_max": CONFIDENT_MAX_LOW,
    },
    "mixed": {
        "accuracy": {"min": 0.70, "max": 0.90, "min_inclusive": False, "max_inclusive": False},
        "low_top_min": MIXED_MIN_LOW,
    },
}
SCREEN_BANDS = {"test": TEST_BAND, "fit": FIT_RULES, "validation": VALIDATION_RULES}


class Drift(SystemExit):
    pass


# ---- small helpers --------------------------------------------------------------------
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


def logit(p: float) -> float:
    p = min(max(float(p), 1e-12), 1.0 - 1e-12)
    return math.log(p / (1.0 - p))


def sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def logloss(confidences: list, correctness: list) -> float:
    total = 0.0
    for c, y in zip(confidences, correctness):
        cc = min(max(float(c), LOG_LOSS_CLIP), 1.0 - LOG_LOSS_CLIP)
        yy = 1.0 if y else 0.0
        total += yy * math.log(cc) + (1.0 - yy) * math.log(1.0 - cc)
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
    return [round(values[int(0.025 * (n - 1))], DIGITS),
            round(values[int(0.975 * (n - 1))], DIGITS)]


def cluster_bootstrap(per_set_deltas: list, n: int = BOOTSTRAP_N,
                      seed: int = BOOTSTRAP_SEED) -> list:
    rng = random.Random(seed)
    k = len(per_set_deltas)
    out = []
    for _ in range(n):
        picks = [per_set_deltas[rng.randrange(k)] for _ in range(k)]
        out.append(sum(picks) / k)
    return out


def cross_fitted_confidences(fit_rows: list, heldout_rows: list, seed) -> list:
    """Cross-fitted isotonic/1 predictions for the held-out rows (G3-G6 contract)."""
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


# ---- screen recomputation (matches calibration/g7_screen.py) ---------------------------
def _band_ok(spec: dict, value: float) -> bool:
    lo = value >= spec["min"] if spec["min_inclusive"] else value > spec["min"]
    hi = value <= spec["max"] if spec["max_inclusive"] else value < spec["max"]
    return lo and hi


def _band_shape(spec: dict) -> str:
    return (("[" if spec["min_inclusive"] else "(") + f"{spec['min']}, {spec['max']}"
            + ("]" if spec["max_inclusive"] else ")"))


def _rule_matches(rule: dict, accuracy: float, raw_brier: float, low_rows: int) -> bool:
    if "any_of" in rule:
        return any(_rule_matches(sub, accuracy, raw_brier, low_rows) for sub in rule["any_of"])
    if "accuracy" in rule and not _band_ok(rule["accuracy"], accuracy):
        return False
    if "raw_brier" in rule and not _band_ok(rule["raw_brier"], raw_brier):
        return False
    if "low_top_max" in rule and not (low_rows <= rule["low_top_max"]):
        return False
    if "low_top_min" in rule and not (low_rows >= rule["low_top_min"]):
        return False
    return True


def initial_check(labels: list) -> dict:
    labels = list(labels)
    if not labels or any(not isinstance(lab, str) or not lab for lab in labels):
        raise SystemExit("g7-eval: labels must be non-empty strings")
    by_initial = {}
    for lab in labels:
        by_initial.setdefault(lab[0], []).append(lab)
    shared = {ch: ls for ch, ls in sorted(by_initial.items()) if len(ls) > 1}
    return {
        "rule": Q1_RULE,
        "labels": labels,
        "initials": [lab[0] for lab in labels],
        "distinct": not shared,
        "shared_initials": shared,
    }


def fit_stratum(accuracy: float, low_rows: int, pilot_n: int = PILOT_N) -> dict:
    matches = [name for name in FIT_STRATA_PRIORITY
               if _rule_matches(FIT_RULES[name], accuracy, 0.0, low_rows)]
    return {
        "rule": FIT_STRATUM_RULE,
        "priority": list(FIT_STRATA_PRIORITY),
        "threshold": LOW_CONF_TOP,
        "pilot_n": pilot_n,
        "low_confidence_rows": low_rows,
        "confident_max": CONFIDENT_MAX_LOW,
        "hard_mixed_min": HARD_MIXED_MIN_LOW,
        "matched": matches,
        "stratum": matches[0] if matches else None,
        "rules": FIT_RULES,
    }


def validation_regime(accuracy: float, raw_brier: float, low_rows: int,
                      pilot_n: int = PILOT_N) -> dict:
    matches = [name for name in VALIDATION_REGIMES
               if _rule_matches(VALIDATION_RULES[name], accuracy, raw_brier, low_rows)]
    return {
        "rule": VALIDATION_REGIME_RULE,
        "regimes": list(VALIDATION_REGIMES),
        "threshold": LOW_CONF_TOP,
        "pilot_n": pilot_n,
        "low_confidence_rows": low_rows,
        "confident_max": CONFIDENT_MAX_LOW,
        "mixed_min": MIXED_MIN_LOW,
        "matched": matches,
        "regime": matches[0] if matches else None,
        "rules": VALIDATION_RULES,
    }


def overconfidence_tag(tops: list, accuracy: float) -> dict:
    n = len(tops)
    mean_top = sum(tops) / n if n else 0.0
    delta = round(mean_top - accuracy, 6)
    return {
        "rule": OVERCONFIDENCE_RULE,
        "threshold": OVERCONFIDENCE_MARGIN,
        "pilot_n": n,
        "mean_top": round(mean_top, 6),
        "accuracy": round(accuracy, 6),
        "mean_top_minus_accuracy": delta,
        "tag": "overconfident" if delta >= OVERCONFIDENCE_MARGIN else "not_overconfident",
        "applied_as_floor": False,
    }


def eligibility(role: str, accuracy: float, raw_brier: float, low_rows: int,
                q1_ok: bool = True, shared_initials: dict = None,
                pilot_n: int = PILOT_N) -> tuple:
    if role not in SCREEN_BANDS:
        raise SystemExit(f"g7-eval: unknown role {role!r}")
    failures = []
    parts = []
    if role == "test":
        if not _band_ok(TEST_BAND["accuracy"], accuracy):
            failures.append(f"accuracy {accuracy:.6f} outside {_band_shape(TEST_BAND['accuracy'])}")
        else:
            parts.append(f"accuracy {accuracy:.6f} in {_band_shape(TEST_BAND['accuracy'])}")
        if not _band_ok(TEST_BAND["raw_brier"], raw_brier):
            failures.append(f"raw Brier {raw_brier:.6f} outside {_band_shape(TEST_BAND['raw_brier'])}")
        else:
            parts.append(f"raw Brier {raw_brier:.6f} in {_band_shape(TEST_BAND['raw_brier'])}")
    elif role == "fit":
        info = fit_stratum(accuracy, low_rows, pilot_n)
        if info["stratum"] is None:
            failures.append(
                f"accuracy {accuracy:.6f} with {low_rows}/{pilot_n} low-top rows does not match "
                "any G7 fit stratum (easy / mid / hard_mixed)")
        else:
            parts.append(f"fit stratum {info['stratum']} (matched {','.join(info['matched'])})")
    else:
        info = validation_regime(accuracy, raw_brier, low_rows, pilot_n)
        if info["regime"] is None:
            failures.append(
                f"accuracy {accuracy:.6f}, raw Brier {raw_brier:.6f}, {low_rows}/{pilot_n} low-top rows "
                "does not match any G7 validation regime (easy / confident_mid / mixed)")
        else:
            parts.append(f"validation regime {info['regime']}")
    if not q1_ok:
        detail = "; ".join(f"'{ch}': {'/'.join(ls)}"
                           for ch, ls in sorted((shared_initials or {}).items()))
        failures.append(f"Q1 shared first-character initials ({detail})")
    if failures:
        return False, "ineligible: " + "; ".join(failures)
    parts.append("Q1 initials distinct")
    return True, "eligible: " + "; ".join(parts)


def screen_stats_from_rows(pilot: list, raw_rows: list) -> dict:
    """Recompute the F-only pilot statistics from pilot rows and raw capture."""
    raw_by_id = {r["id"]: r for r in raw_rows}
    if len(raw_by_id) != len(raw_rows):
        raise SystemExit("g7-eval: duplicate ids in pilot capture")
    decoded = [r for r in pilot if r["id"] in raw_by_id]
    if len(decoded) != len(pilot) or len(raw_by_id) != len(pilot):
        raise SystemExit(f"g7-eval: pilot capture is incomplete or has unexpected rows "
                         f"(pilot={len(pilot)}, decoded={len(decoded)}, raw={len(raw_by_id)})")
    correct = [1.0 if raw_by_id[r["id"]]["correct"] else 0.0 for r in pilot]
    tops = [top_probability(raw_by_id[r["id"]]["record"]) for r in pilot]
    return {"n": len(pilot), "decoded": len(decoded),
            "accuracy": sum(correct) / len(correct),
            "raw_brier": brier(tops, correct),
            "tops": tops, "correct": correct}


# ---- manifest / pins / screen integrity ------------------------------------------------
def _sha_hex(value: str) -> str:
    return (value or "").removeprefix("sha256:")


def verify_pinned(root: pathlib.Path, entry: dict, what: str) -> pathlib.Path:
    if not isinstance(entry, dict) or "path" not in entry or "sha256" not in entry:
        raise SystemExit(f"g7-eval: malformed pin for {what}")
    path = (root / entry["path"]).resolve()
    if not path.exists():
        raise SystemExit(f"g7-eval: pinned input missing: {entry['path']} ({what})")
    actual = sha256_file(path)
    if actual != entry["sha256"]:
        raise SystemExit(f"g7-eval: DRIFT on {what} {entry['path']}\n"
                         f"  manifest sha256 {entry['sha256']}\n"
                         f"  file     sha256 {actual}")
    return path


def _norm_text(text: str) -> str:
    import re as _re
    n = _re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    n = _re.sub(r"\s+", " ", n).strip()
    return _re.sub(r"\s*case \d+\s*$", "", n).strip()


def check_disjointness(root: pathlib.Path, manifest: dict) -> None:
    label_seen: dict = {}
    row_seen: dict = {}
    for section in ("fit", "validation", "test"):
        for entry in manifest[section]:
            labels = entry.get("labels")
            if not isinstance(labels, list) or len(labels) != 3 or len(set(labels)) != 3:
                raise SystemExit(f"g7-eval: set {entry['id']} must have exactly 3 distinct labels")
            for lab in labels:
                if lab in SUPPORT_LABELS:
                    raise SystemExit(f"g7-eval: set {entry['id']} label {lab!r} collides with "
                                     "the support corpus vocabulary")
                if lab in label_seen:
                    raise SystemExit(f"g7-eval: DISJOINTNESS label {lab!r} in both {label_seen[lab]} "
                                     f"and {entry['id']} ({section})")
                label_seen[lab] = f"{entry['id']} ({section})"
            for key in ("corpus", "pilot"):
                for row in load_jsonl(root / entry[key]["path"]):
                    n = _norm_text(row.get("message", ""))
                    if not n:
                        raise SystemExit(f"g7-eval: empty row message in {entry['id']} ({key}) "
                                         f"row {row.get('id')!r}")
                    if n in row_seen:
                        raise SystemExit(f"g7-eval: DISJOINTNESS row text collides between "
                                         f"{row_seen[n]} and {entry['id']} ({section}, {key}) "
                                         f"row {row.get('id')!r}")
                    row_seen[n] = f"{entry['id']} ({section}, {key})"


def check_screen_record(root: pathlib.Path, section: str, entry: dict) -> dict:
    """Recompute and refuse a drifted, ineligible or inconsistent G7 pilot screen record."""
    record = json.loads((root / entry["screen"]["path"]).read_text(encoding="utf-8"))
    if record.get("schema") != SCREEN_SCHEMA:
        raise SystemExit(f"g7-eval: set {entry['id']} screen record has schema "
                         f"{record.get('schema')!r}, expected {SCREEN_SCHEMA!r}")
    if record.get("role") != section or record.get("set_id") != entry["id"]:
        raise SystemExit(f"g7-eval: set {entry['id']} screen record is for "
                         f"{record.get('set_id')!r}/{record.get('role')!r}")
    for key, pinned in (("pilot_corpus", "pilot"), ("pilot_capture", "pilot_capture"),
                        ("capture_meta", "pilot_meta")):
        if _sha_hex((record.get(key) or {}).get("sha256", "")) != _sha_hex(entry[pinned]["sha256"]):
            raise SystemExit(f"g7-eval: DRIFT on set {entry['id']} screen {key} — the screen "
                             "record does not pin the manifest's file")
    if record.get("seed") != SEED:
        raise SystemExit(f"g7-eval: set {entry['id']} screen seed drifted")
    if record.get("bands") != SCREEN_BANDS[section]:
        raise SystemExit(f"g7-eval: set {entry['id']} screen bands drifted from the G7 card")

    pilot = load_jsonl(root / entry["pilot"]["path"])
    pilot_raw = load_jsonl(root / entry["pilot_capture"]["path"])
    try:
        stats = screen_stats_from_rows(pilot, pilot_raw)
    except SystemExit as exc:
        raise SystemExit(f"g7-eval: set {entry['id']} {exc}") from None
    recorded = record.get("stats") or {}
    for key in ("n", "decoded"):
        if recorded.get(key) != stats[key]:
            raise SystemExit(f"g7-eval: set {entry['id']} screen {key} drifted "
                             f"(record {recorded.get(key)!r}, recomputed {stats[key]!r})")
    for key in ("accuracy", "raw_brier"):
        if abs(float(recorded.get(key, -1)) - stats[key]) > 1e-6:
            raise SystemExit(f"g7-eval: set {entry['id']} screen {key} drifted "
                             f"(record {recorded.get(key)!r}, recomputed {stats[key]:.6f})")
    if stats["n"] != PILOT_N:
        raise SystemExit(f"g7-eval: set {entry['id']} pilot has {stats['n']} rows; "
                         f"protocol requires {PILOT_N}")

    labels = entry.get("labels")
    expected_q1 = initial_check(labels)
    if record.get("q1") != expected_q1:
        raise SystemExit(f"g7-eval: set {entry['id']} screen Q1 fields drifted from the "
                         "manifest labels / recomputed initials")
    if not expected_q1["distinct"]:
        raise SystemExit(f"g7-eval: set {entry['id']} vocabulary shares first-character "
                         f"initials and is not eligible under Q1 Option A "
                         f"({expected_q1['shared_initials']})")

    pilot_by_id = {r["id"]: r for r in pilot}
    if len(pilot_by_id) != len(pilot):
        raise SystemExit(f"g7-eval: set {entry['id']} pilot has duplicate row ids")
    raw_by_id = {r["id"]: r for r in pilot_raw}
    for rid, prow in pilot_by_id.items():
        rrow = raw_by_id[rid]
        if rrow.get("gold") is not None and rrow.get("gold") != prow.get("gold"):
            raise SystemExit(f"g7-eval: set {entry['id']} pilot capture gold drifted for {rid}")
        key = (rrow.get("record") or {}).get("key")
        if bool(key == prow.get("gold")) != bool(rrow.get("correct")):
            raise SystemExit(f"g7-eval: set {entry['id']} pilot capture 'correct' disagrees "
                             f"with record key for {rid}")
    low_rows = sum(1 for t in stats["tops"] if t < LOW_CONF_TOP)
    accuracy, raw_brier = stats["accuracy"], stats["raw_brier"]
    fit_obj = fit_stratum(accuracy, low_rows, stats["n"]) if section == "fit" else None
    val_obj = validation_regime(accuracy, raw_brier, low_rows, stats["n"]) if section == "validation" else None
    over_obj = overconfidence_tag(stats["tops"], accuracy)
    ok, reason = eligibility(section, accuracy, raw_brier, low_rows,
                             expected_q1["distinct"], expected_q1["shared_initials"], stats["n"])

    if section == "fit":
        if record.get("validation_regime") is not None:
            raise SystemExit(f"g7-eval: set {entry['id']} non-validation candidate carries "
                             "validation_regime fields")
        if record.get("fit_stratum") != fit_obj:
            raise SystemExit(f"g7-eval: set {entry['id']} screen fit stratum drifted from the "
                             "recomputed F-only pilot stats")
        if not fit_obj or fit_obj.get("stratum") not in FIT_STRATA:
            raise SystemExit(f"g7-eval: set {entry['id']} has no valid G7 fit stratum")
        if entry.get("fit_stratum") != fit_obj["stratum"]:
            raise SystemExit(f"g7-eval: set {entry['id']} manifest fit_stratum "
                             f"{entry.get('fit_stratum')!r} != screen stratum "
                             f"{fit_obj['stratum']!r}")
    elif section == "validation":
        if record.get("fit_stratum") is not None:
            raise SystemExit(f"g7-eval: set {entry['id']} non-fit candidate carries fit_stratum fields")
        if record.get("validation_regime") != val_obj:
            raise SystemExit(f"g7-eval: set {entry['id']} screen validation regime drifted from "
                             "the recomputed F-only pilot stats")
        if not val_obj or val_obj.get("regime") not in VALIDATION_REGIMES:
            raise SystemExit(f"g7-eval: set {entry['id']} has no valid G7 validation regime")
        if entry.get("validation_regime") != val_obj["regime"]:
            raise SystemExit(f"g7-eval: set {entry['id']} manifest validation_regime "
                             f"{entry.get('validation_regime')!r} != screen regime "
                             f"{val_obj['regime']!r}")
    else:
        if record.get("fit_stratum") is not None or record.get("validation_regime") is not None:
            raise SystemExit(f"g7-eval: set {entry['id']} test candidate carries "
                             "fit_stratum/validation_regime fields")

    if record.get("overconfidence") != over_obj:
        raise SystemExit(f"g7-eval: set {entry['id']} screen overconfidence tag drifted from "
                         "the recomputed F-only pilot stats")
    if record.get("eligible") is not True or not ok:
        raise SystemExit(f"g7-eval: set {entry['id']} is NOT eligible on the pilot screen "
                         f"({record.get('reason') or reason})")
    if record.get("reason") != reason:
        raise SystemExit(f"g7-eval: set {entry['id']} screen reason drifted from the "
                         "recomputed G7 eligibility rule")
    return stats


def load_manifest(root: pathlib.Path = ROOT) -> dict:
    manifest_path = root / "calibration" / "g7" / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"g7-eval: corpus manifest missing: {manifest_path}\n"
                         "         the corpus must be frozen and manifested before any scoring")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != MANIFEST_SCHEMA:
        raise SystemExit(f"g7-eval: manifest schema is {manifest.get('schema')!r}, expected "
                         f"{MANIFEST_SCHEMA!r}")
    verify_pinned(root, manifest["artifact"], "artifact")
    verify_pinned(root, manifest["apply_path"], "apply-path module")
    deps = manifest.get("apply_path_deps") or []
    if not deps:
        raise SystemExit("g7-eval: the manifest must pin the apply path's import chain "
                         "(apply_path_deps)")
    for dep in deps:
        verify_pinned(root, dep, "apply-path dependency")
    verify_pinned(root, manifest["evaluator"], "evaluator")
    if "screen_tool" not in manifest:
        raise SystemExit("g7-eval: the manifest must pin the pilot screen tool (screen_tool)")
    verify_pinned(root, manifest["screen_tool"], "screen tool")
    if "roster" not in manifest:
        raise SystemExit("g7-eval: the manifest must pin the G7 roster (roster)")
    verify_pinned(root, manifest["roster"], "roster")

    seen_ids = set()
    fit_tags = {}
    validation_tags = {}
    for section in ("fit", "validation", "test"):
        entries = manifest.get(section)
        if entries is None:
            raise SystemExit(f"g7-eval: manifest has no '{section}' section")
        for s in entries:
            sid = s.get("id")
            if sid in seen_ids:
                raise SystemExit(f"g7-eval: duplicate set id {sid!r} in manifest")
            seen_ids.add(sid)
            required = ["corpus", "split", "policy", "capture", "raw",
                        "pilot", "pilot_capture", "pilot_meta", "screen"]
            if section in ("validation", "test"):
                required.append("check")
            elif "check" in s:
                raise SystemExit(f"g7-eval: fit domain {sid} must not carry a check subset")
            for key in required:
                if key not in s:
                    raise SystemExit(f"g7-eval: set {sid} has no pinned '{key}'")
                verify_pinned(root, s[key], f"set {sid} {key}")
            check_screen_record(root, section, s)
            if section == "fit":
                fit_tags[sid] = s.get("fit_stratum")
            elif section == "validation":
                validation_tags[sid] = s.get("validation_regime")
    if len(manifest.get("fit", [])) != EXPECTED_K_FIT:
        raise SystemExit(f"g7-eval: fit roster has {len(manifest.get('fit', []))} domain(s); "
                         f"G7 requires {EXPECTED_K_FIT}")
    if len(manifest.get("validation", [])) != EXPECTED_K_VALIDATION:
        raise SystemExit(f"g7-eval: validation roster has {len(manifest.get('validation', []))} "
                         f"domain(s); G7 requires {EXPECTED_K_VALIDATION}")
    if len(manifest.get("test", [])) != EXPECTED_K_TEST:
        raise SystemExit(f"g7-eval: test roster has {len(manifest.get('test', []))} set(s); "
                         f"G7 requires K={EXPECTED_K_TEST}")
    for stratum, need in FIT_PER_STRATUM.items():
        got = [sid for sid, tag in fit_tags.items() if tag == stratum]
        if len(got) != need:
            raise SystemExit(f"g7-eval: fit stratum {stratum!r} has {len(got)} selected set(s), "
                             f"need {need}")
    if sorted(validation_tags.values()) != sorted(VALIDATION_REGIMES):
        raise SystemExit(f"g7-eval: validation roster must cover exactly one each of "
                         f"{list(VALIDATION_REGIMES)}; got {validation_tags}")
    if manifest.get("fit_strata") != fit_tags:
        raise SystemExit("g7-eval: manifest fit_strata does not match the fit entries")
    if manifest.get("validation_regimes") != validation_tags:
        raise SystemExit("g7-eval: manifest validation_regimes does not match the validation entries")
    if manifest.get("k") != EXPECTED_K_TEST or manifest.get("k_fit") != EXPECTED_K_FIT \
            or manifest.get("k_validation") != EXPECTED_K_VALIDATION:
        raise SystemExit("g7-eval: manifest k / k_fit / k_validation counts disagree with G7")

    roster_path = verify_pinned(root, manifest["roster"], "roster")
    roster = json.loads(roster_path.read_text(encoding="utf-8"))
    if roster.get("schema") != ROSTER_SCHEMA:
        raise SystemExit(f"g7-eval: roster schema is {roster.get('schema')!r}, expected "
                         f"{ROSTER_SCHEMA!r}")
    for section in ("fit", "validation", "test"):
        ids = [e["id"] for e in manifest[section]]
        if sorted(roster.get(section, [])) != sorted(ids):
            raise SystemExit(f"g7-eval: roster {section} selection does not match the manifest")
    if roster.get("fit_strata") != fit_tags:
        raise SystemExit("g7-eval: roster fit_strata does not match the manifest")
    if roster.get("validation_regimes") != validation_tags:
        raise SystemExit("g7-eval: roster validation_regimes does not match the manifest")

    check_disjointness(root, manifest)
    manifest["_fit_strata"] = dict(sorted(fit_tags.items()))
    manifest["_validation_regimes"] = dict(sorted(validation_tags.items()))
    return manifest


def expected_check_subset(corpus_rows: list, labels: list, set_id: str) -> tuple:
    """Deterministic 36-row check subset from the fit partition, 12 per label."""
    fit_rows = [r for r in corpus_rows if r.get("split") == "train"]
    per_label = {}
    all_ids = []
    for lab in labels:
        rows = sorted((r for r in fit_rows if r.get("gold") == lab), key=lambda r: r["id"])
        n = len(rows)
        if n < CHECK_PER_LABEL:
            raise SystemExit(f"g7-eval: set {set_id} label {lab!r} has only {n} fit rows for "
                             f"the {CHECK_ROWS}-row check subset")
        idxs = [(i * n) // CHECK_PER_LABEL for i in range(CHECK_PER_LABEL)]
        if len(set(idxs)) != CHECK_PER_LABEL:
            raise SystemExit(f"g7-eval: set {set_id} label {lab!r} check indices collide ({idxs})")
        ids = [rows[j]["id"] for j in idxs]
        per_label[lab] = ids
        all_ids.extend(ids)
    return per_label, sorted(all_ids)


def load_set_inputs(root: pathlib.Path, entry: dict) -> dict:
    corpus = load_jsonl(root / entry["corpus"]["path"])
    raw = load_jsonl(root / entry["raw"]["path"])
    cids = [r["id"] for r in corpus]
    if len(set(cids)) != len(cids):
        raise SystemExit(f"g7-eval: set {entry['id']} corpus has duplicate row ids")
    corpus_by_id = {r["id"]: r for r in corpus}
    raw_by_id = {r["id"]: r for r in raw}
    if len(raw_by_id) != len(raw):
        raise SystemExit(f"g7-eval: set {entry['id']} raw capture has duplicate row ids")
    decoded_ids = [cid for cid in cids if cid in raw_by_id]
    unexpected = [rid for rid in raw_by_id if rid not in corpus_by_id]
    attempted = len(cids)
    decoded = len(decoded_ids)
    excluded = attempted - decoded
    excluded_fraction = (excluded / attempted) if attempted else 1.0
    fit_rows = [raw_by_id[i] for i in decoded_ids if corpus_by_id[i].get("split") == "train"]
    held_rows = [raw_by_id[i] for i in decoded_ids if corpus_by_id[i].get("split") == "test"]
    split_meta = json.loads((root / entry["split"]["path"]).read_text(encoding="utf-8"))
    if "per_set_seed" not in split_meta:
        raise SystemExit(f"g7-eval: set {entry['id']} split.json has no per_set_seed")
    seed = split_meta["per_set_seed"]
    out = {
        "corpus": corpus, "corpus_by_id": corpus_by_id, "raw_by_id": raw_by_id,
        "attempted": attempted, "decoded": decoded, "excluded": excluded,
        "excluded_fraction": excluded_fraction, "unexpected": unexpected,
        "fit_rows": fit_rows, "held_rows": held_rows, "seed": seed,
        "check_obj": None, "check_ids": None, "check_rows": None, "missing_check": None,
    }
    if "check" in entry:
        check_obj = json.loads((root / entry["check"]["path"]).read_text(encoding="utf-8"))
        if check_obj.get("schema") != CHECK_SCHEMA:
            raise SystemExit(f"g7-eval: set {entry['id']} check subset schema is "
                             f"{check_obj.get('schema')!r}, expected {CHECK_SCHEMA!r}")
        if check_obj.get("set_id") != entry["id"]:
            raise SystemExit(f"g7-eval: set {entry['id']} check subset is for "
                             f"{check_obj.get('set_id')!r}")
        if check_obj.get("n") != CHECK_ROWS:
            raise SystemExit(f"g7-eval: set {entry['id']} check subset has n="
                             f"{check_obj.get('n')!r}, expected {CHECK_ROWS}")
        exp_per_label, exp_ids = expected_check_subset(corpus, entry["labels"], entry["id"])
        if check_obj.get("labels") != list(entry["labels"]) \
                or check_obj.get("per_label_row_ids") != exp_per_label \
                or check_obj.get("row_ids") != exp_ids:
            raise SystemExit(f"g7-eval: set {entry['id']} check subset does not reproduce the "
                             "frozen deterministic 36-row check rule")
        check_ids = list(check_obj["row_ids"])
        if len(check_ids) != CHECK_ROWS or len(set(check_ids)) != CHECK_ROWS:
            raise SystemExit(f"g7-eval: set {entry['id']} check subset must have 36 unique row ids")
        missing_check = [rid for rid in check_ids if rid not in raw_by_id]
        check_rows = [] if missing_check else [raw_by_id[rid] for rid in check_ids]
        for rid in check_ids:
            crow = corpus_by_id.get(rid)
            if crow is None or crow.get("split") != "train":
                raise SystemExit(f"g7-eval: set {entry['id']} check row {rid!r} is not in the "
                                 "fit partition")
        out.update({"check_obj": check_obj, "check_ids": check_ids,
                    "check_rows": check_rows, "missing_check": missing_check})
    return out


# ---- frozen maps and arms --------------------------------------------------------------
def fit_platt(rows: list) -> tuple:
    """Global Platt prior (a0,b0) minimizing Brier on the pooled fit rows."""
    pairs = [(logit(top_probability(r["record"])), 1.0 if r["correct"] else 0.0) for r in rows]
    best = None
    for a in A0_GRID:
        for b in B0_GRID:
            sse = 0.0
            for x, y in pairs:
                d = sigmoid(a * x + b) - y
                sse += d * d
            if best is None or sse < best[0] - FIT_TIE_TOL:
                best = (sse, a, b)
    return best[1], best[2]


def fit_temperature(rows: list) -> float:
    """1-parameter 3-label temperature scaling on pooled fit rows (Brier grid)."""
    probs = [[float(v) for v in r["record"]["probabilities"].values()] for r in rows]
    ys = [1.0 if r["correct"] else 0.0 for r in rows]
    best = None
    for t in TEMP_GRID:
        confs = []
        for vec in probs:
            scaled = [max(v, 1e-12) ** (1.0 / t) for v in vec]
            total = sum(scaled)
            confs.append(max(scaled) / total)
        br = brier(confs, ys)
        if best is None or br < best[0] - FIT_TIE_TOL:
            best = (br, t)
    return best[1]


def apply_temperature(row: dict, t: float) -> float:
    vec = [max(float(v), 1e-12) for v in row["record"]["probabilities"].values()]
    scaled = [v ** (1.0 / t) for v in vec]
    return max(scaled) / sum(scaled)


def apply_platt(rows: list, a: float, b: float, lam: float = 1.0) -> list:
    out = []
    for r in rows:
        top = top_probability(r["record"])
        p = sigmoid(a * logit(top) + b)
        out.append(lam * p + (1.0 - lam) * top)
    return out


def apply_iso(rows: list, points: list, lam: float = 1.0) -> list:
    out = []
    for r in rows:
        top = top_probability(r["record"])
        p = isotonic_apply(points, top)
        out.append(lam * p + (1.0 - lam) * top)
    return out


def check_sse_grid(check_rows: list) -> list:
    """Base SSE grid for MAP adaptation, in frozen A_MAP_GRID x B_MAP_GRID order."""
    pairs = [(logit(top_probability(r["record"])), 1.0 if r["correct"] else 0.0)
             for r in check_rows]
    grid = []
    for a in A_MAP_GRID:
        row = []
        for b in B_MAP_GRID:
            sse = 0.0
            for x, y in pairs:
                d = sigmoid(a * x + b) - y
                sse += d * d
            row.append(sse)
        grid.append(row)
    return grid


def adapt_platt_map(grid: list, prior: tuple, tau: tuple) -> tuple:
    """MAP-regularized logit-Platt on the check rows: penalty tau_a(a-a0)^2+tau_b(b-b0)^2."""
    a0, b0 = prior
    ta, tb = tau
    best = None
    for ia, a in enumerate(A_MAP_GRID):
        for ib, b in enumerate(B_MAP_GRID):
            sse = grid[ia][ib]
            sse += ta * (a - a0) ** 2 + tb * (b - b0) ** 2
            if best is None or sse < best[0] - FIT_TIE_TOL:
                best = (sse, a, b)
    return best[1], best[2]


# ---- bootstrap (paired rows, percentile; optimized with shared draws) -------------------
def make_draws(size: int, n: int = BOOTSTRAP_N, seed: int = BOOTSTRAP_SEED) -> list:
    """Precompute the exact index draws `random.Random(seed)` gives per bootstrap call."""
    rng = random.Random(seed)
    return [[rng.randrange(size) for _ in range(size)] for _ in range(n)]


def prep_vector(confs: list, correct: list) -> dict:
    """Per-row metric contributions for fast paired resampling."""
    brier_contrib = []
    logloss_contrib = []
    ece_bins = []
    ece_vals = []
    for c, y in zip(confs, correct):
        cf = float(c)
        yy = 1.0 if y else 0.0
        brier_contrib.append((cf - yy) ** 2)
        cc = min(max(cf, LOG_LOSS_CLIP), 1.0 - LOG_LOSS_CLIP)
        logloss_contrib.append(-(yy * math.log(cc) + (1.0 - yy) * math.log(1.0 - cc)))
        ece_bins.append(min(ECE_BINS - 1, max(0, int(cf * ECE_BINS))))
        ece_vals.append(cf - yy)
    return {
        "brier": brier_contrib,
        "logloss": logloss_contrib,
        "ece_bins": ece_bins,
        "ece_vals": ece_vals,
    }


def paired_ci_fast(prep_target: dict, prep_cand: dict, metric: str,
                   draws: list, size: int) -> list:
    """Percentile CI of metric(cand) - metric(target), paired row bootstrap.

    For Brier/log-loss the bootstrap difference is the mean of per-row loss
    differences. For ECE, (1/N) * sum_bins |sum(c-y) in bin| over the resample.
    """
    if metric in ("brier", "logloss"):
        diff = [b - a for a, b in zip(prep_target[metric], prep_cand[metric])]
        if size == 1:
            deltas = [diff[0]] * len(draws)
        else:
            get = diff.__getitem__
            deltas = [sum(map(get, draw)) / size for draw in draws]
    else:
        if size == 1:
            e_a = abs(prep_target["ece_vals"][0])
            e_b = abs(prep_cand["ece_vals"][0])
            deltas = [e_b - e_a] * len(draws)
        else:
            bins_a = prep_target["ece_bins"]
            vals_a = prep_target["ece_vals"]
            bins_b = prep_cand["ece_bins"]
            vals_b = prep_cand["ece_vals"]
            deltas = []
            for draw in draws:
                sums_a = [0.0] * ECE_BINS
                sums_b = [0.0] * ECE_BINS
                for i in draw:
                    sums_a[bins_a[i]] += vals_a[i]
                    sums_b[bins_b[i]] += vals_b[i]
                e_a = sum(abs(v) for v in sums_a) / size
                e_b = sum(abs(v) for v in sums_b) / size
                deltas.append(e_b - e_a)
    return percentile_ci(deltas, n=len(deltas))


def paired_bootstrap(conf_a: list, correct_a: list, conf_b: list, correct_b: list,
                     metric: str, n: int = BOOTSTRAP_N, seed: int = BOOTSTRAP_SEED) -> list:
    """Reference paired bootstrap over rows; returns deltas metric(b) - metric(a)."""
    rng = random.Random(seed)
    size = len(conf_a)
    fn = {"ece": lambda c, y: ece(c, y, bins=ECE_BINS),
          "brier": brier, "logloss": logloss}[metric]
    out = []
    for _ in range(n):
        idx = [rng.randrange(size) for _ in range(size)]
        a = fn([conf_a[i] for i in idx], [correct_a[i] for i in idx])
        b = fn([conf_b[i] for i in idx], [correct_b[i] for i in idx])
        out.append(b - a)
    return out


# ---- validation selection (prereg section 5.3) ------------------------------------------
SELECTION_RULE = (
    "G7 section 5.3 regret minimax: for each validation domain v, "
    "regret_v(x) = max(Brier_v(x) - Brier_v(T_v), Brier_v(x) - Brier_v(raw_v)); "
    "select the value minimizing max_v regret_v(x); ties -> first value in the frozen "
    "grid order (smallest lambda / frozen tau order); tolerance 1e-12; validation domains "
    "iterated in manifest id order; no test data enters this selection"
)


def _select_regret(curves_arm: dict, targets: dict, grid: list) -> dict:
    domains = sorted(curves_arm)
    if not domains:
        raise SystemExit("g7-eval: no validation domains for selection")
    per_domain_brier = {sid: [round(v, DIGITS) for v in curves_arm[sid]]
                        for sid in domains}
    per_domain_regret = {}
    for sid in domains:
        t_v, raw_v = targets[sid]
        per_domain_regret[sid] = [
            round(max(b - t_v, b - raw_v), DIGITS) for b in curves_arm[sid]
        ]
    max_regret_curve = []
    best_idx, best_regret = None, None
    for idx in range(len(grid)):
        reg = max(max(curves_arm[sid][idx] - targets[sid][0],
                      curves_arm[sid][idx] - targets[sid][1]) for sid in domains)
        max_regret_curve.append(reg)
        if best_regret is None or reg < best_regret - TIE_TOL:
            best_idx, best_regret = idx, reg
    return {
        "grid": grid,
        "per_domain_brier": per_domain_brier,
        "per_domain_regret": per_domain_regret,
        "max_regret": [round(v, DIGITS) for v in max_regret_curve],
        "selected_index": best_idx,
        "selected_max_regret": round(best_regret, DIGITS),
        "domains": domains,
    }


def select_validation(root: pathlib.Path, manifest: dict, a0: float, b0: float,
                      temp_star: float, d_points: list) -> tuple:
    """Return (targets, curves, validation_sets_info, selection_record)."""
    targets = {}
    curves = {"Z_platt": {}, "Z_temp": {}, "D_iso": {}, "M_platt36": {}}
    validation_sets = []
    for entry in sorted(manifest["validation"], key=lambda e: e["id"]):
        sid = entry["id"]
        info = load_set_inputs(root, entry)
        if info["excluded"] or info["unexpected"] or not info["fit_rows"] \
                or not info["held_rows"] or info.get("missing_check"):
            raise SystemExit(f"g7-eval: validation set {sid} is incomplete or has excluded/"
                             "unexpected rows; selection needs complete captures")
        held = info["held_rows"]
        check = info["check_rows"]
        if not check or len(check) != CHECK_ROWS:
            raise SystemExit(f"g7-eval: validation set {sid} has no complete 36-row check subset")
        ys = [1.0 if r["correct"] else 0.0 for r in held]
        tops = [top_probability(r["record"]) for r in held]
        ti_conf = cross_fitted_confidences(info["fit_rows"], held, info["seed"])
        t_v = brier(ti_conf, ys)
        raw_v = brier(tops, ys)
        targets[sid] = (t_v, raw_v)
        p_platt = [sigmoid(a0 * logit(t) + b0) for t in tops]
        temp_conf = [apply_temperature(r, temp_star) for r in held]
        iso_conf = [isotonic_apply(d_points, t) for t in tops]
        curves["Z_platt"][sid] = [
            brier([lam * p + (1.0 - lam) * t for p, t in zip(p_platt, tops)], ys)
            for lam in LAMBDA_GRID
        ]
        curves["Z_temp"][sid] = [
            brier([lam * tc + (1.0 - lam) * t for tc, t in zip(temp_conf, tops)], ys)
            for lam in LAMBDA_GRID
        ]
        curves["D_iso"][sid] = [
            brier([lam * ic + (1.0 - lam) * t for ic, t in zip(iso_conf, tops)], ys)
            for lam in LAMBDA_GRID
        ]
        grid = check_sse_grid(check)
        m_curve = []
        for tau in TAU_GRID:
            a_i, b_i = adapt_platt_map(grid, (a0, b0), tau)
            m_curve.append(brier(apply_platt(held, a_i, b_i), ys))
        curves["M_platt36"][sid] = m_curve
        validation_sets.append({
            "id": sid, "validation_regime": entry.get("validation_regime"),
            "n_fit_rows": len(info["fit_rows"]), "n_heldout_rows": len(held),
            "n_check_rows": len(check), "t_v": round(t_v, DIGITS),
            "raw_v": round(raw_v, DIGITS),
        })

    domains = sorted(targets)
    targets_rec = {sid: {"t_v": round(targets[sid][0], DIGITS),
                         "raw_v": round(targets[sid][1], DIGITS)} for sid in domains}
    selections = {}
    for arm in ("Z_platt", "Z_temp", "D_iso"):
        sel = _select_regret(curves[arm], targets, list(LAMBDA_GRID))
        lam = LAMBDA_GRID[sel["selected_index"]]
        sel.pop("selected_index")
        sel.pop("domains")
        sel["selected_lambda"] = lam
        sel["selected"] = lam
        selections[arm] = sel
    sel_m = _select_regret(curves["M_platt36"], targets,
                           [[ta, tb] for ta, tb in TAU_GRID])
    tau = TAU_GRID[sel_m["selected_index"]]
    sel_m.pop("selected_index")
    sel_m.pop("domains")
    sel_m["selected_tau"] = [tau[0], tau[1]]
    sel_m["selected"] = [tau[0], tau[1]]
    selections["M_platt36"] = sel_m
    selection_record = {
        "rule": SELECTION_RULE,
        "tolerance": TIE_TOL,
        "domain_order": domains,
        "targets": targets_rec,
        "arms": selections,
    }
    return targets, curves, validation_sets, selection_record


# ---- per-set evaluation ----------------------------------------------------------------
def evaluate_set(root: pathlib.Path, s: dict, artifact_points: list, fit_points: list,
                 a0: float, b0: float, temp_star: float, lambdas: dict,
                 tau: tuple) -> dict:
    """Score one held-out set with every G7 arm or mark it not evaluable."""
    info = load_set_inputs(root, s)
    attempted = info["attempted"]
    decoded = info["decoded"]
    excluded = info["excluded"]
    excluded_fraction = info["excluded_fraction"]
    check_rows = info.get("check_rows") or []
    record = {
        "id": s["id"],
        "labels": s.get("labels"),
        "population": s.get("population"),
        "independence": s.get("independence"),
        "validation_regime": s.get("validation_regime"),
        "attempted": attempted,
        "decoded": decoded,
        "excluded": excluded,
        "excluded_fraction": round(excluded_fraction, DIGITS),
        "unexpected_rows": len(info["unexpected"]),
        "n_fit_rows": len(info["fit_rows"]),
        "n_heldout_rows": len(info["held_rows"]),
        "n_check_rows": len(check_rows),
        "per_set_seed": info["seed"],
    }
    if excluded_fraction > EXCLUDED_FRACTION_LIMIT:
        record["status"] = "not evaluable (>2% excluded rows)"
        return record
    if not info["fit_rows"] or not info["held_rows"]:
        record["status"] = "not evaluable (no held-out or no fit rows)"
        return record
    if info.get("check_obj") is None or info.get("missing_check") \
            or len(check_rows) != CHECK_ROWS:
        record["status"] = "not evaluable (incomplete 36-row check subset)"
        return record

    held = info["held_rows"]
    fit = info["fit_rows"]
    check = check_rows
    ys = [1.0 if r["correct"] else 0.0 for r in held]
    tops = [top_probability(r["record"]) for r in held]

    # global prior arm Z_platt (before lambda shrink)
    z_platt_base = [sigmoid(a0 * logit(t) + b0) for t in tops]
    lam_zp = lambdas["Z_platt"]
    z_platt = [lam_zp * p + (1.0 - lam_zp) * t for p, t in zip(z_platt_base, tops)]

    # global temperature arm Z_temp
    temp_base = [apply_temperature(r, temp_star) for r in held]
    lam_zt = lambdas["Z_temp"]
    z_temp = [lam_zt * p + (1.0 - lam_zt) * t for p, t in zip(temp_base, tops)]

    # global pooled isotonic arm D_iso
    d_base = [isotonic_apply(fit_points, t) for t in tops]
    lam_d = lambdas["D_iso"]
    d_iso = [lam_d * p + (1.0 - lam_d) * t for p, t in zip(d_base, tops)]

    # support artifact arm A
    arm_a = [isotonic_apply(artifact_points, t) for t in tops]

    # 36-row check scratch controls
    check_pairs = [(top_probability(r["record"]), 1.0 if r["correct"] else 0.0)
                   for r in check]
    scratch_iso_points = isotonic_fit(check_pairs)
    scratch_iso = [isotonic_apply(scratch_iso_points, t) for t in tops]
    sa, sb = fit_platt(check)
    scratch_platt = apply_platt(held, sa, sb)

    # headline M_platt36: MAP-adapt global prior (a0,b0) on the 36-row check
    grid = check_sse_grid(check)
    ma, mb = adapt_platt_map(grid, (a0, b0), tuple(tau))
    m_conf = apply_platt(held, ma, mb)

    # ceiling T_i: within-set cross-fitted isotonic/1 over the 288-row fit part
    ti_conf = cross_fitted_confidences(fit, held, info["seed"])

    raw_arms = {
        "M_platt36": m_conf,
        "Z_platt": z_platt,
        "Z_temp": z_temp,
        "D_iso": d_iso,
        "A": arm_a,
        "scratch_iso36": scratch_iso,
        "scratch_platt36": scratch_platt,
    }
    all_confs = dict(raw_arms)
    all_confs["F"] = tops
    all_confs["T_i"] = ti_conf
    raw_metrics = {name: metrics(confs, ys) for name, confs in all_confs.items()}
    record["arms"] = {name: {k: round(v, DIGITS) for k, v in m.items()}
                      for name, m in raw_metrics.items()}
    record["raw_top_probability"] = record["arms"]["F"]
    record["t_i_cross_fitted"] = record["arms"]["T_i"]
    record["selected_lambda"] = dict(lambdas)
    record["selected_tau"] = [tau[0], tau[1]]
    record["map_params"] = {
        "M_platt36": {"tau": [tau[0], tau[1]], "a": ma, "b": mb},
        "scratch_platt36": {"a": sa, "b": sb},
    }
    record["scratch_iso36_points"] = len(scratch_iso_points)

    preps = {name: prep_vector(confs, ys) for name, confs in all_confs.items()}
    draws = make_draws(len(held))
    size = len(held)
    record["candidates"] = {}
    for cand in CANDIDATE_ARMS:
        rec = {"delta_vs_t_i": {}, "delta_vs_raw": {}}
        for metric in METRICS:
            rec["delta_vs_t_i"][metric] = {
                "delta": round(raw_metrics[cand][metric] - raw_metrics["T_i"][metric], DIGITS),
                "ci95": paired_ci_fast(preps["T_i"], preps[cand], metric, draws, size),
            }
            rec["delta_vs_raw"][metric] = {
                "delta": round(raw_metrics[cand][metric] - raw_metrics["F"][metric], DIGITS),
                "ci95": paired_ci_fast(preps["F"], preps[cand], metric, draws, size),
            }
        if cand == HEADLINE_CANDIDATE:
            rec["delta_vs_scratch_m"] = {}
            for metric in METRICS:
                rec["delta_vs_scratch_m"][metric] = {
                    "delta": round(raw_metrics[cand][metric]
                                   - raw_metrics[SCRATCH_M_ARM][metric], DIGITS),
                    "ci95": paired_ci_fast(preps[SCRATCH_M_ARM], preps[cand], metric,
                                          draws, size),
                }
        record["candidates"][cand] = rec

    headline = record["candidates"][HEADLINE_CANDIDATE]
    record["delta_vs_t_i"] = headline["delta_vs_t_i"]
    record["delta_vs_raw"] = headline["delta_vs_raw"]
    record["delta_vs_scratch_m"] = headline["delta_vs_scratch_m"]
    record["status"] = "evaluated"
    return record


# ---- the decision rule (prereg section 6) ----------------------------------------------
TARGET_KEYS = {"t_i": "delta_vs_t_i", "raw": "delta_vs_raw",
               "scratch_m": "delta_vs_scratch_m"}


def _aggregate(sets: list, cand: str, target: str, metric: str) -> dict:
    key = TARGET_KEYS[target]
    deltas = []
    for s in sets:
        if s.get("status") == "evaluated":
            deltas.append(s["candidates"][cand][key][metric]["delta"])
    if not deltas:
        return {"delta": None, "ci95": None, "n_sets": 0}
    return {
        "delta": round(sum(deltas) / len(deltas), DIGITS),
        "ci95": percentile_ci(cluster_bootstrap(deltas)),
        "n_sets": len(deltas),
    }


def verdict_for(metric: str, aggregates: dict, sets: list, cand: str) -> str:
    """G7 section 6 PASS / FAIL / INCONCLUSIVE for one metric of one candidate."""
    if len(sets) != EXPECTED_K_TEST or any(s.get("status") != "evaluated" for s in sets):
        return "INCONCLUSIVE"
    agg = aggregates[cand][metric]
    vs_ti = agg["vs_t_i"]
    vs_raw = agg["vs_raw"]
    if vs_ti["ci95"] is None or vs_raw["ci95"] is None:
        return "INCONCLUSIVE"

    # FAIL conditions (checked before PASS)
    if vs_ti["ci95"][0] > MARGIN:
        return "FAIL"
    if vs_raw["ci95"][0] > MARGIN:
        return "FAIL"
    if any(s["candidates"][cand]["delta_vs_raw"][metric]["ci95"][0] > PER_SET_GUARD
           for s in sets):
        return "FAIL"

    # PASS conditions 1-4
    max_ti = max(s["candidates"][cand]["delta_vs_t_i"][metric]["delta"] for s in sets)
    max_raw = max(s["candidates"][cand]["delta_vs_raw"][metric]["delta"] for s in sets)
    if (vs_ti["ci95"][1] <= MARGIN
            and max_ti <= PER_SET_GUARD
            and vs_raw["ci95"][1] <= RAW_AGG_CI_UPPER
            and max_raw <= PER_SET_GUARD):
        return "PASS"
    return "INCONCLUSIVE"


def verdict_statement(verdicts: dict) -> str:
    """Never call the result an unqualified G7 PASS when co-primary is FAIL/INCONCLUSIVE."""
    b = verdicts[PRIMARY]
    ll = verdicts[CO_PRIMARY]
    e = verdicts[SECONDARY]
    if b == "PASS" and ll == "FAIL":
        return ("Brier PASS blocked by co-primary log-loss FAIL — not a G7 PASS "
                f"(secondary ECE {e})")
    if b == "PASS" and ll == "INCONCLUSIVE":
        return ("Brier PASS with log-loss INCONCLUSIVE — stated as Brier PASS / "
                f"log-loss INCONCLUSIVE, not an unqualified G7 PASS (secondary ECE {e})")
    if b == "PASS" and ll == "PASS":
        return f"G7 Brier PASS with co-primary log-loss PASS (secondary ECE {e})"
    return (f"G7 Brier {b} (co-primary log-loss {ll}; secondary ECE {e})")


def compute(root: pathlib.Path = ROOT) -> dict:
    manifest = load_manifest(root)
    artifact = json.loads((root / manifest["artifact"]["path"]).read_text(encoding="utf-8"))
    if artifact.get("data_version") != EXPECTED_ARTIFACT_VERSION:
        raise SystemExit(f"g7-eval: artifact data_version is {artifact.get('data_version')!r}, "
                         f"expected {EXPECTED_ARTIFACT_VERSION!r}")
    artifact_points = artifact["isotonic"]["points"]

    fit_rows_pooled = []
    fit_domains_info = []
    for entry in sorted(manifest["fit"], key=lambda e: e["id"]):
        info = load_set_inputs(root, entry)
        if info["unexpected"]:
            raise SystemExit(f"g7-eval: fit domain {entry['id']} raw capture has "
                             f"{len(info['unexpected'])} unexpected id(s)")
        if info["excluded_fraction"] > EXCLUDED_FRACTION_LIMIT:
            raise SystemExit(f"g7-eval: fit domain {entry['id']} excluded "
                             f"{info['excluded']}/{info['attempted']} rows (>2%)")
        if not info["fit_rows"]:
            raise SystemExit(f"g7-eval: fit domain {entry['id']} has no captured rows")
        fit_rows_pooled.extend(info["fit_rows"])
        fit_domains_info.append({
            "id": entry["id"], "fit_stratum": entry.get("fit_stratum"),
            "n_rows": len(info["fit_rows"]), "attempted": info["attempted"],
            "excluded": info["excluded"],
        })

    a0, b0 = fit_platt(fit_rows_pooled)
    temp_star = fit_temperature(fit_rows_pooled)
    fit_points = isotonic_fit(
        [(top_probability(r["record"]), 1.0 if r["correct"] else 0.0)
         for r in fit_rows_pooled])

    targets, curves, validation_sets, selection_record = select_validation(
        root, manifest, a0, b0, temp_star, fit_points)
    lambdas = {arm: selection_record["arms"][arm]["selected_lambda"]
               for arm in ("Z_platt", "Z_temp", "D_iso")}
    tau = tuple(selection_record["arms"]["M_platt36"]["selected_tau"])

    sets = [evaluate_set(root, s, artifact_points, fit_points, a0, b0, temp_star,
                         lambdas, tau)
            for s in sorted(manifest["test"], key=lambda e: e["id"])]
    evaluated = [s for s in sets if s.get("status") == "evaluated"]

    aggregates = {}
    for cand in CANDIDATE_ARMS:
        aggregates[cand] = {}
        for metric in METRICS:
            entry = {
                "vs_t_i": _aggregate(sets, cand, "t_i", metric),
                "vs_raw": _aggregate(sets, cand, "raw", metric),
            }
            if cand == HEADLINE_CANDIDATE:
                entry["vs_scratch_m"] = _aggregate(sets, cand, "scratch_m", metric)
            aggregates[cand][metric] = entry
    candidate_verdicts = {
        cand: {metric: verdict_for(metric, aggregates, sets, cand) for metric in METRICS}
        for cand in CANDIDATE_ARMS
    }
    verdicts = candidate_verdicts[HEADLINE_CANDIDATE]
    headline = verdicts[PRIMARY]

    manifest_sha = sha256_file(root / "calibration" / "g7" / "manifest.json")
    return {
        "schema": SCHEMA,
        "design": ("design/W9-G7-PREREG.md (RATIFIED 2026-12-22; Q1-Q5; pre-capture "
                   "amendment 2026-12-22 pinning fit-stratum overlap priority "
                   "easy > hard_mixed > mid); separate capture authorization required"),
        "artifact": artifact.get("data_version"),
        "corpus_manifest_sha256": manifest_sha,
        "apply_path": manifest["apply_path"]["path"],
        "bootstrap": {
            "n": BOOTSTRAP_N, "seed": BOOTSTRAP_SEED,
            "within_set": "percentile, rows", "across_sets": "percentile, clusters (sets)",
        },
        "constants": {
            "margin": MARGIN,
            "margin_units": "absolute, in each metric's own units",
            "per_set_guard": PER_SET_GUARD,
            "per_set_guard_note": "anti-masking guard, not a multiplicity correction",
            "raw_aggregate_ci_upper": RAW_AGG_CI_UPPER,
            "per_set_raw_ci_fail_lower": PER_SET_GUARD,
            "ece_bins": ECE_BINS, "log_loss_clip": LOG_LOSS_CLIP,
            "expected_k_test": EXPECTED_K_TEST, "expected_k_fit": EXPECTED_K_FIT,
            "expected_k_validation": EXPECTED_K_VALIDATION,
            "check_rows": CHECK_ROWS, "check_per_label": CHECK_PER_LABEL,
            "selection_tie_tolerance": TIE_TOL, "fit_tie_tolerance": FIT_TIE_TOL,
            "cross_fit_folds": CROSS_FIT_FOLDS,
            "excluded_fraction_limit": EXCLUDED_FRACTION_LIMIT,
            "lambda_grid": LAMBDA_GRID,
            "lambda_selected": lambdas,
            "tau_grid": [[ta, tb] for ta, tb in TAU_GRID],
            "tau_selected": [tau[0], tau[1]],
            "temperature_grid": TEMP_GRID,
            "temperature_selected": temp_star,
            "a0_prior_grid": A0_GRID, "b0_prior_grid": B0_GRID,
            "a_map_grid": A_MAP_GRID, "b_map_grid": B_MAP_GRID,
            "q1_rule": Q1_RULE,
            "fit_stratum_rule": FIT_STRATUM_RULE,
            "fit_stratum_priority": list(FIT_STRATA_PRIORITY),
            "validation_regime_rule": VALIDATION_REGIME_RULE,
            "overconfidence_rule": OVERCONFIDENCE_RULE,
            "screen_bands": SCREEN_BANDS,
        },
        "primary": PRIMARY,
        "co_primary": CO_PRIMARY,
        "secondary": SECONDARY,
        "headline_candidate": HEADLINE_CANDIDATE,
        "scratch_m_arm": SCRATCH_M_ARM,
        "k_declared": manifest.get("k"),
        "k_evaluated": len(evaluated),
        "k_fit_declared": manifest.get("k_fit"),
        "k_validation_declared": manifest.get("k_validation"),
        "fit_strata": manifest.get("_fit_strata"),
        "validation_regimes": manifest.get("_validation_regimes"),
        "global_fit": {
            "n_domains": len(manifest["fit"]),
            "n_rows": len(fit_rows_pooled),
            "a0": a0, "b0": b0,
            "temperature": temp_star,
            "isotonic_points": len(fit_points),
            "domains": fit_domains_info,
        },
        "validation_sets": validation_sets,
        "validation_selection": selection_record,
        "sets": sets,
        "aggregate": aggregates[HEADLINE_CANDIDATE],
        "aggregates": aggregates,
        "verdicts": verdicts,
        "candidate_verdicts": candidate_verdicts,
        "verdict": headline,
        "co_primary_verdict": verdicts[CO_PRIMARY],
        "secondary_verdict": verdicts[SECONDARY],
        "co_primary_disagrees": verdicts[CO_PRIMARY] != headline,
        "verdict_statement": verdict_statement(verdicts),
        "claim_ceiling": (
            "screened-regime only (prereg sections 2 and 9): synthetic agent-assisted "
            "single-author (blind-single-author), Q1 Option A, 36-row caller-labeled check; "
            "no zero-shot claim; no cost/saving, paging-quality, model-quality, safety, "
            "availability, redaction or model-output determinism claim; nothing wider"),
    }


# ---- modes ----------------------------------------------------------------------------
def report(res: dict) -> int:
    c = res["constants"]
    print(f"artifact {res['artifact']} | bootstrap n={res['bootstrap']['n']} "
          f"seed={res['bootstrap']['seed']} | margin {c['margin']} (absolute, per metric) | "
          f"per-set guard +{c['per_set_guard']} | aggregate raw CI_upper <= "
          f"{c['raw_aggregate_ci_upper']:.2f}")
    gf = res["global_fit"]
    print(f"fit domains: {gf['n_domains']} ({gf['n_rows']} rows) | global Platt prior "
          f"a0={gf['a0']:.2f} b0={gf['b0']:.2f} | temperature T*={gf['temperature']:.2f} | "
          f"isotonic points={gf['isotonic_points']}")
    strata = res.get("fit_strata") or {}
    print("fit roster: " + ", ".join(f"{sid}={tag}" for sid, tag in sorted(strata.items())))
    regimes = res.get("validation_regimes") or {}
    print("validation regimes: " + ", ".join(f"{sid}={tag}"
                                               for sid, tag in sorted(regimes.items())))
    vs = res["validation_selection"]
    print(f"\nvalidation selection (regret minimax over {len(vs['domain_order'])} domains, "
          f"tolerance {vs['tolerance']}):")
    targets = vs["targets"]
    print("  targets T_v/raw_v: " + ", ".join(
        f"{sid}={targets[sid]['t_v']:.4f}/{targets[sid]['raw_v']:.4f}"
        for sid in vs["domain_order"]))
    for arm in ("Z_platt", "Z_temp", "D_iso", "M_platt36"):
        sel = vs["arms"][arm]
        chosen = sel.get("selected_lambda", sel.get("selected_tau"))
        print(f"  {arm}: selected {chosen} (max regret {sel['selected_max_regret']:+.4f})")
        for sid in vs["domain_order"]:
            grid = sel["grid"]
            brier_curve = sel["per_domain_brier"][sid]
            regret_curve = sel["per_domain_regret"][sid]
            if arm == "M_platt36":
                label = " ".join(f"({g[0]},{g[1]}):{b:.4f}/{r:+.4f}"
                                 for g, b, r in zip(grid, brier_curve, regret_curve))
            else:
                label = " ".join(f"{g:.1f}:{b:.4f}/{r:+.4f}"
                                 for g, b, r in zip(grid, brier_curve, regret_curve))
            print(f"      {sid} Brier/regret: {label}")
        if arm == "M_platt36":
            label = " ".join(f"({g[0]},{g[1]}):{r:+.4f}"
                             for g, r in zip(sel["grid"], sel["max_regret"]))
        else:
            label = " ".join(f"{g:.1f}:{r:+.4f}"
                             for g, r in zip(sel["grid"], sel["max_regret"]))
        print(f"      max regret: {label}")

    for s in res["sets"]:
        print(f"\n=== {s['id']} [{s['status']}] held-out n={s['n_heldout_rows']} "
              f"fit n={s['n_fit_rows']} check n={s['n_check_rows']} "
              f"decoded/attempted/excluded = {s['decoded']}/{s['attempted']}/{s['excluded']}")
        if s.get("status") != "evaluated":
            continue
        for name in METRICS:
            m = s["candidates"]["M_platt36"]
            sh = m["delta_vs_t_i"][name]
            sr = m["delta_vs_raw"][name]
            sc = m["delta_vs_scratch_m"][name]
            print(f"    {name:8s} M_platt36 {s['arms']['M_platt36'][name]:.4f} "
                  f"ΔT_i {sh['delta']:+.4f} [{sh['ci95'][0]:+.4f}, {sh['ci95'][1]:+.4f}] "
                  f"Δraw {sr['delta']:+.4f} [{sr['ci95'][0]:+.4f}, {sr['ci95'][1]:+.4f}] "
                  f"Δscratch_m {sc['delta']:+.4f} [{sc['ci95'][0]:+.4f}, {sc['ci95'][1]:+.4f}] "
                  f"| T_i {s['arms']['T_i'][name]:.4f} raw {s['arms']['F'][name]:.4f}")
            others = []
            for arm in ("Z_platt", "Z_temp", "D_iso", "A", "scratch_iso36",
                        "scratch_platt36"):
                c_rec = s["candidates"][arm]
                dti = c_rec["delta_vs_t_i"][name]
                draw_ = c_rec["delta_vs_raw"][name]
                others.append(
                    f"{arm} {s['arms'][arm][name]:.4f} "
                    f"ΔT_i {dti['delta']:+.4f} [{dti['ci95'][0]:+.4f}, {dti['ci95'][1]:+.4f}] "
                    f"Δraw {draw_['delta']:+.4f} "
                    f"[{draw_['ci95'][0]:+.4f}, {draw_['ci95'][1]:+.4f}]")
            print("             " + " | ".join(others))

    print()
    for name in METRICS:
        agg = res["aggregate"][name]
        ti = agg["vs_t_i"]
        rw = agg["vs_raw"]
        sc = agg["vs_scratch_m"]
        def fmt(x):
            if x["ci95"] is None:
                return "n/a"
            return f"{x['delta']:+.4f} [{x['ci95'][0]:+.4f}, {x['ci95'][1]:+.4f}]"
        print(f"aggregate(M_platt36) {name:8s} ΔT_i {fmt(ti)} | Δraw {fmt(rw)} | "
              f"Δscratch_m {fmt(sc)} over {ti['n_sets']} set(s) -> {res['verdicts'][name]}")
    print("\ncandidate verdicts (Brier / log-loss / ECE):")
    for arm in CANDIDATE_ARMS:
        cv = res["candidate_verdicts"][arm]
        print(f"  {arm:16s} {cv[PRIMARY]:12s} {cv[CO_PRIMARY]:12s} {cv[SECONDARY]:12s}")
    print(f"\nVERDICT (headline candidate M_platt36, primary {PRIMARY}): {res['verdict']}")
    print(f"STATEMENT: {res['verdict_statement']}")
    if res["verdict"] == "PASS" and res["co_primary_verdict"] != "PASS":
        print(f"NOTE: co-primary ({CO_PRIMARY}) is {res['co_primary_verdict']} — "
              "reported beside the Brier verdict, never absorbed or upgraded to an "
              "unqualified G7 PASS.")
    if res["co_primary_disagrees"]:
        print(f"NOTE: the co-primary ({CO_PRIMARY}) verdict differs: "
              f"{res['co_primary_verdict']} — reported, not absorbed.")
    if res["verdict"] == "PASS" and res["secondary_verdict"] != "PASS":
        print(f"NOTE: secondary ({SECONDARY}) is {res['secondary_verdict']} — reported beside it.")
    return 0


def main(argv: list) -> int:
    mode = argv[0] if argv else "report"
    if mode not in ("report", "write", "check"):
        print("usage: g7_eval.py [report | write PATH | check PATH]", file=sys.stderr)
        return 2
    if mode in ("write", "check") and len(argv) <= 1:
        print("usage: g7_eval.py [report | write PATH | check PATH]", file=sys.stderr)
        return 2
    path = pathlib.Path(argv[1]) if mode in ("write", "check") else None
    if mode == "check" and not path.exists():
        print(f"no committed verdict at {path}", file=sys.stderr)
        return 2
    res = compute()

    if mode == "report":
        return report(res)

    if mode == "write":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")
        print(f"wrote {path}")
        return 0

    committed = json.loads(path.read_text(encoding="utf-8"))
    if committed != res:
        print("g7-eval: DRIFT", file=sys.stderr)
        for key in sorted(set(committed) | set(res)):
            if committed.get(key) != res.get(key):
                print(f"  - {key} differs", file=sys.stderr)
        old_sets = committed.get("sets")
        if isinstance(old_sets, list):
            old_by = {s.get("id"): s for s in old_sets if isinstance(s, dict)}
            for s in res["sets"]:
                if old_by.get(s["id"]) != s:
                    print(f"  - set {s['id']} differs", file=sys.stderr)
        return 1
    print(f"g7-eval: OK — {len(res['sets'])} set(s) reproduce; verdict {res['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))



#!/usr/bin/env python3
"""G7 pilot screen — pre-freeze F-only eligibility record (RATIFIED G7 card).

Implements the pilot-screen protocol of `design/W9-G7-PREREG.md` section 4.1
(RATIFIED 2026-12-22; a separate owner pilot-capture authorization is still required):

  * each candidate has 60 dedicated pilot rows, disjoint from its corpus rows; the
    pilot is captured once under the pinned local server;
  * eligibility uses ONLY raw (F) statistics of the top probability — mean accuracy,
    raw Brier and integer counts of rows with raw top probability < 0.95. No calibration
    arm (A, D, Z, M, T_i) is read, fitted or consulted here;
  * Q5 / Q1 Option A: every 3-label vocabulary must have pairwise-distinct first
    characters; a shared initial makes the candidate ineligible;
  * test band: accuracy in [0.65, 0.97] and raw Brier in [0.02, 0.28] (both inclusive);
  * fit strata (priority easy > hard_mixed > mid when a pilot matches more than one):
        F-easy:      accuracy in [0.90, 0.98) and <= 6/60 low-top rows
        F-mid:       accuracy in [0.80, 0.90)
        F-hard/mixed: accuracy in [0.65, 0.80), OR accuracy in [0.72, 0.88) and
                     >= 12/60 low-top rows
  * validation regimes:
        V-easy:          accuracy in [0.90, 0.98) and raw Brier in [0.02, 0.08]
        V-confident-mid: accuracy in (0.75, 0.90) and <= 6/60 low-top rows
        V-mixed:         accuracy in (0.70, 0.90) and >= 15/60 low-top rows
  * the F-only overconfidence tag (mean raw top - accuracy >= +0.03) is recorded
    descriptively and is NOT an eligibility floor for the M_platt36 headline;
  * emits an eligibility record carrying the stats, Q1 fields, stratum/regime objects,
    overconfidence tag and the hashes of the pilot corpus, pilot capture, meta and pins;
    `check` refuses on any pin/hash drift or recomputation disagreement.

USAGE:
    python3 calibration/g7_screen.py report --role test \
        --pilot calibration/g7/pilot/test-01/pilot.jsonl \
        --capture calibration/g7/pilot/test-01/pilot.raw.jsonl \
        --meta calibration/g7/pilot/test-01/pilot.meta.json
    python3 calibration/g7_screen.py write calibration/g7/pilot/test-01/screen.json \
        --role test --pilot ... --capture ... --meta ...
    python3 calibration/g7_screen.py check calibration/g7/pilot/test-01/screen.json

The screen record is pinned in the G7 manifest (`calibration/g7/manifest.json`) and
re-checked by `spec/g7_eval.py`; a screened-out candidate is never edited and re-piloted
into eligibility — a replacement candidate is authored fresh.
"""

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_PINS = ROOT / "harness" / "pins.json"
SCHEMA = "umpire-g7-screen/0.1"
SEED = 7
EXPECTED_HOST_SHA256 = "sha256:1e769fcd99223f5a"
PILOT_N = 60
LOW_CONF_TOP = 0.95
CONFIDENT_MAX_LOW = 6
MIXED_MIN_LOW = 15
HARD_MIXED_MIN_LOW = 12
OVERCONFIDENCE_MARGIN = 0.03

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

# Frozen section 4.1 bands (inclusive flags are part of the rule). Kept in sync with
# spec/g7_eval.py by a differential test.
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
FIT_STRATA = ("easy", "mid", "hard_mixed")
FIT_STRATA_PRIORITY = ("easy", "hard_mixed", "mid")
VALIDATION_REGIMES = ("easy", "confident_mid", "mixed")
SCREEN_BANDS = {"test": TEST_BAND, "fit": FIT_RULES, "validation": VALIDATION_RULES}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def display_path(path: pathlib.Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(path.resolve())


def _sha_hex(value: str) -> str:
    return (value or "").removeprefix("sha256:")


def load_jsonl(path: pathlib.Path) -> list:
    if not path.exists():
        raise SystemExit(f"g7-screen: missing input {display_path(path)}")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def top_probability(record: dict) -> float:
    return float(max(record["probabilities"].values()))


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
    """Q5 / Q1 Option A: pairwise-distinct first characters."""
    labels = list(labels)
    if not labels or any(not isinstance(lab, str) or not lab for lab in labels):
        raise SystemExit("g7-screen: labels must be non-empty strings")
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
    """F-only fit stratum classification with frozen overlap priority."""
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
    """F-only validation regime classification."""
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
    """Descriptive F-only overconfidence tag (never an eligibility floor)."""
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
    """Return (eligible, reason) for the frozen G7 section 4.1 rules plus Q1."""
    if role not in SCREEN_BANDS:
        raise SystemExit(f"g7-screen: unknown role {role!r}")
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


def _verify_pin(meta: dict, pins: dict, pin_id: str) -> dict:
    pin = pins.get(pin_id)
    if not pin:
        raise SystemExit(f"g7-screen: pin {pin_id!r} not found in pins file")
    got = meta.get("pin") or {}
    checks = (
        ("weights_hash", pin["weights_hash"]),
        ("runner_binary_sha256", pin["runner"]["binary_sha256"]),
        ("gguf_sha256", pin["gguf"]["sha256"]),
        ("prompt_template_sha256", pin["prompt_template_sha256"]),
    )
    for key, want in checks:
        if got.get(key) != want:
            raise SystemExit(f"g7-screen: PIN DRIFT for {pin_id} {key}: "
                             f"capture meta {got.get(key)!r} != pins {want!r}")
    if meta.get("seed") != SEED:
        raise SystemExit(f"g7-screen: capture seed {meta.get('seed')!r} != frozen seed {SEED}")
    host = (meta.get("capture") or {}).get("host_sha256")
    if host != EXPECTED_HOST_SHA256:
        raise SystemExit(f"g7-screen: host pin drift: capture host {host!r} != "
                         f"frozen host {EXPECTED_HOST_SHA256!r}")
    if not (meta.get("capture") or {}).get("complete"):
        raise SystemExit("g7-screen: pilot capture is not complete (meta.capture.complete is not true)")
    return {
        "id": pin_id,
        "weights_hash": pin["weights_hash"],
        "runner_binary_sha256": pin["runner"]["binary_sha256"],
        "gguf_sha256": pin["gguf"]["sha256"],
        "prompt_template_sha256": pin["prompt_template_sha256"],
        "host_sha256": host,
    }


def _uniform_labels(pilot: list) -> list:
    labels = None
    for row in pilot:
        row_labels = row.get("labels")
        if not isinstance(row_labels, list) or not row_labels:
            raise SystemExit(f"g7-screen: pilot row {row.get('id')!r} has no labels list")
        if labels is None:
            labels = list(row_labels)
        elif row_labels != labels:
            raise SystemExit(f"g7-screen: pilot rows must carry one uniform labels list "
                             f"(row {row.get('id')!r} differs)")
    return labels or []


def compute(role: str, pilot_path: pathlib.Path, capture_path: pathlib.Path,
            meta_path: pathlib.Path, pins_path: pathlib.Path) -> dict:
    if role not in SCREEN_BANDS:
        raise SystemExit(f"g7-screen: unknown role {role!r}")
    pilot = load_jsonl(pilot_path)
    raw = load_jsonl(capture_path)
    if not meta_path.exists():
        raise SystemExit(f"g7-screen: missing capture meta {display_path(meta_path)}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if not pins_path.exists():
        raise SystemExit(f"g7-screen: missing pins file {display_path(pins_path)}")
    pins = json.loads(pins_path.read_text(encoding="utf-8"))

    # corpus/meta hash linkage: the capture must be of this pilot corpus, unedited
    if _sha_hex((meta.get("corpus") or {}).get("sha256", "")) != sha256_file(pilot_path):
        raise SystemExit("g7-screen: DRIFT: capture meta pins a different pilot corpus hash "
                         f"({display_path(pilot_path)})")
    if _sha_hex((meta.get("hashes") or {}).get("raw_sha256", "")) != sha256_file(capture_path):
        raise SystemExit("g7-screen: DRIFT: capture meta pins a different raw capture hash "
                         f"({display_path(capture_path)})")
    pin_record = _verify_pin(meta, pins, (meta.get("pin") or {}).get("id", ""))

    if not pilot:
        raise SystemExit("g7-screen: pilot corpus is empty")
    set_ids = {r.get("set_id") for r in pilot}
    if len(set_ids) != 1 or None in set_ids:
        raise SystemExit(f"g7-screen: pilot rows must carry one uniform set_id, got {sorted(set_ids)}")
    set_id = next(iter(set_ids))
    q1 = initial_check(_uniform_labels(pilot))
    pilot_by_id = {r["id"]: r for r in pilot}
    if len(pilot_by_id) != len(pilot):
        raise SystemExit("g7-screen: duplicate pilot row ids")
    raw_by_id = {r["id"]: r for r in raw}
    if len(raw_by_id) != len(raw):
        raise SystemExit("g7-screen: duplicate ids in pilot capture")
    missing = [i for i in pilot_by_id if i not in raw_by_id]
    unexpected = [i for i in raw_by_id if i not in pilot_by_id]
    n = len(pilot)
    decoded = n - len(missing)
    base = {
        "schema": SCHEMA,
        "role": role,
        "set_id": set_id,
        "q1": q1,
        "pilot_corpus": {"path": display_path(pilot_path), "sha256": sha256_file(pilot_path)},
        "pilot_capture": {"path": display_path(capture_path), "sha256": sha256_file(capture_path)},
        "capture_meta": {"path": display_path(meta_path), "sha256": sha256_file(meta_path)},
        "pin": pin_record,
        "seed": SEED,
        "pins": {"path": display_path(pins_path), "sha256": sha256_file(pins_path)},
    }
    if missing or unexpected:
        return {
            **base,
            "stats": {"n": n, "decoded": decoded, "accuracy": None, "raw_brier": None},
            "bands": SCREEN_BANDS[role],
            "eligible": False,
            "reason": f"ineligible: incomplete or mismatched pilot capture "
                      f"(missing={len(missing)}, unexpected={len(unexpected)})",
            "fit_stratum": None,
            "validation_regime": None,
            "overconfidence": None,
        }

    correct = []
    tops = []
    for rid, prow in pilot_by_id.items():
        rrow = raw_by_id[rid]
        gold = prow["gold"]
        if rrow.get("gold") != gold:
            raise SystemExit(f"g7-screen: DRIFT: capture gold for {rid} is {rrow.get('gold')!r}, "
                             f"pilot gold is {gold!r}")
        y = 1.0 if rrow.get("correct") else 0.0
        key = (rrow.get("record") or {}).get("key")
        if bool(key == gold) != bool(rrow.get("correct")):
            raise SystemExit(f"g7-screen: DRIFT: capture 'correct' disagrees with record key for {rid}")
        correct.append(y)
        tops.append(top_probability(rrow["record"]))
    accuracy = sum(correct) / n
    raw_brier = sum((t - y) ** 2 for t, y in zip(tops, correct)) / n
    low_rows = sum(1 for t in tops if t < LOW_CONF_TOP)
    fit_obj = fit_stratum(accuracy, low_rows, n) if role == "fit" else None
    val_obj = validation_regime(accuracy, raw_brier, low_rows, n) if role == "validation" else None
    over_obj = overconfidence_tag(tops, accuracy)
    if n != PILOT_N:
        ok, reason = False, f"ineligible: pilot has {n} rows, protocol requires exactly {PILOT_N}"
    else:
        ok, reason = eligibility(role, accuracy, raw_brier, low_rows,
                                 q1["distinct"], q1["shared_initials"], n)
    return {
        **base,
        "stats": {"n": n, "decoded": decoded,
                  "accuracy": round(accuracy, 6), "raw_brier": round(raw_brier, 6)},
        "bands": SCREEN_BANDS[role],
        "eligible": ok,
        "reason": reason,
        "fit_stratum": fit_obj,
        "validation_regime": val_obj,
        "overconfidence": over_obj,
    }


def _resolve(path_text: str) -> pathlib.Path:
    p = pathlib.Path(path_text)
    return p if p.is_absolute() else ROOT / p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G7 pilot screen (F-only eligibility + Q1 + strata/regimes)")
    ap.add_argument("mode", choices=("report", "write", "check"))
    ap.add_argument("path", nargs="?", help="output/committed eligibility record path")
    ap.add_argument("--role", choices=("test", "fit", "validation"))
    ap.add_argument("--pilot", type=pathlib.Path)
    ap.add_argument("--capture", type=pathlib.Path)
    ap.add_argument("--meta", type=pathlib.Path)
    ap.add_argument("--pins", type=pathlib.Path, default=None)
    args = ap.parse_args(argv)

    if args.mode == "check":
        if not args.path:
            raise SystemExit("g7-screen: check requires a record path")
        path = pathlib.Path(args.path)
        if not path.exists():
            print(f"no committed screen record at {path}", file=sys.stderr)
            return 2
        committed = json.loads(path.read_text(encoding="utf-8"))
        pins_path = _resolve((committed.get("pins") or {}).get("path", "harness/pins.json"))
        rec = compute(
            committed.get("role", ""),
            _resolve((committed.get("pilot_corpus") or {}).get("path", "")),
            _resolve((committed.get("pilot_capture") or {}).get("path", "")),
            _resolve((committed.get("capture_meta") or {}).get("path", "")),
            pins_path,
        )
        if rec != committed:
            print(f"g7-screen: DRIFT — committed record {path} does not reproduce", file=sys.stderr)
            for key in sorted(set(rec) | set(committed)):
                if rec.get(key) != committed.get(key):
                    print(f"  - {key} differs", file=sys.stderr)
            return 1
        print(f"g7-screen: OK — {rec['set_id']} ({rec['role']}) {rec['reason']}")
        return 0

    if not (args.role and args.pilot and args.capture and args.meta):
        raise SystemExit("g7-screen: report/write need --role, --pilot, --capture and --meta")
    pins_path = args.pins or DEFAULT_PINS
    rec = compute(args.role, args.pilot, args.capture, args.meta, pins_path)

    if args.mode == "report":
        print(f"{rec['set_id']} ({rec['role']}): n={rec['stats']['n']} decoded={rec['stats']['decoded']} "
              f"accuracy={rec['stats']['accuracy']} raw_brier={rec['stats']['raw_brier']}")
        print(f"  {rec['reason']}")
        extra = f"eligible={rec['eligible']} q1_distinct={rec['q1']['distinct']}"
        if rec.get("fit_stratum"):
            extra += (f" fit_stratum={rec['fit_stratum']['stratum']}"
                      f" matched={rec['fit_stratum']['matched']}"
                      f" low={rec['fit_stratum']['low_confidence_rows']}")
        if rec.get("validation_regime"):
            extra += (f" validation_regime={rec['validation_regime']['regime']}"
                      f" matched={rec['validation_regime']['matched']}"
                      f" low={rec['validation_regime']['low_confidence_rows']}")
        if rec.get("overconfidence"):
            extra += (f" overconfidence={rec['overconfidence']['tag']}"
                      f" mean_top_minus_acc={rec['overconfidence']['mean_top_minus_accuracy']:+.4f}")
        print("  " + extra)
        return 0

    if not args.path:
        raise SystemExit("g7-screen: write requires an output path")
    out = pathlib.Path(args.path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {out} ({'eligible' if rec['eligible'] else 'ineligible'})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

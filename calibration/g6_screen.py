#!/usr/bin/env python3
"""G6 pilot screen — pre-freeze eligibility record, with Q1 initials and Q2 regime tags.

Implements the pilot-screen protocol of `design/W9-G6-PREREG.md` section 3.2 (RATIFIED
2026-12-19; Q1 Option A, Q2 6/60+15/60; a separate owner capture authorization is still
required):

  * the pilot subset is 60 dedicated rows per candidate corpus, disjoint from the final
    corpus rows; the pilot is captured once under the pinned local server;
  * eligibility uses ONLY raw (F) statistics of the top probability — mean accuracy and
    raw Brier. No calibration arm (A, D, S, T_i) is read, fitted or consulted here;
  * Q1 (ratified Option A): every label vocabulary must have pairwise-distinct first
    characters; a shared initial makes the candidate ineligible;
  * Q2 (ratified): validation candidates carry the integer-count regime tag on raw top
    probability < 0.95 — confident iff <= 6/60 rows, mixed iff >= 15/60 rows;
  * bands (3-label vocabularies, frozen from G5):
        test:       accuracy in [0.55, 0.98] and raw Brier in [0.02, 0.30]
        fit:        accuracy in (0.80, 0.98)
        validation: accuracy in (0.70, 0.98)
  * emits an eligibility record carrying the stats, Q1/Q2 fields, bands, verdict, reason and
    the hashes of the pilot corpus, pilot capture, capture meta and pins file; `check`
    refuses on any pin/hash drift or recomputation disagreement.

USAGE:
    python3 calibration/g6_screen.py report --role test \
        --pilot calibration/g6/pilot/test-01/pilot.jsonl \
        --capture calibration/g6/pilot/test-01/pilot.raw.jsonl \
        --meta calibration/g6/pilot/test-01/pilot.meta.json
    python3 calibration/g6_screen.py write calibration/g6/pilot/test-01/screen.json \
        --role test --pilot ... --capture ... --meta ...
    python3 calibration/g6_screen.py check calibration/g6/pilot/test-01/screen.json

The screen record is pinned in the G6 manifest (`calibration/g6/manifest.json`) and
re-checked by `spec/g6_eval.py`; a screened-out candidate is never edited and re-piloted
into eligibility — a replacement candidate is authored fresh (prereg section 3.2).
"""

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_PINS = ROOT / "harness" / "pins.json"
SCHEMA = "umpire-g6-screen/0.1"
SEED = 7
EXPECTED_HOST_SHA256 = "sha256:1e769fcd99223f5a"
PILOT_N = 60
LOW_CONF_TOP = 0.95
CONFIDENT_MAX_LOW = 6
MIXED_MIN_LOW = 15
Q1_RULE = "Option A: every label has a pairwise-distinct first character"
Q2_RULE = ("pilot rows with raw top probability < 0.95: confident iff <= %d/%d, "
           "mixed iff >= %d/%d" % (CONFIDENT_MAX_LOW, PILOT_N, MIXED_MIN_LOW, PILOT_N))

# Frozen section 3.2 bands (inclusive flags are part of the rule). Kept in sync with
# spec/g6_eval.py by a differential test.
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
        raise SystemExit(f"g6-screen: missing input {display_path(path)}")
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


def initial_check(labels: list) -> dict:
    """Q1 Option A: pairwise-distinct first characters."""
    labels = list(labels)
    if not labels or any(not isinstance(lab, str) or not lab for lab in labels):
        raise SystemExit("g6-screen: labels must be non-empty strings")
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


def q2_regime(tops: list) -> dict:
    """Q2: integer counts of pilot rows with raw top probability < 0.95."""
    low = sum(1 for t in tops if t < LOW_CONF_TOP)
    if low <= CONFIDENT_MAX_LOW:
        tag = "confident"
    elif low >= MIXED_MIN_LOW:
        tag = "mixed"
    else:
        tag = "unclassified"
    return {
        "rule": Q2_RULE,
        "threshold": LOW_CONF_TOP,
        "pilot_n": len(tops),
        "low_confidence_rows": low,
        "confident_max": CONFIDENT_MAX_LOW,
        "mixed_min": MIXED_MIN_LOW,
        "tag": tag,
    }


def eligibility(role: str, accuracy: float, raw_brier: float, q1_ok: bool = True,
                shared_initials: dict = None) -> tuple:
    """Return (eligible, reason) for the frozen section 3.2 bands plus Q1."""
    if role not in SCREEN_BANDS:
        raise SystemExit(f"g6-screen: unknown role {role!r}")
    bands = SCREEN_BANDS[role]
    failures = []
    if not _band_ok(bands["accuracy"], accuracy):
        failures.append(f"accuracy {accuracy:.6f} outside {_band_shape(bands['accuracy'])}")
    if "raw_brier" in bands and not _band_ok(bands["raw_brier"], raw_brier):
        failures.append(f"raw Brier {raw_brier:.6f} outside {_band_shape(bands['raw_brier'])}")
    if not q1_ok:
        detail = "; ".join(f"'{ch}': {'/'.join(ls)}"
                           for ch, ls in sorted((shared_initials or {}).items()))
        failures.append(f"Q1 shared first-character initials ({detail})")
    if failures:
        return False, "ineligible: " + "; ".join(failures)
    parts = [f"accuracy {accuracy:.6f} in {_band_shape(bands['accuracy'])}"]
    if "raw_brier" in bands:
        parts.append(f"raw Brier {raw_brier:.6f} in {_band_shape(bands['raw_brier'])}")
    parts.append("Q1 initials distinct")
    return True, "eligible: " + "; ".join(parts)


def _verify_pin(meta: dict, pins: dict, pin_id: str) -> dict:
    pin = pins.get(pin_id)
    if not pin:
        raise SystemExit(f"g6-screen: pin {pin_id!r} not found in pins file")
    got = meta.get("pin") or {}
    checks = (
        ("weights_hash", pin["weights_hash"]),
        ("runner_binary_sha256", pin["runner"]["binary_sha256"]),
        ("gguf_sha256", pin["gguf"]["sha256"]),
        ("prompt_template_sha256", pin["prompt_template_sha256"]),
    )
    for key, want in checks:
        if got.get(key) != want:
            raise SystemExit(f"g6-screen: PIN DRIFT for {pin_id} {key}: "
                             f"capture meta {got.get(key)!r} != pins {want!r}")
    if meta.get("seed") != SEED:
        raise SystemExit(f"g6-screen: capture seed {meta.get('seed')!r} != frozen seed {SEED}")
    host = (meta.get("capture") or {}).get("host_sha256")
    if host != EXPECTED_HOST_SHA256:
        raise SystemExit(f"g6-screen: host pin drift: capture host {host!r} != "
                         f"frozen host {EXPECTED_HOST_SHA256!r}")
    if not (meta.get("capture") or {}).get("complete"):
        raise SystemExit("g6-screen: pilot capture is not complete (meta.capture.complete is not true)")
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
            raise SystemExit(f"g6-screen: pilot row {row.get('id')!r} has no labels list")
        if labels is None:
            labels = list(row_labels)
        elif row_labels != labels:
            raise SystemExit(f"g6-screen: pilot rows must carry one uniform labels list "
                             f"(row {row.get('id')!r} differs)")
    return labels or []


def compute(role: str, pilot_path: pathlib.Path, capture_path: pathlib.Path,
            meta_path: pathlib.Path, pins_path: pathlib.Path) -> dict:
    pilot = load_jsonl(pilot_path)
    raw = load_jsonl(capture_path)
    if not meta_path.exists():
        raise SystemExit(f"g6-screen: missing capture meta {display_path(meta_path)}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if not pins_path.exists():
        raise SystemExit(f"g6-screen: missing pins file {display_path(pins_path)}")
    pins = json.loads(pins_path.read_text(encoding="utf-8"))

    # corpus/meta hash linkage: the capture must be of this pilot corpus, unedited
    if _sha_hex((meta.get("corpus") or {}).get("sha256", "")) != sha256_file(pilot_path):
        raise SystemExit("g6-screen: DRIFT: capture meta pins a different pilot corpus hash "
                         f"({display_path(pilot_path)})")
    if _sha_hex((meta.get("hashes") or {}).get("raw_sha256", "")) != sha256_file(capture_path):
        raise SystemExit("g6-screen: DRIFT: capture meta pins a different raw capture hash "
                         f"({display_path(capture_path)})")
    pin_record = _verify_pin(meta, pins, (meta.get("pin") or {}).get("id", ""))

    if not pilot:
        raise SystemExit("g6-screen: pilot corpus is empty")
    set_ids = {r.get("set_id") for r in pilot}
    if len(set_ids) != 1 or None in set_ids:
        raise SystemExit(f"g6-screen: pilot rows must carry one uniform set_id, got {sorted(set_ids)}")
    set_id = next(iter(set_ids))
    q1 = initial_check(_uniform_labels(pilot))
    pilot_by_id = {r["id"]: r for r in pilot}
    if len(pilot_by_id) != len(pilot):
        raise SystemExit("g6-screen: duplicate pilot row ids")
    raw_by_id = {r["id"]: r for r in raw}
    if len(raw_by_id) != len(raw):
        raise SystemExit("g6-screen: duplicate ids in pilot capture")
    missing = [i for i in pilot_by_id if i not in raw_by_id]
    unexpected = [i for i in raw_by_id if i not in pilot_by_id]
    n = len(pilot)
    decoded = n - len(missing)
    if missing or unexpected:
        record = {
            "schema": SCHEMA,
            "role": role,
            "set_id": set_id,
            "stats": {"n": n, "decoded": decoded, "accuracy": None, "raw_brier": None},
            "bands": SCREEN_BANDS[role],
            "eligible": False,
            "reason": f"ineligible: incomplete or mismatched pilot capture "
                      f"(missing={len(missing)}, unexpected={len(unexpected)})",
            "q1": q1,
            "q2": None,
            "pilot_corpus": {"path": display_path(pilot_path), "sha256": sha256_file(pilot_path)},
            "pilot_capture": {"path": display_path(capture_path), "sha256": sha256_file(capture_path)},
            "capture_meta": {"path": display_path(meta_path), "sha256": sha256_file(meta_path)},
            "pin": pin_record,
            "seed": SEED,
            "pins": {"path": display_path(pins_path), "sha256": sha256_file(pins_path)},
        }
        return record

    correct = []
    tops = []
    for rid, prow in pilot_by_id.items():
        rrow = raw_by_id[rid]
        gold = prow["gold"]
        if rrow.get("gold") != gold:
            raise SystemExit(f"g6-screen: DRIFT: capture gold for {rid} is {rrow.get('gold')!r}, "
                             f"pilot gold is {gold!r}")
        y = 1.0 if rrow.get("correct") else 0.0
        key = (rrow.get("record") or {}).get("key")
        if bool(key == gold) != bool(rrow.get("correct")):
            raise SystemExit(f"g6-screen: DRIFT: capture 'correct' disagrees with record key for {rid}")
        correct.append(y)
        tops.append(top_probability(rrow["record"]))
    accuracy = sum(correct) / n
    raw_brier = sum((t - y) ** 2 for t, y in zip(tops, correct)) / n
    q2 = q2_regime(tops) if role == "validation" else None
    if n != PILOT_N:
        ok, reason = False, f"ineligible: pilot has {n} rows, protocol requires exactly {PILOT_N}"
    else:
        ok, reason = eligibility(role, accuracy, raw_brier, q1["distinct"], q1["shared_initials"])
    return {
        "schema": SCHEMA,
        "role": role,
        "set_id": set_id,
        "stats": {"n": n, "decoded": decoded,
                  "accuracy": round(accuracy, 6), "raw_brier": round(raw_brier, 6)},
        "bands": SCREEN_BANDS[role],
        "eligible": ok,
        "reason": reason,
        "q1": q1,
        "q2": q2,
        "pilot_corpus": {"path": display_path(pilot_path), "sha256": sha256_file(pilot_path)},
        "pilot_capture": {"path": display_path(capture_path), "sha256": sha256_file(capture_path)},
        "capture_meta": {"path": display_path(meta_path), "sha256": sha256_file(meta_path)},
        "pin": pin_record,
        "seed": SEED,
        "pins": {"path": display_path(pins_path), "sha256": sha256_file(pins_path)},
    }


def _resolve(path_text: str) -> pathlib.Path:
    p = pathlib.Path(path_text)
    return p if p.is_absolute() else ROOT / p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G6 pilot screen (F-only eligibility + Q1/Q2)")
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
            raise SystemExit("g6-screen: check requires a record path")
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
            print(f"g6-screen: DRIFT — committed record {path} does not reproduce", file=sys.stderr)
            for key in sorted(set(rec) | set(committed)):
                if rec.get(key) != committed.get(key):
                    print(f"  - {key} differs", file=sys.stderr)
            return 1
        print(f"g6-screen: OK — {rec['set_id']} ({rec['role']}) {rec['reason']}")
        return 0

    if not (args.role and args.pilot and args.capture and args.meta):
        raise SystemExit("g6-screen: report/write need --role, --pilot, --capture and --meta")
    pins_path = args.pins or DEFAULT_PINS
    rec = compute(args.role, args.pilot, args.capture, args.meta, pins_path)

    if args.mode == "report":
        print(f"{rec['set_id']} ({rec['role']}): n={rec['stats']['n']} decoded={rec['stats']['decoded']} "
              f"accuracy={rec['stats']['accuracy']} raw_brier={rec['stats']['raw_brier']}")
        print(f"  {rec['reason']}")
        print(f"  eligible={rec['eligible']} q1_distinct={rec['q1']['distinct']}"
              + (f" q2_tag={rec['q2']['tag']} low={rec['q2']['low_confidence_rows']}"
                 if rec.get("q2") else ""))
        return 0

    if not args.path:
        raise SystemExit("g6-screen: write requires an output path")
    out = pathlib.Path(args.path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {out} ({'eligible' if rec['eligible'] else 'ineligible'})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""G5 pilot screen — pre-freeze eligibility record (umpire-side).

Implements the pilot-screen protocol of `design/W9-G5-PREREG.md` section 3.2 (ratified
2026-12-14):

  * the pilot subset is 60 dedicated rows per candidate corpus, disjoint from the final
    corpus rows; the pilot is captured once under the pinned local server;
  * eligibility uses ONLY raw (F) statistics of the top probability — mean accuracy and
    raw Brier. No calibration arm (A, D, S, T_i) is read, fitted or consulted here;
  * bands (3-label vocabularies, frozen):
        test:       accuracy in [0.55, 0.98] and raw Brier in [0.02, 0.30]
        fit:        accuracy in (0.80, 0.98)
        validation: accuracy in (0.70, 0.98)
  * emits an eligibility record carrying the stats, bands, verdict, reason and the hashes
    of the pilot corpus, pilot capture, capture meta and pins file; `check` refuses on any
    pin/hash drift or recomputation disagreement.

USAGE:
    python3 calibration/g5_screen.py report --role test \
        --pilot calibration/g5/pilot/test-01/pilot.jsonl \
        --capture calibration/g5/pilot/test-01/pilot.raw.jsonl \
        --meta calibration/g5/pilot/test-01/pilot.meta.json
    python3 calibration/g5_screen.py write calibration/g5/pilot/test-01/screen.json \
        --role test --pilot ... --capture ... --meta ...
    python3 calibration/g5_screen.py check calibration/g5/pilot/test-01/screen.json

The screen record is pinned in the G5 manifest (`calibration/g5/manifest.json`) and
re-checked by `spec/g5_eval.py`; a screened-out candidate is never edited and re-piloted
into eligibility — a replacement candidate is authored fresh (prereg section 3.2).
"""

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_PINS = ROOT / "harness" / "pins.json"
SCHEMA = "umpire-g5-screen/0.1"
SEED = 7
EXPECTED_HOST_SHA256 = "sha256:1e769fcd99223f5a"

# Frozen section 3.2 bands (inclusive flags are part of the rule). Kept in sync with
# spec/g5_eval.py by a differential test.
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
        raise SystemExit(f"g5-screen: missing input {display_path(path)}")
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


def eligibility(role: str, accuracy: float, raw_brier: float) -> tuple:
    """Return (eligible, reason) for the frozen section 3.2 bands."""
    if role not in SCREEN_BANDS:
        raise SystemExit(f"g5-screen: unknown role {role!r}")
    bands = SCREEN_BANDS[role]
    failures = []
    if not _band_ok(bands["accuracy"], accuracy):
        failures.append(f"accuracy {accuracy:.6f} outside {_band_shape(bands['accuracy'])}")
    if "raw_brier" in bands and not _band_ok(bands["raw_brier"], raw_brier):
        failures.append(f"raw Brier {raw_brier:.6f} outside {_band_shape(bands['raw_brier'])}")
    if failures:
        return False, "ineligible: " + "; ".join(failures)
    parts = [f"accuracy {accuracy:.6f} in {_band_shape(bands['accuracy'])}"]
    if "raw_brier" in bands:
        parts.append(f"raw Brier {raw_brier:.6f} in {_band_shape(bands['raw_brier'])}")
    return True, "eligible: " + "; ".join(parts)


def _verify_pin(meta: dict, pins: dict, pin_id: str) -> dict:
    pin = pins.get(pin_id)
    if not pin:
        raise SystemExit(f"g5-screen: pin {pin_id!r} not found in pins file")
    got = meta.get("pin") or {}
    checks = (
        ("weights_hash", pin["weights_hash"]),
        ("runner_binary_sha256", pin["runner"]["binary_sha256"]),
        ("gguf_sha256", pin["gguf"]["sha256"]),
        ("prompt_template_sha256", pin["prompt_template_sha256"]),
    )
    for key, want in checks:
        if got.get(key) != want:
            raise SystemExit(f"g5-screen: PIN DRIFT for {pin_id} {key}: "
                             f"capture meta {got.get(key)!r} != pins {want!r}")
    if meta.get("seed") != SEED:
        raise SystemExit(f"g5-screen: capture seed {meta.get('seed')!r} != frozen seed {SEED}")
    host = (meta.get("capture") or {}).get("host_sha256")
    if host != EXPECTED_HOST_SHA256:
        raise SystemExit(f"g5-screen: host pin drift: capture host {host!r} != "
                         f"frozen host {EXPECTED_HOST_SHA256!r}")
    if not (meta.get("capture") or {}).get("complete"):
        raise SystemExit("g5-screen: pilot capture is not complete (meta.capture.complete is not true)")
    return {
        "id": pin_id,
        "weights_hash": pin["weights_hash"],
        "runner_binary_sha256": pin["runner"]["binary_sha256"],
        "gguf_sha256": pin["gguf"]["sha256"],
        "prompt_template_sha256": pin["prompt_template_sha256"],
        "host_sha256": host,
    }


def compute(role: str, pilot_path: pathlib.Path, capture_path: pathlib.Path,
            meta_path: pathlib.Path, pins_path: pathlib.Path) -> dict:
    pilot = load_jsonl(pilot_path)
    raw = load_jsonl(capture_path)
    if not meta_path.exists():
        raise SystemExit(f"g5-screen: missing capture meta {display_path(meta_path)}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if not pins_path.exists():
        raise SystemExit(f"g5-screen: missing pins file {display_path(pins_path)}")
    pins = json.loads(pins_path.read_text(encoding="utf-8"))

    # corpus/meta hash linkage: the capture must be of this pilot corpus, unedited
    if _sha_hex((meta.get("corpus") or {}).get("sha256", "")) != sha256_file(pilot_path):
        raise SystemExit("g5-screen: DRIFT: capture meta pins a different pilot corpus hash "
                         f"({display_path(pilot_path)})")
    if _sha_hex((meta.get("hashes") or {}).get("raw_sha256", "")) != sha256_file(capture_path):
        raise SystemExit("g5-screen: DRIFT: capture meta pins a different raw capture hash "
                         f"({display_path(capture_path)})")
    pin_record = _verify_pin(meta, pins, (meta.get("pin") or {}).get("id", ""))

    if not pilot:
        raise SystemExit("g5-screen: pilot corpus is empty")
    set_ids = {r.get("set_id") for r in pilot}
    if len(set_ids) != 1 or None in set_ids:
        raise SystemExit(f"g5-screen: pilot rows must carry one uniform set_id, got {sorted(set_ids)}")
    set_id = next(iter(set_ids))
    pilot_by_id = {r["id"]: r for r in pilot}
    if len(pilot_by_id) != len(pilot):
        raise SystemExit("g5-screen: duplicate pilot row ids")
    raw_by_id = {r["id"]: r for r in raw}
    if len(raw_by_id) != len(raw):
        raise SystemExit("g5-screen: duplicate ids in pilot capture")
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
            raise SystemExit(f"g5-screen: DRIFT: capture gold for {rid} is {rrow.get('gold')!r}, "
                             f"pilot gold is {gold!r}")
        y = 1.0 if rrow.get("correct") else 0.0
        key = (rrow.get("record") or {}).get("key")
        if bool(key == gold) != bool(rrow.get("correct")):
            raise SystemExit(f"g5-screen: DRIFT: capture 'correct' disagrees with record key for {rid}")
        correct.append(y)
        tops.append(top_probability(rrow["record"]))
    accuracy = sum(correct) / n
    raw_brier = sum((t - y) ** 2 for t, y in zip(tops, correct)) / n
    ok, reason = eligibility(role, accuracy, raw_brier)
    return {
        "schema": SCHEMA,
        "role": role,
        "set_id": set_id,
        "stats": {"n": n, "decoded": decoded,
                  "accuracy": round(accuracy, 6), "raw_brier": round(raw_brier, 6)},
        "bands": SCREEN_BANDS[role],
        "eligible": ok,
        "reason": reason,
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
    ap = argparse.ArgumentParser(description="G5 pilot screen (F-only eligibility)")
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
            raise SystemExit("g5-screen: check requires a record path")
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
            print(f"g5-screen: DRIFT — committed record {path} does not reproduce", file=sys.stderr)
            for key in sorted(set(rec) | set(committed)):
                if rec.get(key) != committed.get(key):
                    print(f"  - {key} differs", file=sys.stderr)
            return 1
        print(f"g5-screen: OK — {rec['set_id']} ({rec['role']}) {rec['reason']}")
        return 0

    if not (args.role and args.pilot and args.capture and args.meta):
        raise SystemExit("g5-screen: report/write need --role, --pilot, --capture and --meta")
    pins_path = args.pins or DEFAULT_PINS
    rec = compute(args.role, args.pilot, args.capture, args.meta, pins_path)

    if args.mode == "report":
        print(f"{rec['set_id']} ({rec['role']}): n={rec['stats']['n']} decoded={rec['stats']['decoded']} "
              f"accuracy={rec['stats']['accuracy']} raw_brier={rec['stats']['raw_brier']}")
        print(f"  {rec['reason']}")
        print(f"  eligible={rec['eligible']}")
        return 0

    if not args.path:
        raise SystemExit("g5-screen: write requires an output path")
    out = pathlib.Path(args.path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {out} ({'eligible' if rec['eligible'] else 'ineligible'})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""G5 roster — apply the frozen pilot-screen selection rule (umpire-side).

Implements `calibration/g5/PILOT-PLAN.md` (authorized 2026-12-14):

  * a candidate is selectable only with `screen.json` `eligible: true` (F-only bands,
    computed by `calibration/g5_screen.py`);
  * within each role, eligible candidates are selected in ascending `set_id` order until
    the slots fill: 8 test, 4 fit, 1 validation;
  * every non-selected candidate is recorded under `dropped` with its F-only stats and
    reason; ineligible candidates keep the screen tool's reason.

Modes:
    report              print the selection table, write nothing
    write PATH          write the roster (normally calibration/g5/roster.json)
    check PATH          re-derive and refuse a drifted or edited roster

No arm delta (A/D/S/T_i) is read or computed here.
"""

import argparse
import datetime
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G5 = ROOT / "calibration" / "g5"
PILOT = G5 / "pilot"
SCHEMA = "umpire-g5-roster/0.1"
SLOTS = {"fit": 4, "validation": 1, "test": 8}
SELECTION_RULE = ("eligible screen.json only; ascending set_id within each role; "
                  "first 8 test / 4 fit / 1 validation; all others recorded under dropped "
                  "with F-only stats and reason (calibration/g5/PILOT-PLAN.md)")


def fail(msg: str) -> "NoReturn":
    raise SystemExit(f"g5-roster: {msg}")


def load_screens(pilot_dir: pathlib.Path) -> list:
    if not pilot_dir.exists():
        fail(f"missing pilot directory {pilot_dir}")
    records = []
    for d in sorted((p for p in pilot_dir.iterdir() if p.is_dir()), key=lambda p: p.name):
        screen = d / "screen.json"
        if not screen.exists():
            fail(f"{screen}: missing screen record — screen every candidate before the roster")
        rec = json.loads(screen.read_text(encoding="utf-8"))
        if rec.get("schema") != "umpire-g5-screen/0.1":
            fail(f"{screen}: schema is {rec.get('schema')!r}, expected 'umpire-g5-screen/0.1'")
        if rec.get("set_id") != d.name:
            fail(f"{screen}: set_id {rec.get('set_id')!r} does not match directory {d.name!r}")
        role = rec.get("role")
        if role not in SLOTS:
            fail(f"{screen}: role {role!r} is not one of {sorted(SLOTS)}")
        stats = rec.get("stats") or {}
        for key in ("n", "decoded", "accuracy", "raw_brier"):
            if key not in stats:
                fail(f"{screen}: stats.{key} missing")
        if not isinstance(rec.get("eligible"), bool):
            fail(f"{screen}: eligible must be a boolean")
        records.append({"id": d.name, "role": role, "eligible": rec["eligible"],
                        "reason": rec.get("reason", ""), "stats": stats,
                        "screen": rec})
    return records


def select(records: list) -> dict:
    selected = {}
    dropped = []
    for role in ("fit", "validation", "test"):
        eligible = sorted((r for r in records if r["role"] == role and r["eligible"]),
                          key=lambda r: r["id"])
        slots = SLOTS[role]
        if len(eligible) < slots:
            fail(f"{role}: {len(eligible)} eligible candidate(s), need {slots} — "
                 "author fresh replacement candidates; never edit and re-pilot a screened candidate")
        chosen = eligible[:slots]
        selected[role] = [r["id"] for r in chosen]
        for r in records:
            if r["role"] != role:
                continue
            if r["id"] in selected[role]:
                continue
            if r["eligible"]:
                reason = (f"eligible but not selected: ascending set_id rule, "
                          f"{role} slots full ({slots})")
            else:
                reason = r["reason"] or "ineligible: pilot screen"
            dropped.append({"id": r["id"], "role": role, "reason": reason,
                            "stats": {"accuracy": r["stats"]["accuracy"],
                                      "raw_brier": r["stats"]["raw_brier"]}})
    return {
        "schema": SCHEMA,
        "created": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
        "authorization": {"owner_decision": "2026-12-14", "pilot_decision_cap": 1560,
                          "per_candidate_cap": 60},
        "selection_rule": SELECTION_RULE,
        "slots": dict(SLOTS),
        "fit": selected["fit"],
        "validation": selected["validation"],
        "test": selected["test"],
        "dropped": sorted(dropped, key=lambda d: (d["role"], d["id"])),
        "pilot_stats": {r["id"]: {"role": r["role"], "eligible": r["eligible"],
                                  "n": r["stats"]["n"],
                                  "accuracy": r["stats"]["accuracy"],
                                  "raw_brier": r["stats"]["raw_brier"],
                                  "reason": r["reason"]}
                        for r in records},
    }


def print_report(roster: dict) -> None:
    print("role         selected (ascending set_id)")
    for role in ("fit", "validation", "test"):
        print(f"{role:12s} {', '.join(roster[role])}")
    print(f"dropped: {len(roster['dropped'])}")
    for d in roster["dropped"]:
        stats = d["stats"]
        print(f"  - {d['role']}/{d['id']}: {d['reason']} "
              f"(acc={stats['accuracy']}, raw_brier={stats['raw_brier']})")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G5 roster (frozen pilot-screen selection)")
    ap.add_argument("mode", choices=("report", "write", "check"))
    ap.add_argument("path", nargs="?")
    args = ap.parse_args(argv)
    if args.mode != "report" and not args.path:
        fail("write/check need a roster path")
    records = load_screens(PILOT)
    roster = select(records)
    if args.mode == "report":
        print_report(roster)
        return 0
    path = pathlib.Path(args.path)
    rendered = json.dumps(roster, indent=2, sort_keys=True) + "\n"
    if args.mode == "write":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rendered, encoding="utf-8")
        print_report(roster)
        print(f"wrote {path}")
        return 0
    if not path.exists():
        fail(f"missing committed roster {path}")
    if path.read_text(encoding="utf-8") != rendered:
        fail("DRIFT: committed roster does not reproduce from the pilot screen records")
    print(f"g5-roster: OK — {path} reproduces (8 test / 4 fit / 1 validation)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

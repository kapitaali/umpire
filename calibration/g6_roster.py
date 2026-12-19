#!/usr/bin/env python3
"""G6 roster — apply the ratified pilot-screen selection rule (umpire-side).

Implements `design/W9-G6-PREREG.md` sections 3.2–3.3 (RATIFIED 2026-12-19; a separate
owner capture authorization is still required):

  * a candidate is selectable only with `screen.json` `eligible: true` (F-only bands plus
    Q1 pairwise-distinct label initials, computed by `calibration/g6_screen.py`);
  * fit: first 4 eligible candidates in ascending `set_id` order;
  * validation: 2 slots, first taking the lowest-id eligible `confident` candidate and the
    lowest-id eligible `mixed` candidate (Q2 regime coverage), then filling remaining slots
    in ascending `set_id` if any; selected validation ids are stored in ascending order;
  * test: first 8 eligible candidates in ascending `set_id` order;
  * every non-selected candidate is recorded under `dropped` with its F-only stats and
    reason; ineligible candidates keep the screen tool's reason.

Modes:
    report              print the selection table, write nothing
    write PATH          write the roster (normally calibration/g6/roster.json)
    check PATH          re-derive and refuse a drifted or edited roster

No arm delta (A/D/S/T_i) is read or computed here.
"""

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G6 = ROOT / "calibration" / "g6"
PILOT = G6 / "pilot"
SCHEMA = "umpire-g6-roster/0.1"
SLOTS = {"fit": 4, "validation": 2, "test": 8}
SELECTION_RULE = ("eligible screen.json only (Q1 distinct initials + F-only bands); "
                  "fit/test ascending set_id; validation coverage: lowest-id eligible "
                  "confident + lowest-id eligible mixed first, then ascending set_id; "
                  "all others recorded under dropped with F-only stats and reason "
                  "(design/W9-G6-PREREG.md sections 3.2-3.3, RATIFIED 2026-12-19)")


def fail(msg: str) -> "NoReturn":
    raise SystemExit(f"g6-roster: {msg}")


def load_screens(pilot_dir: pathlib.Path) -> list:
    if not pilot_dir.exists():
        fail(f"missing pilot directory {pilot_dir}")
    records = []
    for d in sorted((p for p in pilot_dir.iterdir() if p.is_dir()), key=lambda p: p.name):
        screen = d / "screen.json"
        if not screen.exists():
            fail(f"{screen}: missing screen record — screen every candidate before the roster")
        rec = json.loads(screen.read_text(encoding="utf-8"))
        if rec.get("schema") != "umpire-g6-screen/0.1":
            fail(f"{screen}: schema is {rec.get('schema')!r}, expected 'umpire-g6-screen/0.1'")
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
        q1 = rec.get("q1")
        if not isinstance(q1, dict):
            fail(f"{screen}: Q1 initial check missing")
        if rec.get("eligible") is True and q1.get("distinct") is not True:
            fail(f"{screen}: eligible screen record must have pairwise-distinct Q1 initials")
        q2_tag = None
        if role == "validation":
            q2 = rec.get("q2")
            if q2 is not None:
                if not isinstance(q2, dict):
                    fail(f"{screen}: validation q2 must be an object or null")
                q2_tag = q2.get("tag")
                if q2_tag not in ("confident", "mixed", "unclassified"):
                    fail(f"{screen}: validation q2.tag is {q2_tag!r}")
        records.append({"id": d.name, "role": role, "eligible": rec["eligible"],
                        "reason": rec.get("reason", ""), "stats": stats,
                        "q2_tag": q2_tag, "screen": rec})
    return records


def _select_validation(eligible: list, slots: int) -> list:
    confident = [r for r in eligible if r["q2_tag"] == "confident"]
    mixed = [r for r in eligible if r["q2_tag"] == "mixed"]
    if not confident or not mixed:
        fail("validation: eligible candidates do not cover both confident (<=6/60 low) and "
             "mixed (>=15/60 low) Q2 regimes — author fresh replacement candidates")
    chosen = [confident[0], mixed[0]]
    chosen_ids = {r["id"] for r in chosen}
    for r in eligible:
        if len(chosen) >= slots:
            break
        if r["id"] not in chosen_ids:
            chosen.append(r)
            chosen_ids.add(r["id"])
    return chosen[:slots]


def select(records: list) -> dict:
    selected = {}
    for role in ("fit", "validation", "test"):
        eligible = sorted((r for r in records if r["role"] == role and r["eligible"]),
                          key=lambda r: r["id"])
        slots = SLOTS[role]
        if len(eligible) < slots:
            fail(f"{role}: {len(eligible)} eligible candidate(s), need {slots} — "
                 "author fresh replacement candidates; never edit and re-pilot a screened candidate")
        if role == "validation":
            for r in eligible:
                if r["q2_tag"] is None:
                    fail(f"validation/{r['id']}: eligible candidate missing q2 regime tag")
            chosen = _select_validation(eligible, slots)
        else:
            chosen = eligible[:slots]
        selected[role] = sorted(r["id"] for r in chosen)

    dropped = []
    for role in ("fit", "validation", "test"):
        chosen_ids = set(selected[role])
        for r in sorted((x for x in records if x["role"] == role), key=lambda x: x["id"]):
            if r["id"] in chosen_ids:
                continue
            if r["eligible"]:
                if role == "validation":
                    reason = ("eligible but not selected: validation coverage rule "
                              "(confident+mixed first, then ascending set_id)")
                else:
                    reason = (f"eligible but not selected: ascending set_id rule, "
                              f"{role} slots full ({SLOTS[role]})")
            else:
                reason = r["reason"] or "ineligible: pilot screen"
            stats = {"accuracy": r["stats"]["accuracy"], "raw_brier": r["stats"]["raw_brier"]}
            if role == "validation":
                stats["q2_tag"] = r["q2_tag"]
            dropped.append({"id": r["id"], "role": role, "reason": reason, "stats": stats})

    pilot_stats = {}
    for r in sorted(records, key=lambda x: x["id"]):
        ps = {"role": r["role"], "eligible": r["eligible"], "n": r["stats"]["n"],
              "accuracy": r["stats"]["accuracy"], "raw_brier": r["stats"]["raw_brier"],
              "reason": r["reason"]}
        if r["role"] == "validation":
            ps["q2_tag"] = r["q2_tag"]
        pilot_stats[r["id"]] = ps

    by_id = {r["id"]: r for r in records}
    return {
        "schema": SCHEMA,
        "selection_rule": SELECTION_RULE,
        "slots": dict(SLOTS),
        "fit": selected["fit"],
        "validation": selected["validation"],
        "test": selected["test"],
        "validation_regimes": {sid: by_id[sid]["q2_tag"] for sid in selected["validation"]},
        "dropped": sorted(dropped, key=lambda d: (d["role"], d["id"])),
        "pilot_stats": pilot_stats,
    }


def print_report(roster: dict) -> None:
    print("role         selected (ascending set_id)")
    for role in ("fit", "validation", "test"):
        extra = ""
        if role == "validation":
            extra = "  [" + ", ".join(f"{sid}={roster['validation_regimes'][sid]}"
                                      for sid in roster["validation"]) + "]"
        print(f"{role:12s} {', '.join(roster[role])}{extra}")
    print(f"dropped: {len(roster['dropped'])}")
    for d in roster["dropped"]:
        stats = d["stats"]
        print(f"  - {d['role']}/{d['id']}: {d['reason']} "
              f"(acc={stats['accuracy']}, raw_brier={stats['raw_brier']})")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G6 roster (ratified pilot-screen selection)")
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
        return 0
    if not path.exists():
        print(f"no committed roster at {path}", file=sys.stderr)
        return 2
    if path.read_text(encoding="utf-8") != rendered:
        print(f"g6-roster: DRIFT — committed roster {path} does not reproduce", file=sys.stderr)
        return 1
    print(f"g6-roster: OK — {path} reproduces ({len(roster['test'])} test / "
          f"{len(roster['fit'])} fit / {len(roster['validation'])} validation)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

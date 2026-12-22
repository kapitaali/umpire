#!/usr/bin/env python3
"""G7 roster — apply the ratified pilot-screen stratified selection rule (umpire-side).

Implements `design/W9-G7-PREREG.md` sections 4.1, 5.1 and 5.2 (RATIFIED 2026-12-22; a
separate owner capture authorization is still required):

  * a candidate is selectable only with `screen.json` `eligible: true` (F-only G7 bands
    plus Q1 Option A pairwise-distinct label initials, computed by `calibration/g7_screen.py`);
  * fit: 6 slots, 2 per F-only pilot stratum (`easy`, `mid`, `hard_mixed`); within each
    stratum the lowest `set_id` eligible candidates in ascending order;
  * validation: 3 slots, the lowest-id eligible candidate for each of the three regimes
    (`easy`, `confident_mid`, `mixed`);
  * test: 10 slots, the lowest `set_id` eligible candidates in ascending order;
  * every non-selected candidate is recorded under `dropped` with its F-only stats and
    reason; ineligible candidates keep the screen tool's reason.

Modes:
    report              print the selection table, write nothing
    write PATH          write the roster (normally calibration/g7/roster.json)
    check PATH          re-derive and refuse a drifted or edited roster

No arm delta (A/D/Z/M/T_i) is read or computed here.
"""

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G7 = ROOT / "calibration" / "g7"
PILOT = G7 / "pilot"
SCHEMA = "umpire-g7-roster/0.1"
SLOTS = {"fit": 6, "validation": 3, "test": 10}
FIT_PER_STRATUM = {"easy": 2, "mid": 2, "hard_mixed": 2}
FIT_STRATA = ("easy", "mid", "hard_mixed")
VALIDATION_REGIMES = ("easy", "confident_mid", "mixed")
SELECTION_RULE = (
    "eligible screen.json only (Q1 distinct initials + G7 F-only bands); "
    "fit stratified ascending set_id: 2 per stratum easy/mid/hard_mixed; "
    "validation coverage: lowest-id eligible per regime easy/confident_mid/mixed; "
    "test ascending set_id (10 slots); all others recorded under dropped with F-only "
    "stats and reason (design/W9-G7-PREREG.md sections 4.1, 5.1-5.2, RATIFIED 2026-12-22)"
)


def fail(msg: str) -> "NoReturn":
    raise SystemExit(f"g7-roster: {msg}")


def load_screens(pilot_dir: pathlib.Path) -> list:
    if not pilot_dir.exists():
        fail(f"missing pilot directory {pilot_dir}")
    records = []
    for d in sorted((p for p in pilot_dir.iterdir() if p.is_dir()), key=lambda p: p.name):
        screen = d / "screen.json"
        if not screen.exists():
            fail(f"{screen}: missing screen record — screen every candidate before the roster")
        rec = json.loads(screen.read_text(encoding="utf-8"))
        if rec.get("schema") != "umpire-g7-screen/0.1":
            fail(f"{screen}: schema is {rec.get('schema')!r}, expected 'umpire-g7-screen/0.1'")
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

        fit_obj = rec.get("fit_stratum")
        val_obj = rec.get("validation_regime")
        over_obj = rec.get("overconfidence")
        stratum = None
        regime = None
        if role == "fit":
            if fit_obj is not None:
                if not isinstance(fit_obj, dict):
                    fail(f"{screen}: fit_stratum must be an object or null")
                stratum = fit_obj.get("stratum")
                if stratum not in (*FIT_STRATA, None):
                    fail(f"{screen}: fit_stratum.stratum is {stratum!r}")
            if val_obj is not None:
                fail(f"{screen}: non-validation candidate carries validation_regime fields")
            if rec["eligible"] is True and stratum is None:
                fail(f"{screen}: eligible fit candidate is missing its fit stratum")
        elif role == "validation":
            if val_obj is not None:
                if not isinstance(val_obj, dict):
                    fail(f"{screen}: validation_regime must be an object or null")
                regime = val_obj.get("regime")
                if regime not in (*VALIDATION_REGIMES, None):
                    fail(f"{screen}: validation_regime.regime is {regime!r}")
            if fit_obj is not None:
                fail(f"{screen}: non-fit candidate carries fit_stratum fields")
            if rec["eligible"] is True and regime is None:
                fail(f"{screen}: eligible validation candidate is missing its regime")
        else:
            if fit_obj is not None or val_obj is not None:
                fail(f"{screen}: test candidate carries fit_stratum/validation_regime fields")
        if over_obj is not None:
            if not isinstance(over_obj, dict) or over_obj.get("tag") not in (
                    "overconfident", "not_overconfident"):
                fail(f"{screen}: overconfidence must be null or carry a valid descriptive tag")
        elif rec["eligible"] is True:
            fail(f"{screen}: eligible screen record is missing its descriptive overconfidence tag")

        records.append({
            "id": d.name, "role": role, "eligible": rec["eligible"],
            "reason": rec.get("reason", ""), "stats": stats,
            "stratum": stratum, "regime": regime, "overconfidence": over_obj,
            "screen": rec,
        })
    return records


def _dropped_stats(record: dict) -> dict:
    stats = {"accuracy": record["stats"]["accuracy"], "raw_brier": record["stats"]["raw_brier"]}
    if record["role"] == "fit" and record["stratum"] is not None:
        stats["fit_stratum"] = record["stratum"]
    if record["role"] == "validation" and record["regime"] is not None:
        stats["validation_regime"] = record["regime"]
    over = record.get("overconfidence")
    if isinstance(over, dict):
        stats["overconfidence"] = over.get("tag")
    return stats


def select(records: list) -> dict:
    selected = {}
    fit_strata = {}
    validation_regimes = {}

    # fit: 2 per stratum, lowest set_id within each stratum
    fit_eligible = sorted((r for r in records if r["role"] == "fit" and r["eligible"]),
                          key=lambda r: r["id"])
    chosen_fit = []
    for stratum in FIT_STRATA:
        group = [r for r in fit_eligible if r["stratum"] == stratum]
        need = FIT_PER_STRATUM[stratum]
        if len(group) < need:
            fail(f"fit stratum {stratum!r}: {len(group)} eligible candidate(s), need {need} — "
                 "author fresh replacement candidates; never edit and re-pilot a screened candidate")
        for r in group[:need]:
            chosen_fit.append(r)
            fit_strata[r["id"]] = stratum
    selected["fit"] = sorted(r["id"] for r in chosen_fit)

    # validation: lowest-id eligible per regime
    val_eligible = sorted((r for r in records if r["role"] == "validation" and r["eligible"]),
                          key=lambda r: r["id"])
    chosen_val = []
    for regime in VALIDATION_REGIMES:
        group = [r for r in val_eligible if r["regime"] == regime]
        if not group:
            fail(f"validation regime {regime!r}: 0 eligible candidate(s), need 1 — "
                 "author fresh replacement candidates; never edit and re-pilot a screened candidate")
        chosen_val.append(group[0])
        validation_regimes[group[0]["id"]] = regime
    selected["validation"] = sorted(r["id"] for r in chosen_val)

    # test: lowest 10 eligible ids
    test_eligible = sorted((r for r in records if r["role"] == "test" and r["eligible"]),
                           key=lambda r: r["id"])
    if len(test_eligible) < SLOTS["test"]:
        fail(f"test: {len(test_eligible)} eligible candidate(s), need {SLOTS['test']} — "
             "author fresh replacement candidates; never edit and re-pilot a screened candidate")
    selected["test"] = [r["id"] for r in test_eligible[:SLOTS["test"]]]

    dropped = []
    for role in ("fit", "validation", "test"):
        chosen_ids = set(selected[role])
        for r in sorted((x for x in records if x["role"] == role), key=lambda x: x["id"]):
            if r["id"] in chosen_ids:
                continue
            if r["eligible"]:
                if role == "fit":
                    reason = (f"eligible but not selected: ascending set_id rule, "
                              f"fit/{r['stratum']} slots full ({FIT_PER_STRATUM[r['stratum']]})")
                elif role == "validation":
                    reason = (f"eligible but not selected: ascending set_id rule, "
                              f"validation/{r['regime']} slots full (1)")
                else:
                    reason = (f"eligible but not selected: ascending set_id rule, "
                              f"test slots full ({SLOTS['test']})")
            else:
                reason = r["reason"] or "ineligible: pilot screen"
            dropped.append({"id": r["id"], "role": role, "reason": reason,
                            "stats": _dropped_stats(r)})

    pilot_stats = {}
    for r in sorted(records, key=lambda x: x["id"]):
        ps = {"role": r["role"], "eligible": r["eligible"], "n": r["stats"]["n"],
              "accuracy": r["stats"]["accuracy"], "raw_brier": r["stats"]["raw_brier"],
              "reason": r["reason"]}
        if r["role"] == "fit":
            ps["fit_stratum"] = r["stratum"]
        if r["role"] == "validation":
            ps["validation_regime"] = r["regime"]
        over = r.get("overconfidence")
        ps["overconfidence"] = over.get("tag") if isinstance(over, dict) else None
        pilot_stats[r["id"]] = ps

    return {
        "schema": SCHEMA,
        "selection_rule": SELECTION_RULE,
        "slots": dict(SLOTS),
        "fit": selected["fit"],
        "validation": selected["validation"],
        "test": selected["test"],
        "fit_strata": dict(sorted(fit_strata.items())),
        "validation_regimes": dict(sorted(validation_regimes.items())),
        "dropped": sorted(dropped, key=lambda d: (d["role"], d["id"])),
        "pilot_stats": pilot_stats,
    }


def print_report(roster: dict) -> None:
    print("role         selected (ascending set_id)")
    for role in ("fit", "validation", "test"):
        extra = ""
        if role == "fit":
            extra = "  [" + ", ".join(f"{sid}={roster['fit_strata'][sid]}"
                                      for sid in roster["fit"]) + "]"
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
    ap = argparse.ArgumentParser(description="G7 roster (ratified pilot-screen stratified selection)")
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
        print(f"g7-roster: DRIFT — committed roster {path} does not reproduce", file=sys.stderr)
        return 1
    print(f"g7-roster: OK — {path} reproduces ({len(roster['test'])} test / "
          f"{len(roster['fit'])} fit / {len(roster['validation'])} validation)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""Import rows into an authoring.json from a JSONL draft file (umpire-side).

Usage:
    python3 tools/g3_rows_import.py --set calibration/g3/g3-01/authoring.json \
        --rows calibration/g3/_rows-draft/g3-01.jsonl --merge

--merge replaces the rows list with the draft rows (after validation). Duplicate ids/texts
are refused. Nothing is built or captured; this only writes authoring.json.
"""
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "calibration"))
import make_corpus_g3 as b  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Import rows into an authoring.json")
    ap.add_argument("--set", required=True, help="path to authoring.json")
    ap.add_argument("--rows", required=True, help="path to newline-delimited {id,text,gold} rows")
    ap.add_argument("--merge", action="store_true", help="replace rows with the imported rows")
    args = ap.parse_args(argv)

    set_path = pathlib.Path(args.set).resolve()
    rows_path = pathlib.Path(args.rows).resolve()
    spec = json.loads(set_path.read_text(encoding="utf-8"))
    new_rows = [json.loads(l) for l in rows_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not args.merge:
        raise SystemExit("refusing to import without --merge (would replace authoring.json rows)")

    probe = dict(spec)
    probe["rows"] = new_rows
    probe_path = set_path.parent / "_import_probe.json"
    probe_path.write_text(json.dumps(probe), encoding="utf-8")
    try:
        b.load_authoring(probe_path)
    finally:
        probe_path.unlink(missing_ok=True)

    spec["rows"] = new_rows
    set_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(f"{spec.get('set_id', set_path.parent.name)}: imported {len(new_rows)} rows into {set_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

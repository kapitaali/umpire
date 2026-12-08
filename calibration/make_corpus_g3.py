#!/usr/bin/env python3
"""G3 corpus builder — the mechanical part of authoring a label set (umpire-side).

Implements the corpus construction rules of `design/W9-G3-PREREG.md` (section 3.2), the ratified
Q2 plan `design/W9-G3-CORPUS-PLAN-20261204.md` (D1-D10 + amendments A1-A4), and the frozen
manifest/ledger discipline of the card's sections 3.2.6, 3.4 and 3.5.

WHAT THIS TOOL DOES NOT DO: it never invents corpus content. Every row's text and gold label is
authored by a human and handed in as `authoring.json`; this tool validates that file, splits it
deterministically, and writes the mechanical artefacts:

    calibration/g3/<set_id>/corpus.jsonl     rows in the shape `calibration/capture.py` validates
    calibration/g3/<set_id>/split.json       root seed, per-set seed, ratio, per-label counts, assignment
    calibration/g3/<set_id>/policy.md        the policy + population + known limitations (A2)
    calibration/g3/<set_id>/checksums.sha256 per-set manifest, repo-root-relative, sha256sum -c-able
    calibration/g3/manifest.json             corpus-level manifest (freeze stage, then capture stage)
    calibration/g3/checksums.sha256         corpus-level manifest, sha256sum -c-able from the repo root

USAGE:
    python3 calibration/make_corpus_g3.py build   --set calibration/g3/<set_id>/authoring.json
    python3 calibration/make_corpus_g3.py finalize --stage freeze
    python3 calibration/make_corpus_g3.py finalize --stage capture

The freeze stage writes the corpus manifest BEFORE any decode (card section 3.4 step 0); the capture
stage adds each set's capture.meta.json and raw.jsonl hashes, so the evaluator can pin them
(card section 3.5). The authoring file is the only input; the tool never fetches, samples or
generates texts or labels.
"""

import argparse
import datetime
import hashlib
import json
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G3 = ROOT / "calibration" / "g3"
TEMPLATE = G3 / "POLICY-TEMPLATE.md"
ARTIFACT = ROOT / "calibration" / "umpire-cal-v3.json"
APPLY_PATH = ROOT / "spec" / "calibration_tools.py"
APPLY_DEPS = [ROOT / "spec" / "ledger_tools.py"]   # calibration_tools imports ledger_tools
EVALUATOR = ROOT / "spec" / "g3_eval.py"

ROOT_SEED = 20261023          # the repo's existing corpus seed constant
FIT_RATIO = 2.0               # Q2 D5: fit : held-out = 2 : 1
MIN_HELDOUT = 100             # Q3's floor: a set below it is not evaluable (card 4.3)
PER_SET_CAP = 450             # Q4: capture decisions per set
RUN_CAP = 2200                # Q4: capture decisions per run at K = 5


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path: pathlib.Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve()))


def die(msg: str) -> None:
    raise SystemExit(f"make_corpus_g3: {msg}")


# ---- authoring-file validation ---------------------------------------------------------
def load_authoring(path: pathlib.Path) -> dict:
    spec = json.loads(path.read_text(encoding="utf-8"))
    for key in ("set_id", "labels", "rows", "guide_text"):
        if key not in spec:
            die(f"{path}: missing required key {key!r}")
    labels = spec["labels"]
    if not isinstance(labels, list) or not 2 <= len(labels) <= 5:
        die(f"{path}: labels must be a list of 2-5 names (card 3.2.1)")
    if len(set(labels)) != len(labels):
        die(f"{path}: duplicate label names")
    guide = spec["guide_text"]
    if not isinstance(guide, str) or not guide.endswith("Message: "):
        die(f"{path}: guide_text must end with 'Message: ' (the capture's state shape)")
    rows = spec["rows"]
    if not rows:
        die(f"{path}: no rows")
    ids, texts = set(), set()
    for r in rows:
        for key in ("id", "text", "gold"):
            if key not in r:
                die(f"{path}: a row is missing {key!r}")
        if r["id"] in ids:
            die(f"{path}: duplicate row id {r['id']!r}")
        ids.add(r["id"])
        if r["text"] in texts:
            die(f"{path}: duplicate row text (row {r['id']!r})")
        texts.add(r["text"])
        if r["gold"] not in labels:
            die(f"{path}: row {r['id']!r} has gold {r['gold']!r}, not in labels")
        t = r["text"]
        if not t or t != t.strip():
            die(f"{path}: row {r['id']!r} text is blank or padded")
        if "\n" in t or "\r" in t:
            die(f"{path}: row {r['id']!r} text is multiline")
        if not t.isascii():
            die(f"{path}: row {r['id']!r} text is not ASCII")
    by_label = {lab: sum(1 for r in rows if r["gold"] == lab) for lab in labels}
    for lab, n in by_label.items():
        if n < 2:
            die(f"{path}: label {lab!r} has {n} row(s); at least 2 are needed to split")
    spec["_by_label"] = by_label
    return spec


def split_rows(spec: dict, fit_ratio: float) -> tuple:
    """Deterministic, stratified, per-label split. fit = the fit part (train), test = held-out."""
    index = int(spec.get("set_index", 0))
    root_seed = int(spec.get("root_seed", ROOT_SEED))
    per_set_seed = root_seed + index
    rng = random.Random(per_set_seed)
    assignment, counts = {}, {"train": 0, "test": 0}
    per_label = {}
    for lab in spec["labels"]:
        items = [r for r in spec["rows"] if r["gold"] == lab]
        rng.shuffle(items)
        heldout = int(len(items) // (1.0 + fit_ratio))
        if heldout < 1:
            die(f"label {lab!r}: {len(items)} rows cannot fill a held-out part at ratio {fit_ratio}")
        for i, r in enumerate(items):
            assignment[r["id"]] = "test" if i < heldout else "train"
        per_label[lab] = {"train": len(items) - heldout, "test": heldout}
        counts["train"] += len(items) - heldout
        counts["test"] += heldout
    return assignment, counts, per_label, per_set_seed, root_seed


# ---- build ------------------------------------------------------------------------------
def build(set_path: pathlib.Path, fit_ratio: float, min_heldout: int) -> int:
    spec = load_authoring(set_path)
    set_dir = set_path.parent
    set_dir.mkdir(parents=True, exist_ok=True)
    assignment, counts, per_label, per_set_seed, root_seed = split_rows(spec, fit_ratio)

    if counts["test"] < min_heldout:
        die(f"{spec['set_id']}: held-out rows {counts['test']} < floor {min_heldout} "
            "(Q3's coupling; such a set is not evaluable) — add rows")

    rows_out = []
    for r in sorted(spec["rows"], key=lambda x: (x["gold"], x["id"])):
        rows_out.append({
            "id": r["id"],
            "state": {"text": spec["guide_text"] + r["text"]},
            "message": r["text"],
            "labels": list(spec["labels"]),
            "gold": r["gold"],
            "split": assignment[r["id"]],
        })
    corpus = set_dir / "corpus.jsonl"
    corpus.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows_out), encoding="utf-8")

    split_meta = {
        "schema": "umpire-g3-split/0.1",
        "set_id": spec["set_id"],
        "root_seed": root_seed,
        "per_set_seed": per_set_seed,
        "fit_ratio": fit_ratio,
        "counts": counts,
        "per_label": per_label,
        "assignment": assignment,
    }
    split_path = set_dir / "split.json"
    split_path.write_text(json.dumps(split_meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    policy = render_policy(spec, counts, per_label, per_set_seed, root_seed, fit_ratio)
    policy_path = set_dir / "policy.md"
    policy_path.write_text(policy, encoding="utf-8")

    sums = set_dir / "checksums.sha256"
    lines = []
    for p in (corpus, split_path, policy_path):
        lines.append(f"{sha256_file(p)}  {rel(p)}")
    sums.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{spec['set_id']}: {counts['train']} fit rows, {counts['test']} held-out rows, "
          f"{len(spec['labels'])} labels, per-set seed {per_set_seed}")
    print(f"  wrote {rel(corpus)}, {rel(split_path)}, {rel(policy_path)}, {rel(sums)}")
    return 0


def render_policy(spec: dict, counts: dict, per_label: dict, per_set_seed: int,
                  root_seed: int, fit_ratio: float) -> str:
    head = ""
    if TEMPLATE.exists():
        head = TEMPLATE.read_text(encoding="utf-8")
    else:
        head = ("# Set policy — {set_id}\n\n"
                "## Label vocabulary\n\n{labels}\n\n"
                "## Gold-label policy\n\n{policy_text}\n\n"
                "## Population and limitations\n\n{population_note}\n\n{limitations}\n\n"
                "## Authorship and independence\n\n{authored_by}\n\n{reviewed_by}\n\n{attested_on}\n")
    limitations = "\n".join(f"- {x}" for x in spec.get("known_limitations", [])) or "- (none recorded)"
    return head.format(
        set_id=spec["set_id"],
        labels=", ".join(f"`{lab}`" for lab in spec["labels"]),
        policy_text=spec.get("policy_text", "(no policy text supplied — add one before the freeze)"),
        population_note=spec.get("population_note", "(population not recorded)"),
        population=spec.get("population", "(not recorded)"),
        limitations=limitations,
        authored_by=spec.get("authored_by", "(author not recorded)"),
        reviewed_by=spec.get("reviewed_by", "(reviewer not recorded — a second person who did not run "
                                              "the evaluation, or the single-author tag)"),
        attested_on=spec.get("attested_on", "(attestation date not recorded)"),
        counts=json.dumps(counts, sort_keys=True),
        per_label=json.dumps(per_label, sort_keys=True),
        per_set_seed=per_set_seed,
        root_seed=root_seed,
        fit_ratio=fit_ratio,
    )


# ---- finalize ---------------------------------------------------------------------------
def finalize(stage: str, cap: int, per_set_cap: int) -> int:
    if not G3.exists():
        die("calibration/g3/ does not exist")
    set_dirs = sorted(p for p in G3.iterdir() if p.is_dir() and (p / "authoring.json").exists())
    if not set_dirs:
        die("no calibration/g3/<set_id>/authoring.json found")
    if not ARTIFACT.exists():
        die(f"artifact of record missing: {rel(ARTIFACT)}")
    if not APPLY_PATH.exists():
        die(f"apply-path module missing: {rel(APPLY_PATH)}")
    if not EVALUATOR.exists():
        die(f"evaluator missing: {rel(EVALUATOR)} (card 3.5: it must exist and be pinned BEFORE "
            "the first decode)")

    sets = []
    for d in set_dirs:
        spec = json.loads((d / "authoring.json").read_text(encoding="utf-8"))
        entry = {
            "id": spec["set_id"],
            "labels": spec["labels"],
            "population": spec.get("population"),
            "independence": spec.get("independence", "blind-single-author"),
            "blind_to_artifact_output": spec.get("blind_to_artifact_output"),
            "authored_by": spec.get("authored_by"),
            "reviewed_by": spec.get("reviewed_by"),
            "attested_on": spec.get("attested_on"),
            "authored_on": spec.get("authored_on"),
        }
        for key, name in (("corpus", "corpus.jsonl"), ("split", "split.json"), ("policy", "policy.md")):
            p = d / name
            if not p.exists():
                die(f"{rel(p)} missing — build the set first")
            entry[key] = {"path": rel(p), "sha256": sha256_file(p)}
        if stage == "capture":
            for key, name in (("capture", "capture.meta.json"), ("raw", "raw.jsonl")):
                p = d / name
                if not p.exists():
                    die(f"{rel(p)} missing — the set has not been captured yet")
                entry[key] = {"path": rel(p), "sha256": sha256_file(p)}
        sets.append(entry)

    manifest = {
        "schema": "umpire-g3-corpus/0.1",
        "stage": stage,
        "created": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
        "k": len(sets),
        "root_seed": ROOT_SEED,
        "fit_ratio": FIT_RATIO,
        "artifact": {"path": rel(ARTIFACT), "sha256": sha256_file(ARTIFACT)},
        "apply_path": {"path": rel(APPLY_PATH), "sha256": sha256_file(APPLY_PATH)},
        "apply_path_deps": [{"path": rel(p), "sha256": sha256_file(p)} for p in APPLY_DEPS],
        "evaluator": {"path": rel(EVALUATOR), "sha256": sha256_file(EVALUATOR)},
        "budget": {"per_set_cap_decisions": per_set_cap, "run_cap_decisions": cap,
                   "note": "Q4: a cap in decisions, at the measured 10.8-12.6 s per decision"},
        "sets": sets,
    }
    manifest_path = G3 / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    lines = []
    for d in set_dirs:
        for name in ("corpus.jsonl", "split.json", "policy.md", "checksums.sha256",
                     "capture.meta.json", "raw.jsonl"):
            p = d / name
            if p.exists():
                lines.append(f"{sha256_file(p)}  {rel(p)}")
    lines.append(f"{sha256_file(manifest_path)}  {rel(manifest_path)}")
    sums = G3 / "checksums.sha256"
    sums.write_text("\n".join(sorted(lines)) + "\n", encoding="utf-8")

    print(f"manifest ({stage}): {len(sets)} set(s), k={len(sets)} -> {rel(manifest_path)}")
    print(f"  corpus checksums -> {rel(sums)}  (verify: sha256sum -c {rel(sums)})")
    print(f"  pinned: artifact {rel(ARTIFACT)}, apply path {rel(APPLY_PATH)}, evaluator {rel(EVALUATOR)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G3 corpus builder (umpire-side)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build one set from its authoring.json")
    b.add_argument("--set", required=True)
    b.add_argument("--fit-ratio", type=float, default=FIT_RATIO)
    b.add_argument("--min-heldout", type=int, default=MIN_HELDOUT)
    f = sub.add_parser("finalize", help="write the corpus-level manifest")
    f.add_argument("--stage", choices=("freeze", "capture"), default="freeze")
    f.add_argument("--cap-decisions", type=int, default=RUN_CAP)
    f.add_argument("--per-set-cap-decisions", type=int, default=PER_SET_CAP)
    args = ap.parse_args(argv)

    if args.cmd == "build":
        return build(pathlib.Path(args.set).resolve(), args.fit_ratio, args.min_heldout)
    if args.cmd == "finalize":
        return finalize(args.stage, args.cap_decisions, args.per_set_cap_decisions)
    return 2


if __name__ == "__main__":
    sys.exit(main())

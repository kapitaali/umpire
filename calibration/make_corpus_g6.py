#!/usr/bin/env python3
"""G6 corpus builder — mechanical corpus assembly for the RATIFIED G6 card (umpire-side).

Implements the corpus-construction rules of `design/W9-G6-PREREG.md` (RATIFIED 2026-12-19:
Q1 Option A, Q2 6/60+15/60, Q3 minimax, Q4 run G6 now). This is offline machinery; it
creates no capture, model call or verdict unless the owner supplies authored
`authoring.json` inputs and issues the separate capture authorization.

Carries forward the G3/G5 authoring rules (A1-A4, vocabulary and row disjointness,
deterministic recorded-seed splits, A4 provenance, 60-row dedicated pilot subset),
with the ratified G6 changes:
  * 3-label vocabularies, pairwise-disjoint label names across all fit/validation/test
    candidates and from the support corpus's four labels;
  * Q1 Option A: selected screen records must carry pairwise-distinct label initials;
  * Q2 validation roster: at least two validation domains, covering at least one
    `confident` (<= 6/60 pilot rows with raw top < 0.95) and at least one `mixed`
    (>= 15/60) regime; the Q2 regime is pinned in the manifest.

WHAT THIS TOOL DOES NOT DO: it never invents corpus content. Every row's text and gold label is
authored by a human and handed in as `authoring.json`; this tool validates that file, splits it
deterministically, and writes the mechanical artefacts:

    calibration/g6/<kind>/<set_id>/corpus.jsonl
    calibration/g6/<kind>/<set_id>/split.json
    calibration/g6/<kind>/<set_id>/policy.md
    calibration/g6/<kind>/<set_id>/checksums.sha256
    calibration/g6/pilot/<set_id>/pilot.jsonl
    calibration/g6/pilot/<set_id>/screen.json
    calibration/g6/manifest.json
    calibration/g6/checksums.sha256

USAGE:
    python3 calibration/make_corpus_g6.py build --set calibration/g6/<kind>/<set_id>/authoring.json
    python3 calibration/make_corpus_g6.py finalize --stage freeze
    python3 calibration/make_corpus_g6.py finalize --stage capture
"""

import argparse
import hashlib
import json
import pathlib
import random
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G6 = ROOT / "calibration" / "g6"
SUBROOTS = ("fit", "validation", "test")
TEMPLATE = G6 / "POLICY-TEMPLATE.md"
ARTIFACT = ROOT / "calibration" / "umpire-cal-v3.json"
APPLY_PATH = ROOT / "spec" / "calibration_tools.py"
APPLY_DEPS = [ROOT / "spec" / "ledger_tools.py"]   # calibration_tools imports ledger_tools
EVALUATOR = ROOT / "spec" / "g6_eval.py"
SCREEN_TOOL = ROOT / "calibration" / "g6_screen.py"
ROSTER = G6 / "roster.json"

SUPPORT_LABELS = {"billing", "other", "sales", "technical"}
PILOT_ROWS = 60               # card 3.2: 60 dedicated pilot rows per candidate corpus
EXPECTED_LABELS = 3           # card 3.3: 3-label vocabularies
EXPECTED_K_TEST = 8           # card 3.3: K = 8 test sets
MIN_FIT = 4                   # card 3.3: >= 4 fit domains
MIN_VALIDATION = 2            # card 3.3: >= 2 validation domains (Q2)
EXPECTED_SCREEN_SCHEMA = "umpire-g6-screen/0.1"
EXPECTED_ROSTER_SCHEMA = "umpire-g6-roster/0.1"

ROOT_SEED = 20261023
FIT_RATIO = 2.0
MIN_HELDOUT = 100
PER_SET_CAP = 450             # planning default; owner sets caps before any decode
RUN_CAP = 7200                # planning default; not an authorization


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path: pathlib.Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve()))


def _norm_text(text: str) -> str:
    n = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    n = re.sub(r"\s+", " ", n).strip()
    return re.sub(r"\s*case \d+\s*$", "", n).strip()


def die(msg: str) -> None:
    raise SystemExit(f"make_corpus_g6: {msg}")


def _check_vocab(labels, where: str) -> None:
    if not isinstance(labels, list) or len(labels) != EXPECTED_LABELS:
        die(f"{where}: labels must be a list of exactly {EXPECTED_LABELS} names (G6 card 3.3)")
    if any(not isinstance(lab, str) or not lab for lab in labels):
        die(f"{where}: labels must be non-empty strings")
    if len(set(labels)) != len(labels):
        die(f"{where}: duplicate label names")
    for lab in labels:
        if lab in SUPPORT_LABELS:
            die(f"{where}: label {lab!r} collides with the support corpus vocabulary")


def _check_q1_distinct(labels, where: str) -> None:
    shared = {}
    for lab in labels:
        shared.setdefault(lab[0], []).append(lab)
    dupes = {ch: ls for ch, ls in sorted(shared.items()) if len(ls) > 1}
    if dupes:
        die(f"{where}: labels share first-character initials under Q1 Option A: {dupes}")


# ---- authoring-file validation ---------------------------------------------------------
def _mentions_label(text: str, label: str) -> bool:
    import re
    return re.search(r"(?<![A-Za-z0-9_-])" + re.escape(label) + r"(?![A-Za-z0-9_-])", text) is not None


def compose_guide(labels: list, examples: list, path: pathlib.Path) -> str:
    by_label = {lab: [] for lab in labels}
    for ex in examples:
        if not isinstance(ex, dict) or "text" not in ex or "label" not in ex:
            die(f"{path}: each guide_examples entry needs 'text' and 'label'")
        lab = ex["label"]
        if lab not in by_label:
            die(f"{path}: guide_examples has a label {lab!r} outside the vocabulary")
        text = ex["text"]
        if not isinstance(text, str) or not text or text != text.strip():
            die(f"{path}: guide_examples text is blank or padded")
        if "\n" in text or "\r" in text or not text.isascii():
            die(f"{path}: guide_examples text must be single-line ASCII")
        by_label[lab].append(text)
    missing = [lab for lab in labels if not by_label[lab]]
    if missing:
        die(f"{path}: guide_examples must cover every label; missing {missing}")
    lines = ["Read the message and choose exactly one of: " + ", ".join(labels) + ".", "Examples:"]
    for lab in labels:
        for text in by_label[lab]:
            lines.append(f"{text} -> {lab}")
    lines.append("Message: ")
    return "\n".join(lines)


def load_authoring(path: pathlib.Path) -> dict:
    spec = json.loads(path.read_text(encoding="utf-8"))
    for key in ("set_id", "labels", "rows"):
        if key not in spec:
            die(f"{path}: missing required key {key!r}")
    labels = spec["labels"]
    _check_vocab(labels, str(path))
    guide = spec.get("guide_text")
    if guide is None:
        examples = spec.get("guide_examples")
        if not examples:
            die(f"{path}: provide guide_text, or guide_examples (one per label) so the guide can be composed")
        guide = compose_guide(labels, examples, path)
    if not isinstance(guide, str) or not guide.endswith("Message: "):
        die(f"{path}: guide_text must end with 'Message: ' (the capture's state shape)")
    spec["guide_text"] = guide
    if not guide.isascii():
        die(f"{path}: guide_text must be ASCII")
    missing = [lab for lab in labels if not _mentions_label(guide, lab)]
    if missing:
        die(f"{path}: guide_text does not name the label(s) {missing} — the decision prompt must carry the "
            "set's own vocabulary")
    for key in ("authored_by", "reviewed_by", "attested_on", "authored_on"):
        val = spec.get(key)
        if not val or (isinstance(val, str) and val.strip().upper().startswith("TBD")):
            die(f"{path}: A4 field {key!r} is not filled — name the author/reviewer and the dates "
                "(A4 provenance, not attestation; the single-author ceiling stays attached)")
    flag = spec.get("blind_to_artifact_output")
    if not isinstance(flag, bool):
        die(f"{path}: A4 field 'blind_to_artifact_output' must be true or false")
    tag = spec.get("independence")
    if tag not in ("blind-single-author", "blind-second-reviewer", "external-import"):
        die(f"{path}: independence must be one of blind-single-author / blind-second-reviewer / external-import")
    if tag.startswith("blind") and not flag:
        die(f"{path}: independence {tag!r} contradicts blind_to_artifact_output=false")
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
        if "(case " in r["text"] or "(Case " in r["text"]:
            die(f"{path}: scaffold variant suffix in row {r['id']!r}; author a distinct text")
        _norm = _norm_text(r["text"])
        if _norm in texts:
            die(f"{path}: near-duplicate row text (normalised collision) at row {r['id']!r}")
        texts.add(r["text"])
        texts.add(_norm)
        if r["gold"] not in labels:
            die(f"{path}: row {r['id']!r} has gold {r['gold']!r}, not in labels")
        t = r["text"]
        if not isinstance(t, str) or not t or t != t.strip():
            die(f"{path}: row {r['id']!r} text is blank or padded")
        if "\n" in t or "\r" in t:
            die(f"{path}: row {r['id']!r} text is multiline")
        if not t.isascii():
            die(f"{path}: row {r['id']!r} text is not ASCII")
    pilot_rows = spec.get("pilot_rows")
    if not isinstance(pilot_rows, list) or len(pilot_rows) != PILOT_ROWS:
        die(f"{path}: pilot_rows must be a list of exactly {PILOT_ROWS} dedicated pilot rows "
            "(card section 3.2); pilot rows never enter the corpus")
    pids, ptexts = set(), set()
    for r in pilot_rows:
        for key in ("id", "text", "gold"):
            if key not in r:
                die(f"{path}: a pilot row is missing {key!r}")
        if r["id"] in ids or r["id"] in pids:
            die(f"{path}: duplicate or corpus-colliding pilot row id {r['id']!r}")
        if r["gold"] not in labels:
            die(f"{path}: pilot row {r['id']!r} has gold {r['gold']!r}, not in labels")
        t = r["text"]
        if not isinstance(t, str) or not t or t != t.strip() or "\n" in t or "\r" in t or not t.isascii():
            die(f"{path}: pilot row {r['id']!r} text must be non-blank single-line ASCII")
        if "(case " in t or "(Case " in t:
            die(f"{path}: scaffold variant suffix in pilot row {r['id']!r}; author a distinct text")
        _norm = _norm_text(t)
        if t in texts or _norm in texts or t in ptexts or _norm in ptexts:
            die(f"{path}: pilot row {r['id']!r} text collides with a corpus or pilot row")
        pids.add(r["id"])
        ptexts.add(t)
        ptexts.add(_norm)
    for lab in labels:
        if sum(1 for r in pilot_rows if r["gold"] == lab) < 2:
            die(f"{path}: pilot label {lab!r} needs at least 2 rows to screen")
    spec["_by_label"] = {lab: sum(1 for r in rows if r["gold"] == lab) for lab in labels}
    return spec


def split_rows(spec: dict, fit_ratio: float) -> tuple:
    """Deterministic, stratified, per-label split. fit = train, test = held-out."""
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
            "(such a set is not evaluable) — add rows")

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
        "schema": "umpire-g6-split/0.1",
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

    pilot_out = []
    for r in sorted(spec["pilot_rows"], key=lambda x: (x["gold"], x["id"])):
        pilot_out.append({
            "id": r["id"],
            "state": {"text": spec["guide_text"] + r["text"]},
            "message": r["text"],
            "labels": list(spec["labels"]),
            "gold": r["gold"],
            "split": "test",
            "set_id": spec["set_id"],
        })
    pilot_dir = G6 / "pilot" / spec["set_id"]
    pilot_dir.mkdir(parents=True, exist_ok=True)
    pilot_path = pilot_dir / "pilot.jsonl"
    pilot_path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in pilot_out),
                          encoding="utf-8")
    stale_pilot = set_dir / "pilot.jsonl"
    if stale_pilot.exists():
        stale_pilot.unlink()

    sums = set_dir / "checksums.sha256"
    lines = []
    for p in (corpus, split_path, policy_path):
        lines.append(f"{sha256_file(p)}  {rel(p)}")
    sums.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{spec['set_id']}: {counts['train']} fit rows, {counts['test']} held-out rows, "
          f"{len(pilot_out)} pilot rows, {len(spec['labels'])} labels, per-set seed {per_set_seed}")
    print(f"  wrote {rel(corpus)}, {rel(split_path)}, {rel(policy_path)}, {rel(pilot_path)}, {rel(sums)}")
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
                "## Authorship and independence\n\n{authored_by}\n\n{reviewed_by}\n\n"
                "Independence tag: `{independence}`\n\n"
                "Blind to the artifact's calibrated output: `{blind_to_artifact_output}`\n\n"
                "{attested_on}\n")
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
        independence=spec.get("independence", "(independence tag not recorded)"),
        blind_to_artifact_output=spec.get("blind_to_artifact_output", "(blind flag not recorded)"),
        counts=json.dumps(counts, sort_keys=True),
        per_label=json.dumps(per_label, sort_keys=True),
        per_set_seed=per_set_seed,
        root_seed=root_seed,
        fit_ratio=fit_ratio,
    )


# ---- finalize ---------------------------------------------------------------------------
def _collect_entries(subroot_name: str, stage: str, label_seen: dict, row_seen: dict,
                     selected_ids: list):
    base = G6 / subroot_name
    entries = []
    dirs = []
    all_ids = set()
    if not base.exists():
        return entries, dirs, all_ids
    set_dirs = sorted(p for p in base.iterdir() if p.is_dir() and (p / "authoring.json").exists())
    for d in set_dirs:
        spec = json.loads((d / "authoring.json").read_text(encoding="utf-8"))
        _check_vocab(spec.get("labels"), str(d / "authoring.json"))
        all_ids.add(spec["set_id"])
        entry = {
            "id": spec["set_id"],
            "role": subroot_name,
            "labels": spec["labels"],
            "population": spec.get("population"),
            "independence": spec.get("independence", "blind-single-author"),
            "blind_to_artifact_output": spec.get("blind_to_artifact_output"),
            "authored_by": spec.get("authored_by"),
            "reviewed_by": spec.get("reviewed_by"),
            "attested_on": spec.get("attested_on"),
            "authored_on": spec.get("authored_on"),
        }
        for key in ("authored_by", "reviewed_by", "attested_on", "authored_on"):
            val = entry.get(key)
            if not val or (isinstance(val, str) and val.strip().upper().startswith("TBD")):
                print(f"NOTE: {rel(d / 'authoring.json')}: A4 field {key!r} is not filled — the manifest "
                      "carries it as it stands. The build step refuses such a set; a set assembled by "
                      "hand is warned about here, not blocked.")
        if entry.get("blind_to_artifact_output") is not None \
                and not isinstance(entry["blind_to_artifact_output"], bool):
            print(f"NOTE: {rel(d / 'authoring.json')}: blind_to_artifact_output is not a boolean — "
                  "the manifest carries it as it stands.")
        if str(entry.get("independence", "")).startswith("blind") \
                and entry.get("blind_to_artifact_output") is False:
            print(f"NOTE: {rel(d / 'authoring.json')}: independence {entry.get('independence')!r} "
                  "contradicts blind_to_artifact_output=false — the build step refuses this; a set "
                  "assembled by hand is warned about here, not blocked.")
        for lab in entry["labels"]:
            if lab in label_seen:
                die(f"label disjointness: {lab!r} appears in both {label_seen[lab]} and "
                    f"{entry['id']} ({subroot_name}) — test/fit/validation vocabularies must be disjoint")
            label_seen[lab] = f"{entry['id']} ({subroot_name})"
        row_sets = [("corpus", spec.get("rows", [])), ("pilot", spec.get("pilot_rows", []))]
        for which, rows in row_sets:
            for row in rows:
                n = _norm_text(row.get("text", ""))
                if n and n in row_seen:
                    die(f"row disjointness: normalized text collides between {row_seen[n]} and "
                        f"{entry['id']} ({subroot_name}, {which}) row {row.get('id')!r} — "
                        "corpora must be row-disjoint")
                if n:
                    row_seen[n] = f"{entry['id']} ({subroot_name}, {which})"
        if spec["set_id"] not in selected_ids:
            continue
        # Q1 Option A applies to the selected roster. A shared-initial candidate is
        # authored and piloted like any other, then screened out and recorded under
        # `dropped` by calibration/g6_roster.py; it must never enter the frozen roster.
        _check_q1_distinct(entry["labels"], f"{rel(d / 'authoring.json')} (selected, Q1 Option A)")
        dirs.append(d)
        for key, name in (("corpus", "corpus.jsonl"), ("split", "split.json"), ("policy", "policy.md")):
            pp = d / name
            if not pp.exists():
                die(f"{rel(pp)} missing — build the set first")
            entry[key] = {"path": rel(pp), "sha256": sha256_file(pp)}
        pilot_dir = G6 / "pilot" / entry["id"]
        for key, name in (("pilot", "pilot.jsonl"), ("pilot_capture", "pilot.raw.jsonl"),
                          ("pilot_meta", "pilot.meta.json"), ("screen", "screen.json")):
            pp = pilot_dir / name
            if not pp.exists():
                die(f"{rel(pp)} missing — G6 requires an eligible pilot screen before the freeze "
                    "(card sections 3.2 and 3.4)")
            entry[key] = {"path": rel(pp), "sha256": sha256_file(pp)}
        screen = json.loads((pilot_dir / "screen.json").read_text(encoding="utf-8"))
        if screen.get("schema") != EXPECTED_SCREEN_SCHEMA or screen.get("role") != subroot_name \
                or screen.get("set_id") != entry["id"]:
            die(f"{rel(pilot_dir / 'screen.json')}: screen record does not match "
                f"{entry['id']} ({subroot_name})")
        if screen.get("eligible") is not True:
            die(f"{rel(pilot_dir / 'screen.json')}: set {entry['id']} is not screen-eligible "
                f"({screen.get('reason')}) — it cannot enter the roster")
        q1 = screen.get("q1")
        if not isinstance(q1, dict) or q1.get("distinct") is not True \
                or q1.get("labels") != list(entry["labels"]) \
                or q1.get("initials") != [lab[0] for lab in entry["labels"]]:
            die(f"{rel(pilot_dir / 'screen.json')}: set {entry['id']} screen Q1 fields do not "
                "match the manifest labels (card 3.2 Q1 Option A)")
        if subroot_name == "validation":
            q2 = screen.get("q2")
            if not isinstance(q2, dict) or q2.get("tag") not in ("confident", "mixed", "unclassified"):
                die(f"{rel(pilot_dir / 'screen.json')}: validation set {entry['id']} has no valid "
                    "Q2 regime tag (card 3.2 Q2)")
            if q2.get("pilot_n") != PILOT_ROWS:
                die(f"{rel(pilot_dir / 'screen.json')}: validation Q2 pilot_n is not {PILOT_ROWS}")
            entry["q2_regime"] = q2["tag"]
        elif screen.get("q2") is not None:
            die(f"{rel(pilot_dir / 'screen.json')}: non-validation set {entry['id']} carries Q2 fields")
        for key, pinned in (("pilot_corpus", "pilot"), ("pilot_capture", "pilot_capture"),
                            ("capture_meta", "pilot_meta")):
            if (screen.get(key) or {}).get("sha256") != entry[pinned]["sha256"]:
                die(f"{rel(pilot_dir / 'screen.json')}: screen {key} hash does not match "
                    f"{entry[pinned]['path']}")
        if stage == "capture":
            for key, name in (("capture", "capture.meta.json"), ("raw", "raw.jsonl")):
                pp = d / name
                if not pp.exists():
                    die(f"{rel(pp)} missing — the set has not been captured yet")
                entry[key] = {"path": rel(pp), "sha256": sha256_file(pp)}
        entries.append(entry)
    return entries, dirs, all_ids


def finalize(stage: str, cap: int, per_set_cap: int) -> int:
    if not G6.exists():
        die("calibration/g6/ does not exist")
    for label, p in (("artifact of record", ARTIFACT), ("apply-path module", APPLY_PATH),
                     ("evaluator", EVALUATOR), ("screen tool", SCREEN_TOOL),
                     ("roster", ROSTER)):
        if not p.exists():
            die(f"{label} missing: {rel(p)} (G6 card gates before freeze)")
    roster = json.loads(ROSTER.read_text(encoding="utf-8"))
    if roster.get("schema") != EXPECTED_ROSTER_SCHEMA:
        die(f"{rel(ROSTER)}: schema must be {EXPECTED_ROSTER_SCHEMA!r}")
    selected = {sub: list(roster.get(sub, [])) for sub in SUBROOTS}
    if not isinstance(roster.get("selection_rule"), str) or not roster["selection_rule"].strip():
        die(f"{rel(ROSTER)}: 'selection_rule' must be a non-empty frozen rule (card 3.2)")
    for sub in SUBROOTS:
        if len(set(selected[sub])) != len(selected[sub]):
            die(f"{rel(ROSTER)}: duplicate ids in the '{sub}' selection")
    if len(selected["test"]) != EXPECTED_K_TEST:
        die(f"roster has {len(selected['test'])} test set(s); G6 requires K={EXPECTED_K_TEST}")
    if len(selected["fit"]) < MIN_FIT:
        die(f"roster has {len(selected['fit'])} fit domain(s); G6 requires >= {MIN_FIT}")
    if len(selected["validation"]) < MIN_VALIDATION:
        die(f"roster has {len(selected['validation'])} validation domain(s); G6 requires >= {MIN_VALIDATION}")
    if not isinstance(roster.get("dropped"), list) or not roster["dropped"]:
        die(f"{rel(ROSTER)}: 'dropped' must list screened-out candidates with stats/reason "
            "(card 3.2: never silently omitted)")

    sections = {}
    all_dirs = []
    label_seen: dict = {}
    row_seen: dict = {}
    for sub in SUBROOTS:
        entries, dirs, all_ids = _collect_entries(sub, stage, label_seen, row_seen, selected[sub])
        missing = [sid for sid in selected[sub] if sid not in all_ids]
        if missing:
            die(f"roster names {sub} set(s) with no authoring.json: {missing}")
        sections[sub] = sorted(entries, key=lambda e: e["id"])
        all_dirs += dirs
    tags = {e["id"]: e["q2_regime"] for e in sections["validation"]}
    if "confident" not in tags.values() or "mixed" not in tags.values():
        die("Q2 validation roster must cover confident (<= 6/60 low) and mixed (>= 15/60 low) "
            f"regimes; got {tags}")
    dropped_ids = []
    for drop in roster["dropped"]:
        if not isinstance(drop, dict):
            die(f"{rel(ROSTER)}: each dropped candidate must be an object with id, role, reason, stats")
        if drop.get("role") not in SUBROOTS:
            die(f"{rel(ROSTER)}: dropped candidate {drop.get('id')!r} has role {drop.get('role')!r}")
        if not drop.get("id") or not drop.get("reason"):
            die(f"{rel(ROSTER)}: dropped candidate needs a non-empty id and reason")
        stats = drop.get("stats")
        if not isinstance(stats, dict) or "accuracy" not in stats or "raw_brier" not in stats:
            die(f"{rel(ROSTER)}: dropped candidate {drop.get('id')!r} must carry "
                "stats.accuracy and stats.raw_brier (card 3.2: stats and reason recorded)")
        dropped_ids.append((drop["role"], drop["id"]))
    selected_pairs = {(sub, sid) for sub in SUBROOTS for sid in selected[sub]}
    for role, did in dropped_ids:
        if (role, did) in selected_pairs:
            die(f"roster lists {role}/{did} as both selected and dropped")

    manifest = {
        "schema": "umpire-g6-corpus/0.1",
        "stage": stage,
        "k": len(sections["test"]),
        "k_fit": len(sections["fit"]),
        "k_validation": len(sections["validation"]),
        "root_seed": ROOT_SEED,
        "fit_ratio": FIT_RATIO,
        "artifact": {"path": rel(ARTIFACT), "sha256": sha256_file(ARTIFACT)},
        "apply_path": {"path": rel(APPLY_PATH), "sha256": sha256_file(APPLY_PATH)},
        "apply_path_deps": [{"path": rel(p), "sha256": sha256_file(p)} for p in APPLY_DEPS],
        "evaluator": {"path": rel(EVALUATOR), "sha256": sha256_file(EVALUATOR)},
        "screen_tool": {"path": rel(SCREEN_TOOL), "sha256": sha256_file(SCREEN_TOOL)},
        "roster": {"path": rel(ROSTER), "sha256": sha256_file(ROSTER)},
        "validation_regimes": dict(sorted(tags.items())),
        "budget": {"per_set_cap_decisions": per_set_cap, "run_cap_decisions": cap,
                   "note": "G6 capture gate: caps in decisions counting pilots + corpora; "
                           "owner-authorized before first decode"},
        "fit": sections["fit"],
        "validation": sections["validation"],
        "test": sections["test"],
    }
    manifest_path = G6 / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    lines = []
    pilot_dirs = [G6 / "pilot" / d.name for d in all_dirs]
    for d in all_dirs:
        for name in ("corpus.jsonl", "split.json", "policy.md", "checksums.sha256",
                     "capture.meta.json", "raw.jsonl"):
            pp = d / name
            if pp.exists():
                lines.append(f"{sha256_file(pp)}  {rel(pp)}")
    for d in pilot_dirs:
        for name in ("pilot.jsonl", "pilot.raw.jsonl", "pilot.meta.json", "screen.json"):
            pp = d / name
            if pp.exists():
                lines.append(f"{sha256_file(pp)}  {rel(pp)}")
    lines.append(f"{sha256_file(manifest_path)}  {rel(manifest_path)}")
    lines.append(f"{sha256_file(ROSTER)}  {rel(ROSTER)}")
    sums = G6 / "checksums.sha256"
    sums.write_text("\n".join(sorted(lines)) + "\n", encoding="utf-8")

    print(f"manifest ({stage}): fit={len(sections['fit'])} validation={len(sections['validation'])} "
          f"test={len(sections['test'])} -> {rel(manifest_path)}")
    print(f"  corpus checksums -> {rel(sums)}  (verify: sha256sum -c {rel(sums)})")
    print(f"  pinned: artifact {rel(ARTIFACT)}, apply path {rel(APPLY_PATH)}, "
          f"evaluator {rel(EVALUATOR)}, screen tool {rel(SCREEN_TOOL)}, roster {rel(ROSTER)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G6 corpus builder (RATIFIED, umpire-side)")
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
    sys.exit(main(sys.argv[1:]))

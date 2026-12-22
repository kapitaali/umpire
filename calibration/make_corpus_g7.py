#!/usr/bin/env python3
"""G7 corpus builder — mechanical corpus assembly for the RATIFIED G7 card (umpire-side).

Implements the corpus-construction rules of `design/W9-G7-PREREG.md` (RATIFIED
2026-12-22: Q1-Q5). This is offline machinery; it creates no capture, model call or
verdict unless the owner supplies authored `authoring.json` inputs and issues the separate
capture authorization.

G7-specific rules implemented here:
  * 3-label vocabularies, pairwise-disjoint label names across all candidate pools and
    from the support corpus's four labels; Q1 Option A distinct initials on selected sets;
  * exact corpus sizes: fit 432 (all fit), validation 432 = 288 fit + 144 held-out (2:1),
    test 864 = 288 fit + 576 held-out (1:2); stratified deterministic per-label splits;
  * each candidate has 60 dedicated pilot rows, disjoint from its corpus rows;
  * deterministic 36-row check subset for validation/test sets: from the 288-row fit
    partition and each label, sort rows by `id`, take the 12 indices
    `floor(i * n_label / 12)` for `i = 0..11`; frozen in `check.json` at build time;
  * normalized row text unique across all G7 corpus and pilot rows;
  * stratified roster checks: 6 fit domains (2 easy / 2 mid / 2 hard_mixed), 3 validation
    domains (easy / confident_mid / mixed), 10 test sets.

WHAT THIS TOOL DOES NOT DO: it never invents corpus content. Every row's text and gold
label is handed in as `authoring.json`; this tool validates that file, splits it
deterministically, writes the mechanical artefacts and pins hashes.

USAGE:
    python3 calibration/make_corpus_g7.py build --set calibration/g7/<kind>/<set_id>/authoring.json
    python3 calibration/make_corpus_g7.py finalize --stage freeze
    python3 calibration/make_corpus_g7.py finalize --stage capture
"""

import argparse
import hashlib
import json
import pathlib
import random
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G7 = ROOT / "calibration" / "g7"
SUBROOTS = ("fit", "validation", "test")
ARTIFACT = ROOT / "calibration" / "umpire-cal-v3.json"
APPLY_PATH = ROOT / "spec" / "calibration_tools.py"
APPLY_DEPS = [ROOT / "spec" / "ledger_tools.py"]
EVALUATOR = ROOT / "spec" / "g7_eval.py"
SCREEN_TOOL = ROOT / "calibration" / "g7_screen.py"
ROSTER = G7 / "roster.json"

SUPPORT_LABELS = {"billing", "other", "sales", "technical"}
PILOT_ROWS = 60
EXPECTED_LABELS = 3
EXPECTED_K_TEST = 10
EXPECTED_K_FIT = 6
EXPECTED_K_VALIDATION = 3
FIT_STRATA = {"easy": 2, "mid": 2, "hard_mixed": 2}
VALIDATION_REGIMES = ("easy", "confident_mid", "mixed")
EXPECTED_ROWS = {"fit": 432, "validation": 432, "test": 864}
ROWS_PER_LABEL = {"fit": 144, "validation": 144, "test": 288}
EXPECTED_TRAIN = {"fit": 432, "validation": 288, "test": 288}
EXPECTED_TEST = {"fit": 0, "validation": 144, "test": 576}
FIT_RATIO = {"fit": None, "validation": 2.0, "test": 0.5}  # train / held-out
SPLIT_RATIO = {"fit": "all-fit", "validation": "2:1 fit:held-out", "test": "1:2 fit:held-out"}
CHECK_PER_LABEL = 12
CHECK_ROWS = 36
EXPECTED_SCREEN_SCHEMA = "umpire-g7-screen/0.1"
EXPECTED_ROSTER_SCHEMA = "umpire-g7-roster/0.1"
ROOT_SEED = 20261222
PER_CORPUS_CAP = 864          # planning default; owner sets caps before any decode
CORPUS_CAP = 12528            # planning default; not an authorization


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path: pathlib.Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve()))


def _sha_hex(value: str) -> str:
    return (value or "").removeprefix("sha256:")


def _norm_text(text: str) -> str:
    n = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    n = re.sub(r"\s+", " ", n).strip()
    return re.sub(r"\s*case \d+\s*$", "", n).strip()


def die(msg: str) -> None:
    raise SystemExit(f"make_corpus_g7: {msg}")


def _check_vocab(labels, where: str) -> None:
    if not isinstance(labels, list) or len(labels) != EXPECTED_LABELS:
        die(f"{where}: labels must be a list of exactly {EXPECTED_LABELS} names (G7 card 4.2)")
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


def load_authoring(path: pathlib.Path, section: str = None) -> dict:
    if section is None:
        section = path.parent.parent.name
    if section not in SUBROOTS:
        die(f"{path}: cannot infer G7 role from {section!r}")
    spec = json.loads(path.read_text(encoding="utf-8"))
    for key in ("set_id", "labels", "rows"):
        if key not in spec:
            die(f"{path}: missing required key {key!r}")
    if spec["set_id"] != path.parent.name:
        die(f"{path}: set_id {spec['set_id']!r} does not match directory {path.parent.name!r}")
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
    if not isinstance(rows, list) or len(rows) != EXPECTED_ROWS[section]:
        die(f"{path}: {section} requires exactly {EXPECTED_ROWS[section]} corpus rows "
            f"(G7 card 4.2); got {len(rows) if isinstance(rows, list) else type(rows).__name__}")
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
    per_label = {lab: sum(1 for r in rows if r["gold"] == lab) for lab in labels}
    for lab in labels:
        if per_label[lab] != ROWS_PER_LABEL[section]:
            die(f"{path}: {section} label {lab!r} has {per_label[lab]} corpus rows, "
                f"expected {ROWS_PER_LABEL[section]} (G7 card 4.2)")
    pilot_rows = spec.get("pilot_rows")
    if not isinstance(pilot_rows, list) or len(pilot_rows) != PILOT_ROWS:
        die(f"{path}: pilot_rows must be a list of exactly {PILOT_ROWS} dedicated pilot rows "
            "(card 4.1); pilot rows never enter the corpus")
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
    spec["_section"] = section
    spec["_by_label"] = per_label
    return spec


def split_rows(spec: dict, section: str) -> tuple:
    """Deterministic, stratified, per-label split for G7's exact role sizes."""
    index = int(spec.get("set_index", 0))
    root_seed = int(spec.get("root_seed", ROOT_SEED))
    per_set_seed = root_seed + index
    fit_ratio = FIT_RATIO[section]
    rng = random.Random(per_set_seed)
    assignment, counts = {}, {"train": 0, "test": 0}
    per_label = {}
    for lab in spec["labels"]:
        items = [r for r in spec["rows"] if r["gold"] == lab]
        rng.shuffle(items)
        if fit_ratio is None:
            heldout = 0
        else:
            heldout = int(len(items) // (1.0 + fit_ratio))
        if heldout < 1 and EXPECTED_TEST[section] > 0:
            die(f"label {lab!r}: {len(items)} rows cannot fill a held-out part at ratio {fit_ratio}")
        for i, r in enumerate(items):
            assignment[r["id"]] = "test" if i < heldout else "train"
        per_label[lab] = {"train": len(items) - heldout, "test": heldout}
        counts["train"] += len(items) - heldout
        counts["test"] += heldout
    if counts["train"] != EXPECTED_TRAIN[section] or counts["test"] != EXPECTED_TEST[section]:
        die(f"{spec['set_id']}: split produced {counts}, expected "
            f"train={EXPECTED_TRAIN[section]} test={EXPECTED_TEST[section]}")
    return assignment, counts, per_label, per_set_seed, root_seed, fit_ratio


def build_check_subset(corpus_rows: list, labels: list, set_id: str) -> dict:
    """Frozen deterministic 36-row check subset inside the fit partition."""
    fit_rows = [r for r in corpus_rows if r["split"] == "train"]
    per_label_ids = {}
    all_ids = []
    for lab in labels:
        rows = sorted((r for r in fit_rows if r["gold"] == lab), key=lambda r: r["id"])
        n = len(rows)
        if n < CHECK_PER_LABEL:
            die(f"{set_id}: label {lab!r} has only {n} fit rows for the 36-row check subset")
        idxs = [(i * n) // CHECK_PER_LABEL for i in range(CHECK_PER_LABEL)]
        if len(set(idxs)) != CHECK_PER_LABEL:
            die(f"{set_id}: label {lab!r} check indices collide ({idxs})")
        ids = [rows[j]["id"] for j in idxs]
        per_label_ids[lab] = ids
        all_ids.extend(ids)
    return {
        "schema": "umpire-g7-check/0.1",
        "set_id": set_id,
        "n": len(all_ids),
        "per_label": CHECK_PER_LABEL,
        "labels": list(labels),
        "indices_rule": ("from the 288-row fit partition and each label, sort fit rows by id, "
                         "take floor(i * n_label / 12) for i = 0..11"),
        "per_label_row_ids": per_label_ids,
        "row_ids": sorted(all_ids),
    }


# ---- build ------------------------------------------------------------------------------
def build(set_path: pathlib.Path) -> int:
    section = set_path.parent.parent.name
    spec = load_authoring(set_path, section)
    set_dir = set_path.parent
    set_dir.mkdir(parents=True, exist_ok=True)
    assignment, counts, per_label, per_set_seed, root_seed, fit_ratio = split_rows(spec, section)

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
        "schema": "umpire-g7-split/0.1",
        "set_id": spec["set_id"],
        "role": section,
        "root_seed": root_seed,
        "per_set_seed": per_set_seed,
        "fit_ratio": fit_ratio,
        "split_ratio": SPLIT_RATIO[section],
        "counts": counts,
        "per_label": per_label,
        "assignment": assignment,
    }
    split_path = set_dir / "split.json"
    split_path.write_text(json.dumps(split_meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    policy = render_policy(spec, section, counts, per_label, per_set_seed, root_seed, fit_ratio)
    policy_path = set_dir / "policy.md"
    policy_path.write_text(policy, encoding="utf-8")

    check_path = set_dir / "check.json"
    if section in ("validation", "test"):
        check = build_check_subset(rows_out, spec["labels"], spec["set_id"])
        check_path.write_text(json.dumps(check, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    elif check_path.exists():
        check_path.unlink()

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
    pilot_dir = G7 / "pilot" / spec["set_id"]
    pilot_dir.mkdir(parents=True, exist_ok=True)
    pilot_path = pilot_dir / "pilot.jsonl"
    pilot_path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in pilot_out),
                          encoding="utf-8")
    stale_pilot = set_dir / "pilot.jsonl"
    if stale_pilot.exists():
        stale_pilot.unlink()

    sums = set_dir / "checksums.sha256"
    files = [corpus, split_path, policy_path]
    if section in ("validation", "test"):
        files.append(check_path)
    lines = [f"{sha256_file(p)}  {rel(p)}" for p in files]
    sums.write_text("\n".join(lines) + "\n", encoding="utf-8")

    check_note = f" 36-row check subset -> {rel(check_path)}" if section in ("validation", "test") else ""
    print(f"{spec['set_id']} ({section}): {counts['train']} fit rows, {counts['test']} held-out rows, "
          f"{len(pilot_out)} pilot rows, {len(spec['labels'])} labels, per-set seed {per_set_seed}")
    print(f"  wrote {rel(corpus)}, {rel(split_path)}, {rel(policy_path)}, {rel(pilot_path)}, {rel(sums)}{check_note}")
    return 0


def render_policy(spec: dict, section: str, counts: dict, per_label: dict, per_set_seed: int,
                  root_seed: int, fit_ratio) -> str:
    limitations = "\n".join(f"- {x}" for x in spec.get("known_limitations", [])) or "- (none recorded)"
    check_line = ("- Check subset: 36 rows (12 per label) from the fit partition, frozen in check.json"
                  if section in ("validation", "test") else "- Check subset: none (fit domain)")
    return (
        f"# Set policy — {spec['set_id']} ({section})\n\n"
        "## Label vocabulary\n\n"
        + ", ".join(f"`{lab}`" for lab in spec["labels"]) + "\n\n"
        "## Gold-label policy\n\n"
        + spec.get("policy_text", "(no policy text supplied — add one before the freeze)") + "\n\n"
        "## Population and limitations\n\n"
        + spec.get("population_note", "(population not recorded)") + "\n\n"
        + limitations + "\n\n"
        "## Authorship and independence\n\n"
        + spec.get("authored_by", "(author not recorded)") + "\n\n"
        + spec.get("reviewed_by", "(reviewer not recorded)") + "\n\n"
        + f"Independence tag: `{spec.get('independence', '(not recorded)')}`\n\n"
        + f"Blind to the artifact's calibrated output: `{spec.get('blind_to_artifact_output')}`\n\n"
        + spec.get("attested_on", "(attestation date not recorded)") + "\n\n"
        "## Split and check subset\n\n"
        + f"- Role: `{section}`\n"
        + f"- Split ratio: {SPLIT_RATIO[section]}\n"
        + f"- Counts: `{json.dumps(counts, sort_keys=True)}`\n"
        + f"- Per label: `{json.dumps(per_label, sort_keys=True)}`\n"
        + f"- Per-set seed: `{per_set_seed}` (root seed `{root_seed}`)\n"
        + check_line + "\n"
    )


# ---- finalize ---------------------------------------------------------------------------
def _check_capture_meta(set_dir: pathlib.Path, entry: dict) -> None:
    meta_path = set_dir / "capture.meta.json"
    if not meta_path.exists():
        die(f"{rel(meta_path)} missing — the set has not been captured yet")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if (meta.get("capture") or {}).get("complete") is not True:
        die(f"{rel(meta_path)}: capture is not complete")
    got_corpus = _sha_hex((meta.get("corpus") or {}).get("sha256", ""))
    if got_corpus != entry["corpus"]["sha256"]:
        die(f"{rel(meta_path)}: capture meta corpus hash does not match {entry['corpus']['path']}")
    raw_path = set_dir / "raw.jsonl"
    if not raw_path.exists():
        die(f"{rel(raw_path)} missing — the set has not been captured yet")
    got_raw = _sha_hex((meta.get("hashes") or {}).get("raw_sha256", ""))
    if got_raw != sha256_file(raw_path):
        die(f"{rel(meta_path)}: capture meta raw hash does not match {rel(raw_path)}")


def _collect_entries(section: str, stage: str, label_seen: dict, row_seen: dict,
                     selected_ids: list, roster: dict):
    base = G7 / section
    entries = []
    dirs = []
    all_ids = set()
    candidates = []
    if not base.exists():
        return entries, dirs, all_ids, candidates
    set_dirs = sorted(p for p in base.iterdir() if p.is_dir() and (p / "authoring.json").exists())
    for d in set_dirs:
        spec = json.loads((d / "authoring.json").read_text(encoding="utf-8"))
        _check_vocab(spec.get("labels"), str(d / "authoring.json"))
        sid = spec.get("set_id")
        if sid != d.name:
            die(f"{rel(d / 'authoring.json')}: set_id {sid!r} does not match directory {d.name!r}")
        all_ids.add(sid)
        candidates.append(sid)
        entry = {
            "id": sid,
            "role": section,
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
                    f"{entry['id']} ({section}) — G7 vocabularies must be disjoint")
            label_seen[lab] = f"{entry['id']} ({section})"
        row_sets = [("corpus", spec.get("rows", [])), ("pilot", spec.get("pilot_rows", []))]
        for which, rows in row_sets:
            for row in rows:
                n = _norm_text(row.get("text", ""))
                if n and n in row_seen:
                    die(f"row disjointness: normalized text collides between {row_seen[n]} and "
                        f"{entry['id']} ({section}, {which}) row {row.get('id')!r} — "
                        "G7 corpora and pilots must be row-disjoint")
                if n:
                    row_seen[n] = f"{entry['id']} ({section}, {which})"
        if sid not in selected_ids:
            continue
        _check_q1_distinct(entry["labels"], f"{rel(d / 'authoring.json')} (selected, Q1 Option A)")
        dirs.append(d)
        for key, name in (("corpus", "corpus.jsonl"), ("split", "split.json"), ("policy", "policy.md")):
            pp = d / name
            if not pp.exists():
                die(f"{rel(pp)} missing — build the set first")
            entry[key] = {"path": rel(pp), "sha256": sha256_file(pp)}
        check_path = d / "check.json"
        if section in ("validation", "test"):
            if not check_path.exists():
                die(f"{rel(check_path)} missing — G7 validation/test sets require a frozen "
                    "36-row check subset")
            entry["check"] = {"path": rel(check_path), "sha256": sha256_file(check_path)}
        elif check_path.exists():
            die(f"{rel(check_path)}: fit domains must not carry a check subset")
        pilot_dir = G7 / "pilot" / entry["id"]
        for key, name in (("pilot", "pilot.jsonl"), ("pilot_capture", "pilot.raw.jsonl"),
                          ("pilot_meta", "pilot.meta.json"), ("screen", "screen.json")):
            pp = pilot_dir / name
            if not pp.exists():
                die(f"{rel(pp)} missing — G7 requires an eligible pilot screen before the freeze "
                    "(card sections 4.1 and 4.3)")
            entry[key] = {"path": rel(pp), "sha256": sha256_file(pp)}
        screen = json.loads((pilot_dir / "screen.json").read_text(encoding="utf-8"))
        if screen.get("schema") != EXPECTED_SCREEN_SCHEMA or screen.get("role") != section \
                or screen.get("set_id") != entry["id"]:
            die(f"{rel(pilot_dir / 'screen.json')}: screen record does not match "
                f"{entry['id']} ({section})")
        if screen.get("eligible") is not True:
            die(f"{rel(pilot_dir / 'screen.json')}: set {entry['id']} is not screen-eligible "
                f"({screen.get('reason')}) — it cannot enter the roster")
        q1 = screen.get("q1")
        if not isinstance(q1, dict) or q1.get("distinct") is not True \
                or q1.get("labels") != list(entry["labels"]) \
                or q1.get("initials") != [lab[0] for lab in entry["labels"]]:
            die(f"{rel(pilot_dir / 'screen.json')}: set {entry['id']} screen Q1 fields do not "
                "match the manifest labels (card 4.1 Q1 Option A)")
        over = screen.get("overconfidence")
        if not isinstance(over, dict) or over.get("tag") not in ("overconfident", "not_overconfident"):
            die(f"{rel(pilot_dir / 'screen.json')}: set {entry['id']} is missing its descriptive "
                "overconfidence tag")

        fit_obj = screen.get("fit_stratum")
        val_obj = screen.get("validation_regime")
        if section == "fit":
            if val_obj is not None:
                die(f"{rel(pilot_dir / 'screen.json')}: fit set {entry['id']} carries validation fields")
            if not isinstance(fit_obj, dict) or fit_obj.get("stratum") not in FIT_STRATA:
                die(f"{rel(pilot_dir / 'screen.json')}: fit set {entry['id']} has no valid fit_stratum")
            if fit_obj.get("pilot_n") != PILOT_ROWS:
                die(f"{rel(pilot_dir / 'screen.json')}: fit set {entry['id']} fit_stratum pilot_n is not {PILOT_ROWS}")
            expected_stratum = (roster.get("fit_strata") or {}).get(entry["id"])
            if fit_obj["stratum"] != expected_stratum:
                die(f"{rel(pilot_dir / 'screen.json')}: fit set {entry['id']} stratum "
                    f"{fit_obj['stratum']!r} does not match roster {expected_stratum!r}")
            entry["fit_stratum"] = fit_obj["stratum"]
        elif section == "validation":
            if fit_obj is not None:
                die(f"{rel(pilot_dir / 'screen.json')}: validation set {entry['id']} carries fit fields")
            if not isinstance(val_obj, dict) or val_obj.get("regime") not in VALIDATION_REGIMES:
                die(f"{rel(pilot_dir / 'screen.json')}: validation set {entry['id']} has no valid "
                    "validation_regime")
            if val_obj.get("pilot_n") != PILOT_ROWS:
                die(f"{rel(pilot_dir / 'screen.json')}: validation set {entry['id']} validation_regime "
                    f"pilot_n is not {PILOT_ROWS}")
            expected_regime = (roster.get("validation_regimes") or {}).get(entry["id"])
            if val_obj["regime"] != expected_regime:
                die(f"{rel(pilot_dir / 'screen.json')}: validation set {entry['id']} regime "
                    f"{val_obj['regime']!r} does not match roster {expected_regime!r}")
            entry["validation_regime"] = val_obj["regime"]
        else:
            if fit_obj is not None or val_obj is not None:
                die(f"{rel(pilot_dir / 'screen.json')}: test set {entry['id']} carries fit/validation fields")

        for key, pinned in (("pilot_corpus", "pilot"), ("pilot_capture", "pilot_capture"),
                            ("capture_meta", "pilot_meta")):
            if (screen.get(key) or {}).get("sha256") != entry[pinned]["sha256"]:
                die(f"{rel(pilot_dir / 'screen.json')}: screen {key} hash does not match "
                    f"{entry[pinned]['path']}")
        if stage == "capture":
            _check_capture_meta(d, entry)
            entry["capture"] = {"path": rel(d / "capture.meta.json"),
                                "sha256": sha256_file(d / "capture.meta.json")}
            entry["raw"] = {"path": rel(d / "raw.jsonl"), "sha256": sha256_file(d / "raw.jsonl")}
        entries.append(entry)
    return entries, dirs, all_ids, candidates


def finalize(stage: str, cap: int, per_corpus_cap: int) -> int:
    if not G7.exists():
        die("calibration/g7/ does not exist")
    for label, p in (("artifact of record", ARTIFACT), ("apply-path module", APPLY_PATH),
                     ("evaluator", EVALUATOR), ("screen tool", SCREEN_TOOL),
                     ("roster", ROSTER)):
        if not p.exists():
            die(f"{label} missing: {rel(p)} (G7 card gates before freeze)")
    for dep in APPLY_DEPS:
        if not dep.exists():
            die(f"apply-path dependency missing: {rel(dep)}")
    roster = json.loads(ROSTER.read_text(encoding="utf-8"))
    if roster.get("schema") != EXPECTED_ROSTER_SCHEMA:
        die(f"{rel(ROSTER)}: schema must be {EXPECTED_ROSTER_SCHEMA!r}")
    selected = {sub: list(roster.get(sub, [])) for sub in SUBROOTS}
    if not isinstance(roster.get("selection_rule"), str) or not roster["selection_rule"].strip():
        die(f"{rel(ROSTER)}: 'selection_rule' must be a non-empty frozen rule (card 4.1/5)")
    for sub in SUBROOTS:
        if len(set(selected[sub])) != len(selected[sub]):
            die(f"{rel(ROSTER)}: duplicate ids in the '{sub}' selection")
    if len(selected["test"]) != EXPECTED_K_TEST:
        die(f"roster has {len(selected['test'])} test set(s); G7 requires K={EXPECTED_K_TEST}")
    if len(selected["fit"]) != EXPECTED_K_FIT:
        die(f"roster has {len(selected['fit'])} fit domain(s); G7 requires {EXPECTED_K_FIT}")
    if len(selected["validation"]) != EXPECTED_K_VALIDATION:
        die(f"roster has {len(selected['validation'])} validation domain(s); G7 requires "
            f"{EXPECTED_K_VALIDATION}")
    fit_strata = roster.get("fit_strata")
    if not isinstance(fit_strata, dict) or set(fit_strata) != set(selected["fit"]):
        die(f"{rel(ROSTER)}: fit_strata must map every selected fit id to its stratum")
    for stratum, count in FIT_STRATA.items():
        got = sorted(sid for sid, tag in fit_strata.items() if tag == stratum)
        if len(got) != count:
            die(f"{rel(ROSTER)}: fit stratum {stratum!r} has {len(got)} selected, need {count}")
    val_regimes = roster.get("validation_regimes")
    if not isinstance(val_regimes, dict) or set(val_regimes) != set(selected["validation"]):
        die(f"{rel(ROSTER)}: validation_regimes must map every selected validation id to its regime")
    if sorted(val_regimes.values()) != sorted(VALIDATION_REGIMES):
        die(f"{rel(ROSTER)}: validation roster must cover exactly one each of "
            f"{list(VALIDATION_REGIMES)}; got {val_regimes}")
    if not isinstance(roster.get("dropped"), list) or not roster["dropped"]:
        die(f"{rel(ROSTER)}: 'dropped' must list screened-out candidates with stats/reason "
            "(card 5.1-5.2: never silently omitted)")

    sections = {}
    all_dirs = []
    candidates_by_section = {}
    label_seen: dict = {}
    row_seen: dict = {}
    for sub in SUBROOTS:
        entries, dirs, all_ids, candidates = _collect_entries(
            sub, stage, label_seen, row_seen, selected[sub], roster)
        candidates_by_section[sub] = candidates
        missing = [sid for sid in selected[sub] if sid not in all_ids]
        if missing:
            die(f"roster names {sub} set(s) with no authoring.json: {missing}")
        sections[sub] = sorted(entries, key=lambda e: e["id"])
        all_dirs += dirs

    tags = {e["id"]: e["validation_regime"] for e in sections["validation"]}
    if sorted(tags.values()) != sorted(VALIDATION_REGIMES):
        die(f"validation roster must cover exactly one each of {list(VALIDATION_REGIMES)}; got {tags}")
    fit_tags = {e["id"]: e["fit_stratum"] for e in sections["fit"]}
    for stratum, count in FIT_STRATA.items():
        got = sorted(sid for sid, tag in fit_tags.items() if tag == stratum)
        if len(got) != count:
            die(f"fit roster stratum {stratum!r} has {len(got)} selected, need {count}")

    dropped_pairs = set()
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
                "stats.accuracy and stats.raw_brier")
        dropped_pairs.add((drop["role"], drop["id"]))
    selected_pairs = {(sub, sid) for sub in SUBROOTS for sid in selected[sub]}
    for pair in dropped_pairs & selected_pairs:
        die(f"roster lists {pair[0]}/{pair[1]} as both selected and dropped")
    candidate_pairs = {(sub, sid) for sub in SUBROOTS for sid in candidates_by_section.get(sub, [])}
    omitted = candidate_pairs - selected_pairs - dropped_pairs
    if omitted:
        die(f"roster dropped list omits candidate(s): {sorted(omitted)}")
    unknown_drops = dropped_pairs - candidate_pairs
    if unknown_drops:
        die(f"roster dropped list names unknown candidate(s): {sorted(unknown_drops)}")

    manifest = {
        "schema": "umpire-g7-corpus/0.1",
        "stage": stage,
        "k": len(sections["test"]),
        "k_fit": len(sections["fit"]),
        "k_validation": len(sections["validation"]),
        "root_seed": ROOT_SEED,
        "fit_ratio": dict(FIT_RATIO),
        "split_ratio": dict(SPLIT_RATIO),
        "artifact": {"path": rel(ARTIFACT), "sha256": sha256_file(ARTIFACT)},
        "apply_path": {"path": rel(APPLY_PATH), "sha256": sha256_file(APPLY_PATH)},
        "apply_path_deps": [{"path": rel(p), "sha256": sha256_file(p)} for p in APPLY_DEPS],
        "evaluator": {"path": rel(EVALUATOR), "sha256": sha256_file(EVALUATOR)},
        "screen_tool": {"path": rel(SCREEN_TOOL), "sha256": sha256_file(SCREEN_TOOL)},
        "roster": {"path": rel(ROSTER), "sha256": sha256_file(ROSTER)},
        "fit_strata": dict(sorted(fit_tags.items())),
        "validation_regimes": dict(sorted(tags.items())),
        "budget": {"per_corpus_cap_decisions": per_corpus_cap, "run_cap_decisions": cap,
                   "note": "G7 corpus capture gate: caps in decisions counting corpora only; "
                           "separate pilot cap is in PILOT-PLAN.md; owner-authorized before first decode"},
        "fit": sections["fit"],
        "validation": sections["validation"],
        "test": sections["test"],
    }
    manifest_path = G7 / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    lines = []
    pilot_dirs = [G7 / "pilot" / d.name for d in all_dirs]
    for d in all_dirs:
        for name in ("corpus.jsonl", "split.json", "policy.md", "check.json",
                     "checksums.sha256", "capture.meta.json", "raw.jsonl"):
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
    sums = G7 / "checksums.sha256"
    sums.write_text("\n".join(sorted(lines)) + "\n", encoding="utf-8")

    print(f"manifest ({stage}): fit={len(sections['fit'])} validation={len(sections['validation'])} "
          f"test={len(sections['test'])} -> {rel(manifest_path)}")
    print(f"  corpus checksums -> {rel(sums)}  (verify: sha256sum -c {rel(sums)})")
    print(f"  pinned: artifact {rel(ARTIFACT)}, apply path {rel(APPLY_PATH)}, "
          f"evaluator {rel(EVALUATOR)}, screen tool {rel(SCREEN_TOOL)}, roster {rel(ROSTER)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G7 corpus builder (RATIFIED, umpire-side)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build one set from its authoring.json")
    b.add_argument("--set", required=True)
    f = sub.add_parser("finalize", help="write the corpus-level manifest")
    f.add_argument("--stage", choices=("freeze", "capture"), default="freeze")
    f.add_argument("--cap-decisions", type=int, default=CORPUS_CAP)
    f.add_argument("--per-corpus-cap-decisions", type=int, default=PER_CORPUS_CAP)
    args = ap.parse_args(argv)

    if args.cmd == "build":
        return build(pathlib.Path(args.set).resolve())
    if args.cmd == "finalize":
        return finalize(args.stage, args.cap_decisions, args.per_corpus_cap_decisions)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# W9-G3 corpus plan — **default proposal for Q2** (owner-ratable)

**Status: PROPOSED defaults for owner ratification. Nothing here starts a capture, decodes a row, spends
money, or ratifies Q2.**
Date: 2026-12-04. Lane: ctxvm research lane (drafted outside both repos; owner places it).
Sponsor: **G3 Q2** — "who authors the ≥5 new label sets, at what cost, on what authoring independence
rule, and whether authoring happens in umpire or outside it" (`umpire/design/W9-G3-PREREG.md` §9 Q2),
which the prereg names as **the binding constraint on G3** (§3.2.7, §9 Q2).

Companion cards: `design/W9-G3-PREREG.md` (committed `ef9a651`, status PROPOSED) and its erratum
`design/W9-G3-PREREG-ERRATUM-20261203.md`. Q3 (K ≥ 5, per-set primary, cluster interval supporting) is
**endorsed**; the margin-scale (E1) and apply-path (E2) pins are folded in. The capture budget is Q4;
§5 below is consistent with the recommended cap.

## 0. How to use this document

Each **D-item** is a *default answer* with (a) the answer, (b) why, (c) the one thing to change if you
disagree, and (d) what it constrains downstream. Ratifying means answering "as written" or amending the
line. Nothing here needs a new decision beyond Q2 itself.

The defaults are deliberately **conservative about claims and mechanical about verification**: every
requirement below either (i) reuses machinery that already exists in this repo, or (ii) is checkable by
a command that a referee can rerun.

## 1. The defaults at a glance

| id | question | default answer |
|---|---|---|
| **D1** | who authors the labels | the **owner** (same author as the existing corpus), plus a **second reviewer who has not run the evaluation**; if no second person exists, the set is recorded `independence: single-author` and the claim ceiling drops accordingly (§8) |
| **D2** | independence rule | **blind authoring**: policy frozen first → rows labelled without any model output → set hashed before the first decode → no post-decode edit (a new set id instead) |
| **D3** | where authored | **inside umpire**, under `calibration/g3/<set_id>/`; an outside author delivers files + hashes and umpire freezes/captures them as an **import** (recorded in the manifest) |
| **D4** | what a set is | a **distinct routing vocabulary (2–5 labels) over a distinct message population**, rows **disjoint** from every other set *and* from the fit corpus, each set one label vocabulary (one corpus file) |
| **D5** | K and row budget | **K = 5 sets × 432 rows = 2,160 rows**; per set **144 held-out + 288 fit (2:1)**; **2,160 decisions** ≈ **6.5–7.6 h** wall-clock, **$0** monetary spend |
| **D6** | split mechanics | reuse the repo's deterministic stratified split, **per-set seed derived from a recorded root seed**, split names `train` (fit part) / `test` (held-out) so `capture.py` needs no change |
| **D7** | files and manifest | per set: `corpus.jsonl`, `policy.md`, `split.json`, capture outputs, `capture.meta.json`, `checksums.sha256`; corpus-level `calibration/g3/manifest.json` + `calibration/g3/checksums.sha256` |
| **D8** | cost | capture **2,160 decisions ≈ 6.5–7.6 h, $0** (measured rate); **authoring and review time UNMEASURED** — recorded per set if the owner tracks it, otherwise reported as UNMEASURED |
| **D9** | "done" for Q2 | the **six acceptance gates** in §7 — all true **before** the first decode |
| **D10** | what it buys | a label-set transfer result on 5 sets under one pin/seed/machine; **not** domain transfer, not model quality, not safety; K = 5 fragility stays; `never_observed` stays right-censored |

## 2. D1 — who authors, and who reviews

**Default.** The **owner** authors the gold labels. A **second person who has not run the evaluation**
reviews them (adjudication recorded). The evaluator run is a *later, separate* step (E2: the artifact is
applied offline, after the sets are frozen).

**Why.** The corpus is the scarce input and the honest limitation is already on record: *"No second-domain
corpus exists; authoring one ourselves would make the corpus even more project-authored than the existing
one"* (`design/W9-TRANSFER.md:78-80`). The prereg's independence requirement is *"authoring and review are
by people who did not run the evaluation"* (§3.2.2). Inventing an outside author that does not exist would
make the corpus look more independent than it is — the opposite of what this prereg is for.

**If you disagree.** Name the author(s) and reviewer(s) explicitly; the manifest field `independence` is
free-text plus an enum (`blind-single-author`, `blind-second-reviewer`, `external-import`).

**If no second person is available** (the likely case for a one-person project): keep the run, record
`independence: blind-single-author`, and **cap the claim**: the result may be reported as *"the artifact
transfers to five new label sets authored by one person, blind to the artifact's output"*, and **not** as
independent validation. This is a claim ceiling, not a stop sign — and it is exactly the limitation
`W9-TRANSFER.md:78-80` already states for the existing corpus.

## 3. D2 — the independence rule (blind authoring)

**Default, in order, all before any decode of that set:**

1. **Policy first.** The set's label definitions and edge-case rules are written, frozen and hashed as
   `policy.md`. The taxonomy is the set's own (2–5 labels); the policy states what a row looks like, what
   the distractors are, and the tie-breaks — modelled on the existing policy's shape
   (`calibration/README.md:62-76`: *"Gold is the primary action the sender needs; an explicit ask beats
   mentioned context"*, plus the per-label meanings and the billing-vs-technical / existing-vs-new
   examples).
2. **Rows and labels without model output.** The author never sees a model prediction, a confidence, or an
   artifact output on a candidate row. If a row's label is uncertain, the **policy** decides it, not the
   model's behaviour.
3. **Freeze before decode.** The set is hashed (`checksums.sha256`) and the corpus-level manifest is
   written **before** the first decode of that set (§3.2.6, §3.4).
4. **No post-decode edits.** Any change after a decode creates a **new set id** (`set-04b`), never an
   in-place edit. This keeps "no post-hoc subsetting" (§4.2) mechanically true.
5. **Disjointness.** Rows are disjoint from every other set and from the fit corpus, checked mechanically
   (§6, D4).

**If you disagree.** Say which step to relax. Relaxing 2 or 3 is the one that changes what the result can
claim; relaxing 1 weakens the gold standard; 4 and 5 are mechanical and are not worth relaxing.

## 4. D3 — where the sets are authored

**Default: inside umpire**, under `calibration/g3/<set_id>/`, because everything the sets must survive
already lives there and is what the prereg's §3.4 commands assume:

- `calibration/capture.py` — the capture tool (server, pin, seed, ledger, records, raw, page-table, meta;
  it even has `--resume` for an interrupted capture, `capture.py:127-137`);
- `spec/validate_ledger.py` — the ledger validator the gates run;
- `spec/transfer_eval.py` + `spec/calibration_ci.py` — the evaluator and the bootstrap constants;
- `calibration/fit.py` — the fit/select/refit protocol;
- `tools/run-ci.sh` — where the corpus is gated (§7, gate 1/3).

**Alternative (outside authoring).** If a second person authors outside this repo, they deliver, per set:
`corpus.jsonl`, `policy.md`, the split assignment, and a `sha256sum -c`-able checksum file. umpire then
**imports** it: the hashes are copied into `calibration/g3/manifest.json` with `provenance: external-import`,
the import event is recorded (who, when, from where), and **umpire owns the capture**. No set is decoded
outside umpire. This path costs one extra transfer step and one extra hash chain, and it buys the
`external-import` independence tag — which is the only thing that raises the claim ceiling in §2.

**If you disagree.** Say "outside" and name the author; the import path above is already specified.

## 5. D4 + D5 — what a set is, and the confirmed K / row budget

### D4 — the shape of a set

| property | default |
|---|---|
| label vocabulary | **2–5 labels**, the set's own; label *names* **disjoint** from the fit corpus's `billing, other, sales, technical`; a shared name is allowed only if the **definition differs**, and then the two policy files must differ |
| population | a **distinct message population** — the default preference order is **real, de-identified inbound messages** first, **synthetic authored** second; the manifest records which (`population: real\|synthetic`) and the report states the mix |
| one vocabulary per file | yes — `capture.py:83-85` requires every row of a corpus file to share one `labels` set, so each set is its own corpus file (this is also why a set is a *label set*, not a slice of one) |
| disjointness | rows **disjoint** from every other set and from the fit corpus (`calibration/corpus-v2.jsonl`, 480 rows); checked mechanically by row id **and** content hash (§7 gate 3) |
| not a re-label | a set may not be the same messages with new labels; the population field and the disjointness check exist to catch that |

### D5 — the budget (this is the number Q2 must confirm)

**K = 5 sets.** Per set: **144 held-out rows + 288 fit rows (2:1)** = **432 rows to author, label and
decode**. Corpus total: **2,160 rows**, **2,160 decisions**.

| quantity | value | where it comes from |
|---|---|---|
| total held-out rows | **720** | sizing rule `n ≈ 180 × (h/2)²`, h = 4 → 720 (prereg §4.3, from `ctxvm/reports/RR-P5CAL-20261110.md` §Verdict 2) |
| held-out per set | **144** | 720 / 5 |
| fit per set | **288** | **2:1** — the ratio the existing corpus used for its own fit (train 240 + validation 120 = 360 fitted, 120 test ⇒ 3:1) reduced to 2:1 because G3's within-set fit is cross-fitted over 5 folds and needs no validation split; isotonic over a few dozen rows per scope overfits, so the fit part must stay large (P5 §Verdict 2) |
| rows to label | **2,160** | 5 × 432 |
| decisions | **2,160** | one decision per row; **T_i and the fit arm F need no capture** — T_i is fitted offline from the fit part's decoded rows, F reuses the existing corpus |
| wall-clock | **≈6.5–7.6 h** | 2,160 × **10.8–12.6 s/decision** (measured: W9 run 32 min 20 s for 180 decisions, `reports/RR-W9TRANSFER-20261101.md:3-5`; corpus-v3 6060.5 s for 480 decisions, `calibration/corpus-v3.capture.meta.json`) |
| monetary spend | **$0** | local CPU runner, 4 threads (`corpus-v3.capture.meta.json` `.pin.server_invocation`); no rented GPU (prereg §7) |
| per-label balance | held-out 144 → 48/label (3 labels), 36/label (4), 29/29/29/29/28 (5, largest-remainder); fit 288 → 96 / 72 / 58×4+56 | the existing corpus is balanced per label (`calibration/README.md:37-38`) |
| Q4 cap fit | **fits** a recommended run cap of **2,200 decisions** and a per-set cap of **450** (2 % / 4 % slack) | the 3:1 alternative would need 2,880 decisions (≈8.6–10.1 h) and therefore a **new** cap |

**The coupling that Q3 endorsed (kept here):** K sets require **≥ K × 100 held-out rows**; a set below
that floor is not evaluable and counts against the corpus (prereg §3.2.5, §4.3). 144 ≥ 100 ✔.

**If you disagree.** The two knobs are the **ratio** (2:1 → 1:1 saves 720 decisions ≈ 2.2–2.5 h, but
gives the within-set isotonic fit 144 rows instead of 288 — the repo's own overfitting warning argues
against it) and the **h** (h = 6 doubles the corpus to 4,320 rows and ≈13–17 h, and needs a new Q4 cap).

## 6. D6 + D7 — split mechanics, files, manifest

### D6 — split

- **Names:** the fit part uses `train`, the held-out part uses `test`. `capture.py:86` rejects any other
  split name, so this mapping keeps the capture tool **unmodified**; `validation` is unused in G3 (the
  within-set fit is cross-fitted, §3.3).
- **Seed:** one **root seed recorded in the manifest** (the repo's existing corpus constant is
  `20261023`, `calibration/make_corpus.py:43`, `make_corpus_v2.py:25`), with a **per-set seed derived from
  it and recorded per set** (prereg §3.2.4 requires a fixed per-set seed in the manifest).
- **Method:** the repo's deterministic **stratified** split (per-label counts, as
  `make_corpus_v2.py:52` does: 40/20/20 per label) with the 2:1 fit:held-out ratio of D5.
- **Record:** the split assignment is a file (`split.json`), not a recomputation — the manifest pins the
  assignment, so the split cannot drift under a code change.

### D7 — the files (per set) and the two manifests

`calibration/g3/<set_id>/` (five directories), each containing:

| file | content | exists today? |
|---|---|---|
| `policy.md` | the label definitions, edge cases, tie-breaks, authoring date, author(s), reviewer(s) | new (the existing policy is `calibration/README.md:62-76`; a set needs its own) |
| `corpus.jsonl` | the rows: `{id, state:{text}, message, labels:[…], gold, split}` — the exact shape `capture.py` validates (`:78-89`) and `corpus-v2.jsonl` uses | new (same shape as `calibration/corpus-v2.jsonl`) |
| `split.json` | root seed, per-set seed, ratio, per-row assignment | new |
| `capture.meta.json` | the capture meta in the **existing** schema `umpire-calibration-capture/0.1`: pin hashes, seed, host hash, platform, python, `wall_seconds`, `captured`, latency stats, the exact command | **exists** (`calibration/corpus-v3.capture.meta.json`) — reuse unchanged |
| `raw.jsonl`, `ledger.jsonl`, `records.jsonl`, `page-table.json` | the capture outputs | **exists** (`capture.py --raw --ledger --records --page-table`) |
| `checksums.sha256` | per-set manifest, repo-root-relative paths, `sha256sum -c`-able | **exists** (the `calibration/checksums-v3.sha256` format) |

Corpus level:

| file | content |
|---|---|
| `calibration/g3/manifest.json` | corpus id, K, per-set ids, the root/per-set seeds, the ratio, the row budget, per-set hashes, per-set independence and population tags, the evaluator hash, the apply-path hash (`spec/calibration_tools.py`), the pin, the machine, and the **capture-cap in decisions** (Q4) |
| `calibration/g3/checksums.sha256` | every file above, repo-root-relative, so `sha256sum -c calibration/g3/checksums.sha256` passes from the repo root — the command prereg §3.4 step 0 already names |

## 7. D9 — the acceptance gates ("Q2 is done" means all six are true, **before** the first decode)

1. **Corpus freeze.** `sha256sum -c calibration/g3/checksums.sha256` passes from the repo root, and
   `calibration/g3/manifest.json` names every set, seed, ratio, budget, hash, independence tag and the
   Q4 decision cap.
2. **Disjointness.** A mechanical check (row id **and** content hash) shows each set's rows disjoint from
   the other sets and from `calibration/corpus-v2.jsonl`. This is the check that stops "five sets, one
   population".
3. **Evaluability.** Each set has **≥100 held-out rows** (prereg §3.2.5) and its fit part is **≥2×** the
   held-out part.
4. **Capture soundness.** For every set: `spec/validate_ledger.py` passes on its ledger/records (the W9
   arms' precedent: **PASS, 555 checks** each, `reports/RR-W9TRANSFER-20261101.md:15-17`), the replay is
   **byte-identical**, and `capture.meta.json` records the pin, seed, host hash, `wall_seconds` and
   `captured`.
5. **Evaluator pinned.** The §3.5 evaluator **exists, is committed, and is hash-pinned in the corpus
   manifest**, with the **E2 apply-path pin** in force (offline `isotonic_apply` with
   `artifact["isotonic"]["points"]`; `spec/calibration_tools.py` itself hashed in the manifest).
6. **Gates green.** `bash tools/run-ci.sh` → `ALL GATES GREEN`, with the new corpus added to the gate list
   the way v2/v3 are (gate 1/3 ledger conformance for raw **and** calibrated records; gate 1/3 checksum
   verification; gate 2/3 the drift-checked verdict — `tools/run-ci.sh:28-41,56-57`).

Plus the standing rule from the approval card: **no new capture run may start before the prereg card
exists** (`ctxvm/reports/RR-G3APPROVE-20261118.md`, quoted in prereg §0). Gate 1 is the freeze; the
capture comes after all six.

## 8. D8 + D10 — cost and the claim ceiling

**Cost.** Capture: **2,160 decisions ≈ 6.5–7.6 h wall-clock, $0 monetary spend, no rented GPU**
(measured rate, §5). **Authoring and review time: UNMEASURED** — this repo contains no measurement of
human labelling time, so the proposal does not invent one; each set's `policy.md` may record author-hours
if the owner tracks them, and the G3 report states the number or says **UNMEASURED**. The dominant cost
of Q2 is therefore **human labelling effort**, not compute, and the owner is the only one who can price
it.

**What the corpus buys (§D10).** A label-set transfer result on **5** sets under **one** pin/seed/machine:
an equivalence verdict for the calibration artifact of record, with per-set results primary and the
cluster interval supporting, at the frozen margin.

**What it does not buy.** Not domain transfer (the sets may share the fit corpus's domain — prereg §8);
not model quality, not safety, not cost, not availability; the **K = 5 fragility** stands (§4.4); a
single-author corpus carries the §2 claim ceiling; `never_observed` stays right-censored.

## 9. The sequence (nothing here starts a capture)

1. Owner ratifies (or amends) D1–D10. **Q2 is answered here.**
2. Owner confirms the **row budget** (D5) and the **Q4 cap** in decisions, and confirms the machine that
   will serve (prereg §2's host pin) — a pre-run change if it is not the pinned host.
3. For each set, in order: write `policy.md` → author and label rows → write `split.json` → freeze
   (`checksums.sha256`) → **commit** → capture (`capture.py --resume` available if interrupted) → validate
   → replay → record `capture.meta.json`.
4. After set 1: **re-quote** the wall-clock from the measured rate and the projected total against the Q4
   cap; if the projection exceeds the cap, stop and report not run (§7 of the prereg).
5. After set 5: write `calibration/g3/manifest.json` + `calibration/g3/checksums.sha256` → the six gates
   of §7 → `tools/run-ci.sh` → the evaluator runs for the first time.

## 10. Limits of this proposal

- It is a **proposal**: it answers Q2 in the form the owner can accept or amend; it ratifies nothing and
  runs nothing.
- It proposes **no** corpus content — no rows, no labels, no real messages — only the rules, the budget
  and the files that must exist. The actual ≥5 sets remain work for whoever authors them (D1).
- The wall-clock figures are **measured rates applied to a planned volume**; the real number comes from
  the per-set `capture.meta.json` (§7 gate 4). The authoring time is **UNMEASURED**.
- The claim ceiling in §8 is the honest one for a single-author project: a label-set result, with the
  independence tag stated, not independent validation.

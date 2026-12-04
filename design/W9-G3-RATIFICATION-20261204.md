# W9-G3 — ratification record (Q5): placement, date, and the answers of record

**Status: PROPOSED ratification record for owner signature. It ratifies nothing by itself, authorises no
capture, no decode, no model call, no spend, and no write to any frozen input.**
Date: 2026-12-04. Lane: ctxvm research lane (drafted outside both repos; owner places it).
Sponsor: **G3 Q5** — *"Confirm this card's path in umpire `design/` and ratify the date; then G3's
*Done when* is satisfiable"* (`design/W9-G3-PREREG.md` §9 Q5).

This card exists so that the prereg's **frozen text stays frozen**: the answers are recorded **alongside**
it, with their dates, instead of being written into the sections they change.

## 0. The two owner acts this record needs, in order

1. **Commit the fold first.** As of this pass, the E1–E4 fold of the erratum into the prereg card is
   **uncommitted** in this checkout: `git diff --stat -- design/W9-G3-PREREG.md` → **30 insertions,
   8 deletions** (plus a one-line "Folded into …" note in the erratum file, also uncommitted). The
   erratum and the corpus plan **are** committed (`b8f579c`). A ratification must point at a **commit**,
   not at a working tree — otherwise the "frozen" object has no fixed bytes to point at.
2. **Then sign the record below** and append the ratification header (§3) to the card, and record the
   answer in the ctxvm decision set (`reports/RR-G3D19-DECISIONSET-20261203.md`, "Recorded — Q5").

## 1. What is ratified (the object, named exactly)

| # | artefact | date of record | commit |
|---|---|---|---|
| 1 | `design/W9-G3-PREREG.md` — the prereg card | draft/frozen **2026-12-02** | `ef9a651`, **as amended by** the E1–E4 fold (commit to be assigned at act 1) |
| 2 | `design/W9-G3-PREREG-ERRATUM-20261203.md` — the audit record of the amendments | 2026-12-03 | `b8f579c` (+ the fold note, pending act 1) |
| 3 | `design/W9-G3-CORPUS-PLAN-20261204.md` — the **Q2** answer (D1–D10) | 2026-12-04 | `b8f579c` |

**Dates of record:** design approval **2026-11-18** (`ctxvm/reports/RR-G3APPROVE-20261118.md`) → prereg
draft **2026-12-02** → erratum **2026-12-03** → corpus plan **2026-12-04** → **ratification 2026-12-04**.

**The 2026-12-02 date is not to be rewritten.** A preregistration's value is that its thresholds predate
the data; changing the card's date to the ratification date would destroy exactly that property. The
ratification date is recorded here, next to the card, not inside it.

**Placement confirmed:** all three artefacts live in umpire `design/`, which is the pre-registration home
under umpire `AGENTS.md` §3. The card, its erratum and the corpus plan **stay three files**: the card is
what a referee reads, the erratum is the audit trail of what changed and when, the corpus plan is the Q2
answer. Merging them would collapse the audit trail into the object it audits.

## 2. The answers of record (owner, 2026-12-04)

Source: `ctxvm/reports/RR-G3D19-DECISIONSET-20261203.md` §B (Q1–Q4 ratified) and §9 Q5 (this record).

| q | answer of record | where it lands in the card |
|---|---|---|
| **Q1** | **Equivalence-bound rule (§6.1)**, per-set results primary; **margin per metric**: ECE **0.02 absolute** (inherited P5 margin = 2 ECE points), Brier/log-loss **0.02 absolute** (proposed by the card, **not** P5-derived); the inherited non-inferiority shape is **not** inherited. Qualifications riding with it: (i) per-metric scale/stringency, primary-Brier with ECE-secondary inverts the evidence basis and is labelled a proposal; (ii) with K = 5 the cluster bootstrap is nearly degenerate — per-set results primary, aggregate interval supporting only; (iii) the +0.04 per-set guard is an **anti-masking** guard, **not** multiplicity control (no Bonferroni/Holm/FDR claim); (iv) TOST/equivalence machinery is **UNVERIFIED in the research DB (0 hits)** — an external citation is owed at use | §6.1, §6.2, §9 Q1, §1/§4.1/§6.4 (E1) |
| **Q2** | The default corpus plan **D1–D10** is accepted (`design/W9-G3-CORPUS-PLAN-20261204.md`): author/review, blind independence, in-umpire `calibration/g3/<set_id>/` with an external-import path, distinct 2–5 label vocabularies with disjoint rows, **K = 5 × 432 rows = 2,160 decisions** (144 held-out + 288 fit per set; ≈6.5–7.6 h, $0), stratified split with per-set derived seeds, per-set files + manifest + checksums, compute cost measured / authoring time **UNMEASURED**, six acceptance gates before the first decode, claim ceiling. **Execution (actual sets, capture, decode, spend) remains separately owner-authorized** | §3.2, §9 Q2 |
| **Q3** | **K ≥ 5**; per-set results primary, cluster interval supporting, K = 5 caveat stated; **floor coupled to the row budget**: K sets require **≥ K × 100 held-out rows**, `n ≈ 180(h/2)²` applied to the total; raising K without the rows makes sets **not evaluable** and counts them against the corpus; no aggregate-only PASS; power unmeasurable until the corpus exists | §3.2.5, §4.3, §4.4, §6.1, §9 Q3 |
| **Q4** | Cap in **decisions**, not minutes: **per-set 450, whole-run 2,200** at K = 5 (covers Q2's 2,160); budget at the **measured** rate **10.8–12.6 s/decision** (W9 32 min 20 s for 180 decisions; corpus-v3 6060.5 s for 480) — the "≈18 min/arm" is an **estimate**, not a measurement, and §7's wording is corrected accordingly; the stop unit is a **set capture** (per-set overrun ⇒ set not run, counted against the corpus; run overrun ⇒ run stops, corpus incomplete); the **owner** runs the pinned local CPU server; **resume granularity = one set** (each set's decisions + manifest + checksums committed before the next set starts); the budget ledger is **measured** per set in `capture.meta.json`; the cap is set after Q2 and **before** the first decode, and a post-start cap change is a deviation (§7). Prerequisites (not Q4): freeze the fit:held-out ratio (D5 = 2:1) and confirm the §2 machine pin for the serving machine pre-run | §7, §3.4, §2, §9 Q4 |
| **Q5** | **This record.** Placement confirmed (umpire `design/`); the card's date stays **2026-12-02**; the **ratification date is 2026-12-04**; G3's *Done when* becomes satisfiable — with the reading stated in §4 | §9 Q5 |

## 3. The header to append to the card (owner act; a dated block, not a rewrite)

Append to `design/W9-G3-PREREG.md`, immediately after the status block:

```markdown
---

**RATIFIED 2026-12-04 (owner).** The object of this ratification is this card as of its draft date
**2026-12-02** (`ef9a651`) **as amended by** `design/W9-G3-PREREG-ERRATUM-20261203.md` (E1–E4) and the
answers of record for Q1–Q5, which are held in `design/W9-G3-RATIFICATION-20261204.md` and in
`ctxvm/reports/RR-G3D19-DECISIONSET-20261203.md`. The Q2 corpus plan is
`design/W9-G3-CORPUS-PLAN-20261204.md`.

Ratification closes the **governance** gate only. It authorises **no** capture, decode, evaluator run,
model call or spend: §3.4 (corpus freeze) and §3.5 (the hash-pinned evaluator) still bind, and the
actual sets, capture and decode remain separately owner-authorized.

After this date, any change to a threshold, margin, metric, exclusion, set floor, row budget or decision
cap is a **deviation** under §7 unless it is recorded as a new dated amendment card.
```

And append to §9, under Q5:

```markdown
   **ANSWER (2026-12-04, owner):** placement confirmed (umpire `design/`); the card's date stays
   2026-12-02; ratification recorded in `design/W9-G3-RATIFICATION-20261204.md` and in
   `ctxvm/reports/RR-G3D19-DECISIONSET-20261203.md`. Q1–Q4 answered as recorded there.
```

## 4. The *Done when*, and the honest reading of it

The ctxvm roadmap's G3 *Done when* (`ctxvm/design/ROADMAP-OPENCODE-LANE.md:877-879`) reads:

> a preregistration card exists (umpire-side, referee-checkable, with frozen thresholds + parse code)
> dated AFTER the owner approves the design.

All four elements hold after ratification: the card exists, it is umpire-side, it is referee-checkable
(thresholds, metrics, denominators, exclusions, sizing, intervals, decision rule and the parse-code
**contract** are frozen in it), and 2026-12-02 is after the 2026-11-18 approval.

**One honest caveat on "parse code":** the card freezes the parse-code **contract** (§3.5: three modes,
offline, stdlib-only, byte-stable, fixed constants, per-set rows, hash-checked, the E2 apply-path pin) —
the evaluator **code itself does not exist yet**. So the *Done when* is satisfied under the **contract**
reading, and the **existence** reading stays open until the evaluator is written, committed and hash-pinned
in the corpus manifest — which §3.5 requires **before the first decode** anyway.

**Ratification therefore does not make G3 runnable.** Two operational gates remain, both of them work
that is not a decision:

| gate | state on 2026-12-04 | closes when |
|---|---|---|
| the corpus | `calibration/g3/` **does not exist** — no `<set_id>/`, no `policy.md`, no `corpus.jsonl`, no `split.json`, no `capture.meta.json`, no per-set `checksums.sha256`, no corpus-level `manifest.json` | the sets are authored and frozen (§3.2.6, §3.4 step 0) |
| the evaluator | **does not exist** | written, committed, hash-pinned in the corpus manifest (§3.5) |

Both are inside the separately-authorized execution step (Q2's artifact half and Q4's capture act).

## 5. What is frozen from now on

| frozen item | value |
|---|---|
| margin | **0.02 absolute in each metric's own units** (ECE = 2 points; Brier/log-loss = the card's proposal, not P5-derived) |
| per-set guard | point Δ **> +0.04** ⇒ not a PASS (anti-masking guard, **not** multiplicity control) |
| set floor | **K ≥ 5**, coupled to **≥ K × 100 held-out rows**; `n ≈ 180(h/2)²` on the total (h=4 → 720, h=6 → 1,620) |
| fit:held-out | **2:1** (Q2 D5) — frozen in the corpus plan and to be frozen in §3.2.4 |
| metrics | ECE **10 equal-width bins**; Brier primary; log-loss co-primary; ECE secondary; log-loss clip **1e-6** |
| bootstrap | percentile, **n = 2000, seed = 42**, resampled unit = the **set** across sets |
| capture cap | **450 decisions per set**, **2,200 per run** at K = 5, at the measured 10.8–12.6 s/decision, $0, CPU-only |
| decision rule | the four PASS conditions of §6.1; FAIL iff lower bound > margin or worse-than-raw beyond margin; **INCONCLUSIVE is not a PASS**; every set reported; no selective disclosure |
| apply path | offline `isotonic_apply` with `artifact["isotonic"]["points"]`; `spec/calibration_tools.py` hashed in the manifest; the live server path is a separate arm only |

Any change to a threshold, margin, metric, exclusion, floor, budget or cap after 2026-12-04 is a
**deviation** (§7) unless it comes as a new dated amendment card. Any change to the *evidence base*
(corpus, evaluator) aborts the run and starts a new freeze (§7).

## 6. Limits

- This record ratifies **nothing** until the owner signs it; it is the text of the signature.
- It authorises no capture, decode, evaluator run, server start, model call, spend, tag, publish or push,
  and changes no frozen input, spec, schema or corpus byte.
- The two open operational gates in §4 are stated here so that "ratified" is not read as "runnable".
- No cost, paging-quality, model-quality, safety, availability, redaction or model-determinism claim; the
  only determinism asserted in the referenced work is page-table derivation.

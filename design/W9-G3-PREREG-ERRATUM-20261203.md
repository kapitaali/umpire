# W9-G3-PREREG — erratum 2026-12-03

**Status: PROPOSED erratum to a PROPOSED preregistration. It ratifies nothing, authorises no run, no
capture, no spend, and no write to any frozen input.**
**Folded into `design/W9-G3-PREREG.md` on 2026-12-03 (owner direction “go with these”, option 2); this file remains the audit record.**
Date: 2026-12-03. Lane: ctxvm research lane (drafted outside both repos; owner places it).
Target: `design/W9-G3-PREREG.md` (committed `ef9a651`, status PROPOSED, dated 2026-12-02).

The original card stays byte-identical so that what the owner read on 2026-12-02 stays auditable. The
owner may instead fold these edits into the card in the same commit; the erratum file exists so that
neither shape needs to rewrite history.

Four items: **E1** is substantive (the margin's scale), **E2** is substantive (which code path applies
the artifact), **E3** is typographic, **E4** is a clarification that removes an apparent contradiction.
**Nothing else in the card changes**: thresholds, arms, denominators, exclusions, sizing, intervals,
stop rules, no-selective-disclosure, the claim ceiling, and owner questions Q2–Q5 stand as written.

---

## E1 — pin the margin's **scale** (substantive)

### The defect

The card uses two scales for one number:

- §1 asks whether the calibrated confidence is equivalent "within a **±2 point** margin"; §9 Q1 and
  §6.4 repeat "±2 points";
- §6.1 tests the **primary metric** (Brier) with "upper bound **≤ +0.02** (the ±2-point margin,
  absolute, in the metric's own units)".

Those are the same bound **only for ECE**. ECE is a probability-scale quantity, so 0.02 absolute *is*
2 points there. For **Brier** and **log-loss**, 0.02 absolute is a different physical quantity and the
card must not call it "±2 points". As written, a reader can reasonably believe the Brier arm is bounded
at "2 points", which it is not defined to be.

### Where the motivating number comes from (repo measurement)

The failure that motivated the equivalence rule is an **ECE-scale** fact:
`ctxvm/reports/RR-P5CAL-20261110.md:17-18` records A1 **7.5 % → 12.2 % ECE** and A2 **4.9 % → 6.8 % ECE**;
`:54` states the point estimates as **A1 +4.7 points, A2 +1.9**. The inherited margin "±2 points"
(`RR-P5CAL-20261110.md:60`) is therefore an **ECE** margin.

### The correction (replace, not add)

In **§6.1**, condition 1, replace the parenthetical

> (the ±2-point margin, absolute, in the metric's own units)

with

> (the frozen margin, **0.02 absolute in the metric's own units**; on the ECE scale this is exactly
> the ±2-point margin inherited from P5 — `ctxvm/reports/RR-P5CAL-20261110.md:60` — and on the Brier
> and log-loss scales it is the same numeric constant in that metric's units, **not** a "2-point"
> quantity)

In **§1**, replace "within a **±2 point** margin" with "within the **frozen margin of 0.02 absolute in
each metric's own units** (2 points on the ECE scale; see E1)".

In **§6.4**, replace the PASS sentence's "equivalent **within ±2 points**" with "equivalent **within the
frozen margin (0.02 absolute in each metric's own units; 2 points on the ECE scale)**".

In **§9 Q1**, append: "and ratify the margin **per metric** — the ECE arm's 0.02 absolute is the
inherited P5 margin; the Brier/log-loss arms' 0.02 absolute is the card's proposal and is **not** derived
from any P5 measurement."

### What this does not do

It does not pick a different margin. It states, per metric and in absolute units, the number the card
already froze, and it records that only the ECE arm's number has a P5 precedent. **The per-metric
ratification is still the owner's** (Q1).

---

## E2 — pin **which code path applies the artifact** (substantive)

### The defect

§3.5 freezes the evaluator's *shape* (three modes, offline, stdlib-only, fixed constants, byte-stable,
per-set rows, hash-checked) but never says **where the artifact's calibrated confidence comes from**.
umpire has **two distinct paths**, and they are not the same computation:

| path | code | what it produces |
|---|---|---|
| **offline artifact application** (the one P5/W9 used) | `spec/calibration_tools.py:123` `isotonic_apply(points, x)`; the artifact wrapper at `spec/calibration_tools.py:144` uses `artifact["isotonic"]["points"]`; `spec/transfer_eval.py:78` calls it on each row's recorded top probability | the artifact's confidence for a recorded row, computed offline |
| **live server calibration** | `harness/umpire.py:256` `decide(..., calibration=artifact)` → `mcp_server.py:308` | a `calibrated` **sidecar** value produced inside the model server (`harness/umpire.py:11`) |

An evaluator that silently took confidences from the live path would not be comparable to P5's A1/A2
probe, would change the numbers the equivalence rule is applied to, and would carry a different hash
pin — while still satisfying every bullet of §3.5 as currently written. This is exactly the class of
gap that passes a shape check and fails a contract check.

### The correction (add to §3.5, as a required bullet)

> - **Applies the artifact offline, on recorded top probabilities**, via `isotonic_apply` with
>   `artifact["isotonic"]["points"]` — the same function and the same artifact fields that
>   `spec/transfer_eval.py:78` uses for the existing probe. The manifest must pin the sha256 of
>   `spec/calibration_tools.py` as well as of the evaluator. A confidence taken from the **live server**
>   path (`decide(..., calibration=artifact)` → the `calibrated` sidecar) is a **different code path**:
>   it is not the artifact of record as applied offline, it is not comparable to P5's A1/A2 numbers, and
>   it must not be mixed into the reported Δ. If the owner wants the server-side calibration measured
>   as well, that is a **separate arm with its own hash pin and its own comparability caveat** — never
>   a silent substitution.

In **§2** ("Frozen inputs"), add a row: the apply-path code pin — `spec/calibration_tools.py`
(`isotonic_apply`), sha256 recorded in the corpus manifest before the first decode; any drift aborts
the run (§7).

### Why this is a pin and not a decision

The card's purpose is to test whether the **artifact of record** transfers. P5's probe, the inherited
W9 rule, and the +4.7/+1.9 motivating numbers are all in the offline path. Pinning that path is the
only reading under which the card's own comparison and its stated motivation are the same measurement.
The owner can still direct otherwise — but then the card needs the extra arm above, not a silent swap.

---

## E3 — typographic corrections

| § | as written | corrected |
|---|---|---|
| §4.1 | `**Accuracy(S)** = (1/\|S\|)) · Σ y_i.` | `**Accuracy(S)** = (1/\|S\|) · Σ y_i.` (one closing parenthesis) |
| §10 | `reports/RR-W9G3-<date>.md` (umber house convention) | `reports/RR-W9G3-<date>.md` (**umbrella house** convention: `reports/RR-<CARD>-<date>.md`, umpire `AGENTS.md:59,108`; the shape matches the existing `reports/RR-W9TRANSFER-20261101.md` and `reports/RR-W9DESIGN-20261101.md`, so the **name itself does not change**) |

No other textual change is proposed.

---

## E4 — what is inherited and what is new (clarification)

§0.1 says the card "is not `design/W9-TRANSFER.md`" and that W9's thresholds are not inherited by
citation. That is true of the **question and the corpus**, and it can read as if the **method** were
also new. It is not, and the distinction matters for the reviewer reading the card cold:

- **Inherited deliberately (for comparability):** the isotonic/1 artifact of record, the 10 equal-width
  ECE bins (`spec/calibration_tools.py:220`), the percentile bootstrap constants n=2000 / seed=42
  (`spec/calibration_ci.py:40-41`, `spec/transfer_eval.py:37-38`), the within-set fit method, and the
  offline apply path (E2).
- **New here:** the **corpus** (≥5 held-out label sets the artifact never saw — the binding constraint,
  Q2), the **decision rule** (equivalence bound instead of non-inferiority — Q1), the **primary unit of
  evidence** (per-set results primary; the cluster interval supporting, with the K=5 fragility stated),
  and the **parse-code contract** (§3.5) as a frozen artefact rather than an inherited habit.

Add as a short closing paragraph of §0.1.

---

## Not changed, and what still blocks a run

- The card's **status stays PROPOSED**; E1–E4 change no threshold, arm, denominator, exclusion, sizing
  rule, interval, stop rule, or claim ceiling.
- **Still blocked before any run** (unchanged): owner ratification of §6.1 including the per-metric
  margin (Q1); the ≥5 new label sets with their authoring-independence rule and manifest (Q2 — the
  binding constraint); the set floor and the interval's role (Q3); the capture budget and who runs the
  pinned server (Q4); placement and ratification of the card and of this erratum (Q5); and the
  hash-pinned evaluator that satisfies §3.5 **including E2's apply-path pin**.
- No run, no capture, no decode, no spend, no tag, no publish, no push is authorized by this erratum.

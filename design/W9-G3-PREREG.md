# W9-G3 — calibration-transfer equivalence test: preregistration

**Status: PROPOSED — owner routing required. No run, no capture, no spend is authorized by this
card.**
Date frozen for routing purposes: **2026-12-02** (after the design approval of 2026-11-18).
Repo/lane: **umpire** (`design/` is the pre-registration home per umpire `AGENTS.md` §3).
Author of this draft: ctxvm research lane (drafted outside both repos; owner places it).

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

## 0. Authority and what this card is

- Owner approval of the **design**: `approve g3`, 2026-11-18 — `ctxvm/reports/RR-G3APPROVE-20261118.md`.
  That ruling supplies approval; it explicitly does **not** close G3. The roadmap's *Done when*
  (`ctxvm/design/ROADMAP-OPENCODE-LANE.md:872-879`) requires a preregistration card that is
  **umpire-side, referee-checkable, with frozen thresholds and parse code, dated after the
  approval**. This file is that card, as a draft for the owner to place and ratify.
- Frozen criteria carried forward from `ctxvm/reports/RR-P5CAL-20261110.md` (§Verdict 2) and
  `ctxvm/handoff/packets/P5-calibration-transfer.md`.
- umpire `AGENTS.md` law 4 (pre-register in `design/` before running) and law 5 (a negative result
  is a result).
- G3's boundary, from the approval card: **no new capture run may start before this card exists.**

### 0.1 This is not `design/W9-TRANSFER.md`

`umpire/design/W9-TRANSFER.md` (frozen 2026-11-01, **no run**) asks a *different* question: does the
artifact of record survive **dropping one label** from the corpus it was fitted on (arms A1/A2), on
one project-authored domain? G3 asks whether it survives **several new label sets** that the map
never saw, with the **label set** as the generalisation unit. W9's arms, thresholds and decision
rule are therefore **not** inherited by citation below; they are restated, dated, and, where the
research reading changes them, the change is flagged as a **proposed refinement requiring owner
ratification** (§6.2).

**Inherited vs new (E4):** Inherited deliberately for comparability: the isotonic/1 artifact of record,
10 equal-width ECE bins (`spec/calibration_tools.py:220`), percentile bootstrap n=2000/seed=42
(`spec/calibration_ci.py:40-41`, `spec/transfer_eval.py:37-38`), the within-set fit method, and the
offline apply path (E2). New here: the corpus (≥5 held-out label sets the artifact never saw — Q2,
binding constraint), the decision rule (equivalence bound instead of non-inferiority — Q1), the
primary unit of evidence (per-set results primary; cluster interval supporting, K=5 fragility stated),
and the parse-code contract (§3.5) as a frozen artefact.

## 1. Question (one falsifiable statement)

> For the calibration artifact of record, and for **each** of **≥5 held-out label sets** that the
> artifact was not fitted on: is the calibrated confidence **equivalent** (within the **frozen
> margin of 0.02 absolute in each metric's own units** — 2 points on the ECE scale; see E1) to a
> calibration fitted within that same set — i.e. does the artifact's calibration
> **transfer** to a new label set, rather than merely "not be shown to fail" on one?

- **Unit of generalisation:** the **label set**. Rows within a set are not independent evidence about
  transfer; the set is. Fewer than five sets does not answer the question.
- **Population:** label sets authored for routing decisions with a caller-owned vocabulary, held out
  from the artifact's fitting corpus.
- **What is not claimed:** nothing about domain transfer beyond the domains the new sets represent
  (§8); nothing about any model other than the pinned one (§2); no claim about the *raw* confidence
  being good.

## 2. Frozen inputs

Every item below is pinned by hash **before** any decode. A drift in any of them voids the run
(§7), it does not silently re-baseline it.

| input | value at prereg-write time | locator |
|---|---|---|
| artifact of record | `cal-v1:057a5a35a9d4ec71`, isotonic/1 — `calibration/umpire-cal-v3.json` | `design/W9-TRANSFER.md` §Question; `calibration/README.md` |
| model pin | `qwen3-1.7b`; weights `sha256:66a17017845b71fcd2ddbcc6ed4e556c194e5bbb31b27c46a82bf25f3e055a7f`; decoding `json-label-enum-v0@llama.cpp-v0.7.0` `sha256:0f60e0483…`; prompt template `sha256:548522885e4736c1e9563ce6990a7675ff4ec416dd4cbd2eda0ad16ab8fd1875`; runner binary `sha256:0f60e0483ee8aa394f2fadf487dcdcc7799abdd5941127952f17277ebe4ec61c` | `calibration/corpus-v3.capture.meta.json` `.pin` |
| seed / temperature | seed **7**; temperature as pinned by the runner | `calibration/corpus-v3.capture.meta.json` `.seed`; `harness/pins.json` |
| runner / grammar | `json-label-enum-v0` (the pinned prompt template) | `harness/pins.json` |
| machine / build | one machine; host `sha256:1e769fcd99223f5a`; platform `Linux-6.12.113+deb13-amd64-x86_64-with-glibc2.41`; python `3.14.7` | `calibration/corpus-v3.capture.meta.json` `.capture` |
| bootstrap constants | percentile bootstrap, **n=2000**, **seed=42** | `spec/calibration_ci.py`, `spec/transfer_eval.py` (`BOOTSTRAP_N`, `BOOTSTRAP_SEED`) |
| ECE definition | 10 equal-width bins (the artifact's own definition) | `spec/calibration_tools.py:220` (`ece(..., bins=10)`) |
| corpus of record (fit side) | `calibration/corpus-v2.jsonl`, 480 examples, 240/120/120 split, seed `20261023`; v3 is the 2026-10-24 quiescent recapture of the same corpus | `calibration/README.md` §Corpus; `calibration/corpus-v3.capture.meta.json` |
| new held-out sets | **≥5 label sets**, each hashed in `calibration/g3/<set_id>/` with its own manifest — **to be authored; see §3.2, this is the open owner question** | §3.2 |
| apply-path code pin | `spec/calibration_tools.py` (`isotonic_apply`), sha256 recorded in corpus manifest before first decode; any drift aborts (§7) | E2; §3.5 |

**Existing measurements that fix the power calculation** (all from the repo, not from this card):
the v3 test split is **120 rows**; accuracy **0.7083**; ECE raw-entropy **0.2106** / raw-top **0.2473**
→ calibrated **0.0302**; Brier raw-top **0.2388** → calibrated **0.1726**; paired 95 % intervals
ΔECE `[-0.261838, -0.067204]`, ΔBrier `[-0.115138, -0.017335]`
(`calibration/README.md` §"The current artifact is v3"). The absolute ECE interval on 120 rows was
already **±0.04** (`RR-CALCI-20261101`, cited in `design/W9-TRANSFER.md` §"What this cannot show"),
so on the present corpus only a **large** degradation is detectable — which is why G3 needs a new
corpus, not a re-analysis of this one.

## 3. Arms and procedure

### 3.1 Arms

| Arm | label set | rows | purpose |
|---|---|---|---|
| **F** (fit side, existing) | umpire's four-label set — `billing, other, sales, technical` | 120 test rows (the artifact was fitted on the train split of this corpus) | the reference: the artifact's own in-set performance |
| **R_i**, i = 1..K, K ≥ 5 | new held-out label sets (vocabularies and texts disjoint from the fit corpus) | per-set n, §4.3 | **the generalisation unit.** Each R_i is evaluated on its own held-out rows |
| **T_i** (within each R_i) | same rows as R_i | same | the **within-set ceiling**: a calibration fitted inside R_i and evaluated on R_i's held-out rows, by cross-fitting (§3.3). The gap **F→R_i** is the transfer penalty; the gap **T_i→R_i** is the residual misfit of a set-specific fit |

Comparison structure: for each set R_i, the artifact of record is applied **unchanged** to R_i's
held-out rows (that is the transfer claim under test), and compared with (a) the raw top probability
on the same rows and (b) the within-set cross-fitted fit T_i.

### 3.2 Corpus construction plan — the open owner question

The corpus does not exist. `design/W9-TRANSFER.md` §"What this cannot show" records that **no
second-domain corpus exists** and that authoring one "would make the corpus even more
project-authored than the existing one". That is a real limitation, not a formality, so the card
states the plan rather than assuming it:

1. **Set construction.** Each R_i is a distinct routing vocabulary (2–5 labels) over a distinct
   message population. Minimum **five** sets; the owner may set a higher floor.
2. **Independence (the falsifier that matters).** A set may not be authored, edited, or selected
   after looking at the artifact's calibrated output on it. Sets are authored blind to the artifact's
   behaviour and frozen before any decode. Authoring and review are by people who did not run the
   evaluation.
3. **Labelling.** Gold labels by an explicit written policy, independent of what the model predicts
   (the rule the v2/v3 corpus already uses — `calibration/README.md` §Corpus), with the policy text
   stored beside each set.
4. **Splits.** Each R_i is split deterministically into a **fit** part (used only for T_i) and a
   **held-out** part (used for every reported number), by a fixed per-set seed recorded in the
   manifest. The fit part is never scored.
5. **Rows per set.** Enough for a within-set isotonic fit to be meaningful: isotonic over a few dozen
   rows per scope overfits (`ctxvm/reports/RR-P5CAL-20261110.md` §Verdict 2), so **≥100 held-out
   rows per set** is the floor proposed here, and the total is then set by the sizing rule (§4.3).
6. **Manifest.** Per set: the corpus file, the label policy, the split seed and assignment, the
   pinned model/seed/build, and a `sha256sum -c`-able checksum file, all under
   `calibration/g3/<set_id>/`. The manifest of record is hashed and quoted in the result report.
7. **Owner decision (blocking).** Who authors the sets, how many, at what cost, and whether the
   corpus is authored in umpire or by an outside party. §9 Q2.

### 3.3 Cross-fitting (T_i)

For each R_i: split its **fit** part into **K = 5** folds by the fixed seed; for each fold, fit
isotonic/1 on the other folds and score the held-out fold. T_i's score on R_i's held-out rows is
the **out-of-fold** prediction set — no row is scored by a map that saw it. The number of folds is
frozen here; the fit is on the fit part only, so the artifact of record is never re-fitted on any
R_i.

### 3.4 Exact commands, in order

```sh
# 0. corpus freeze (before any decode)
cd <umpire-root> && sha256sum -c calibration/g3/checksums.sha256

# 1. decode each R_i under its own label grammar, pinned runner/seed/build
#    (the capture harness and its exact argv are frozen in calibration/g3/<set_id>/capture.meta.json)

# 2. score — the evaluator is REQUIRED TO EXIST AND BE HASH-PINNED BEFORE STEP 1 (see §3.5)
python3 <g3-evaluator> report
python3 <g3-evaluator> write calibration/g3/verdict.json
python3 <g3-evaluator> check calibration/g3/verdict.json    # exit 1 on drift

# 3. gates
bash tools/run-ci.sh
```

### 3.5 Parse-code contract (frozen here; the filename is fixed by the implementing lane)

The evaluator must exist, be committed, and be hash-pinned in the corpus manifest **before the
first decode**. Required behaviour:

- **Modes** `report` (human table to stdout), `write PATH` (verdict JSON), `check PATH`
  (recompute and compare; **exit 1 on drift**) — the same three-mode shape as
  `spec/calibration_ci.py` and `spec/transfer_eval.py`.
- **Offline, stdlib-only** (umpire `AGENTS.md` §2), no network, no model server.
- **Idempotent and byte-stable**: same inputs ⇒ same bytes; `report` prints the same table twice.
- **Fixed constants inside**: bootstrap n=2000, seed=42 (§2); ECE bins=10; the metric formulas of
  §4.1; no tunable parameter read from the environment.
- **Per-set rows in the output**, not only pooled (§6.1) — the verdict JSON carries one record per
  set plus the aggregate, and the aggregate is recomputed from the per-set records.
- **Refuses** to score if any input's hash differs from the pinned manifest.
- **Applies the artifact offline, on recorded top probabilities**, via `isotonic_apply` with
  `artifact["isotonic"]["points"]` — the same function and fields that `spec/transfer_eval.py:78`
  uses for the existing probe. The manifest must pin the sha256 of `spec/calibration_tools.py` as
  well as the evaluator. A confidence taken from the **live server** path
  (`decide(..., calibration=artifact)` → `calibrated` sidecar) is a **different code path**: not the
  artifact of record as applied offline, not comparable to P5's A1/A2 numbers, and must not be mixed
  into the reported Δ. If the owner wants server-side calibration measured, that is a **separate arm
  with its own hash pin and comparability caveat** — never a silent substitution.
- The implementing lane fixes the filename and records its sha256 in the manifest; the **contract**
  is what this card freezes.

## 4. Metrics and denominators

### 4.1 Formulas (frozen)

For a set S and a scoring rule that produces a calibrated confidence `c` and correctness `y ∈ {0,1}`
per row:

- **ECE(S)** = Σ_b (|B_b|/|S|) · |mean(y∈B_b) − mean(c∈B_b)| over **10 equal-width bins** on [0,1],
  bins with zero rows contributing 0 (the artifact's own definition — `spec/calibration_tools.py:220`).
- **Brier(S)** = (1/|S|) · Σ (c_i − y_i)².
- **Log-loss(S)** = −(1/|S|) · Σ [ y_i·ln c_i + (1−y_i)·ln(1−c_i) ], with `c` clipped to
  `[1e-6, 1−1e-6]` before the log (clip value frozen here; the clip is recorded in the output).
- **Accuracy(S)** = (1/|S|) · Σ y_i.
- **Transfer penalty** Δ(S) = metric(**artifact unchanged**, S) − metric(**T_i**, S), per metric.
  Positive Δ means the artifact is worse than a set-specific fit on that set.

### 4.2 Denominators and exclusions

- Denominator for every metric is the **held-out rows of that set** (`|S|`), never fit rows, never
  rows whose decode failed. A row that fails to decode is **excluded and counted**: the report
  states `decoded / attempted / excluded` per set, and a set with **>2 % excluded rows** is
  **inconclusive**, not a pass and not a fail.
- No post-hoc subsetting beyond the declared restriction (umpire `design/W9-TRANSFER.md` §Guardrails).
- **Every set is reported.** No set is dropped for being inconvenient (§6.3).

### 4.3 Sizing

From the existing rows' paired-bootstrap half-width **h**, total rows `n ≈ 180 × (h/2)²`
(`ctxvm/reports/RR-P5CAL-20261110.md` §Verdict 2): h=4 → ≈**720**; h=6 → ≈**1,620**. The half-width
used must be computed from the **fit-side** rows under this card's own code and quoted in the
result; the two values above are the planning figures. With K ≥ 5 sets, rows are spread evenly
across sets (a set with fewer held-out rows than the per-set floor of §3.2.5 is not evaluable and
is reported as **not run**, with its absence counted against the corpus).

### 4.4 Intervals

- **Within a set**: percentile bootstrap over that set's rows, n=2000, seed=42 (the repo's existing
  constants).
- **Across sets (the headline interval)**: **cluster bootstrap over the label sets** — resample sets
  with replacement, K clusters, n=2000, seed=42, and recompute the aggregate Δ from the resampled
  per-set records. The resampled unit is the **set**, never the row.
- **Small-cluster caveat, stated up front**: with K = 5 clusters the cluster interval is fragile —
  it is driven by 5 resampled numbers. The card therefore requires **per-set point estimates and
  intervals to be published next to the aggregate**, and names the aggregate interval as
  **supporting**, with the **per-set** results as the primary evidence (§6.1). The owner may set a
  higher floor for K (§9 Q3).
- Every reported interval is a percentile interval with its n and seed; no interval is reported
  without them.

## 5. What is compared against what (the decision-relevant contrasts)

| contrast | meaning | direction |
|---|---|---|
| artifact vs **raw top probability**, per set | is the artifact still *better* than no calibration on a new set? | artifact must not be **worse** beyond the margin |
| artifact vs **T_i** (within-set fit), per set | how much does the artifact *lose* against a set-specific fit? | the **transfer penalty** Δ; the ±2 pt margin applies here |
| aggregate Δ across sets | the headline number | with the cluster interval |

Both contrasts are reported. A set where the artifact beats the raw confidence but loses to a
set-specific fit is the expected shape of a transfer that works imperfectly; it is reported as such
and is not averaged away.

## 6. Decision rule

### 6.1 Primary (proposed; requires owner ratification)

**PASS (transfer holds)** iff, for the **primary metric** (Brier; log-loss as the co-primary
robustness metric, ECE secondary):

1. the **cluster-bootstrap 95 % interval** for the aggregate Δ has its **upper bound ≤ +0.02**
   (the frozen margin, **0.02 absolute in the metric's own units**; on the ECE scale this is the
   ±2-point margin inherited from P5 — `ctxvm/reports/RR-P5CAL-20261110.md:60` — and on Brier/log-loss
   scales it is the same numeric constant in that metric's units, **not** a "2-point" quantity) — i.e.
   the artifact loses **at most** the margin against a set-specific fit, and
2. **no single set** has a point-estimate Δ above **+0.04** (twice the margin), and
3. the artifact is **not worse than the raw top probability** beyond the margin on any set
   (condition 1 applied per set), and
4. **all** K sets are evaluated and reported (no set excluded, no set dropped).

**FAIL (transfer does not hold)** iff the aggregate interval's **lower bound > +0.02** (the
degradation is larger than the margin at the interval's lower end), or if the artifact is worse than
raw beyond the margin on any set.

**INCONCLUSIVE** otherwise: the interval straddles the margin, or a set is not evaluable, or
condition 2/3/4 fails. **INCONCLUSIVE is not a PASS**, and the transfer claim is not shipped on an
inconclusive result (§6.4).

### 6.2 The change from the inherited rule, stated plainly

The inherited W9 rule is a **non-inferiority** shape: *"material degradation iff ΔECE > +0.02 **and**
the paired 95 % interval excludes 0; no detectable degradation iff the interval includes 0"*. Under
that shape, the P5 probe's own point estimates — A1 **+4.7** points, A2 **+1.9** points
(`ctxvm/reports/RR-P5CAL-20261110.md` §Verdict 1) — would have been reported as "no detectable
degradation", with A1's point estimate **already exceeding** the 2-point margin the design wanted
excluded. "No detectable degradation" is a statement about **power**, not about equivalence.
§6.1 replaces it with an **equivalence-bound** rule (upper bound inside the margin), which is the
shape the metric's decision supports. **This is a change to a frozen design and is flagged as
requiring owner ratification** (§9 Q1).

### 6.3 No selective disclosure

Every arm, every set, and every excluded row is reported, including sets that fail and rows
excluded for decode failure. Retracting or omitting a set is not available to this card. A result
that is only publishable after dropping a set is not publishable.

### 6.4 What ships on each outcome

| outcome | what may be said | what may not be said |
|---|---|---|
| PASS | "calibrated confidence fit on umpire's corpus is **equivalent within the frozen margin (0.02 absolute in each metric's own units; 2 points on the ECE scale)** to a set-specific fit across K new label sets, with the per-set records published" | no guarantee beyond the tested sets/domains/model/seed; not a correctness guarantee; no production claim |
| FAIL | "the artifact does **not** transfer to new label sets at this margin; the measured penalty is X (interval …)" | no "no detectable degradation" wording; no null claim |
| INCONCLUSIVE | "the test could not separate transfer from degradation at this n" | no transfer claim, and no claim that transfer failed |

The caller sentence stays **proposed-only** until the owner ratifies it, and it changes only on a
PASS (`ctxvm/reports/RR-P5CAL-20261110.md` §Verdict 3).

## 7. Stop, failure and deviation rules

- **Budget cap:** CPU-only, no monetary spend, no rented GPU. The capture cost is a **wall-clock**
  figure (W9 measured ≈18 min/arm at ≈12 s/decision on the pinned CPU runner); the cap is the
  owner's (§9 Q4). Any arm that would exceed it stops and is reported as not run.
- **Abort on drift:** any change to the pin, seed, template hash, runner hash, evaluator hash, or a
  corpus hash voids the run. A new run starts from a new corpus freeze and a new manifest.
- **Abort on censoring:** the evaluator must score every held-out row of every set. If any part of
  the per-call record is capped or truncated, the affected set is reported **not run** (this is the
  failure mode recorded in `ctxvm/reports/RR-OMISSIONANSWER-20261113.md` §1.2 for the sidecar).
- **Deviations:** any departure from this card is recorded as a deviation **with its reason** in the
  result report, before the next run; the rule is not adjusted after the fact (umpire `AGENTS.md`
  law 4). A deviation that touches a threshold, a margin, a metric, or an exclusion invalidates the
  run.
- **Negative result is a result** (umpire `AGENTS.md` law 5): a FAIL or INCONCLUSIVE is reported
  with the same prominence as a PASS, with the effect size and the interval actually obtained. The
  experiment is not extended to chase significance.
- **Corpus freeze discipline:** the manifest is written and hashed **before** the first decode; the
  result report quotes the manifest hash.

## 8. What this cannot show

- **Domain transfer beyond the new sets.** If the new sets share the fit corpus's domain, the result
  is a label-set result, not a domain result, and is reported that way.
- **Above the sampling limit.** With K = 5 sets, only a degradation larger than the margin is
  detectable; a smaller true degradation may be invisible. The report states the detectable floor.
- **Anything about a stronger model, a different grammar, or logprob-based calibration.** Different
  arm family, still owner-gated on spend.
- **Anything about the artifact's fit corpus** being representative; it is one project-authored
  corpus on one pin/seed/machine.
- **Not a correctness guarantee and not a safety claim** of any kind.

## 9. Owner decisions requested (blocking before any run)

1. **Q1 — the decision rule.** Ratify §6.1 (equivalence bound, with per-set results primary) as the
   rule, or keep the inherited non-inferiority shape of §6.2. Ratify the margin **per metric**: the
   ECE arm's 0.02 absolute is the inherited P5 margin; the Brier/log-loss arms' 0.02 absolute is this
   card's proposal and is **not** derived from any P5 measurement. *Recommendation: §6.1* — the inherited
   rule would have labelled the existing A1 point estimate (+4.7 pt, outside the ±2 pt margin) as
   "no detectable degradation".
2. **Q2 — the corpus.** Who authors the ≥5 new label sets, at what cost, on what authoring
   independence rule, and whether authoring happens in umpire or outside it. *This is the binding
   constraint on G3: without it the card cannot be executed.*
3. **Q3 — the set floor and the interval's role.** Keep K ≥ 5, or set a higher floor; confirm that
   per-set results are primary and the cluster interval is supporting.
4. **Q4 — the capture budget.** Wall-clock cap and who runs the pinned server (the model server is
   the owner's to run and does not survive a reboot).
5. **Q5 — placement and ratification.** Confirm this card's path in umpire `design/` and ratify the
   date; then G3's *Done when* is satisfiable.
   **ANSWER (2026-12-04, owner):** placement confirmed (umpire `design/`); the card's date stays
   2026-12-02; ratification recorded in `design/W9-G3-RATIFICATION-20261204.md` and in
   `ctxvm/reports/RR-G3D19-DECISIONSET-20261203.md`. Q1–Q4 answered as recorded there.

## 10. Receipts (private paths only)

- Corpus manifest + hashes: `calibration/g3/` (to be created; hash quoted in the result report).
- Verdict JSON: `calibration/g3/verdict.json`.
- Result report: `reports/RR-W9G3-<date>.md` (umbrella house convention: `reports/RR-<CARD>-<date>.md`, umpire `AGENTS.md:59,108`; shape matches `RR-W9TRANSFER-20261101.md`/`RR-W9DESIGN-20261101.md`, name unchanged) — with the per-set table, the
  intervals, the deviations, and the outcome word from §6.1.
- Gate: `bash tools/run-ci.sh` → `ALL GATES GREEN`.
- Ledger row: `reports/LOG.md` (append-only) and a day-file section, both per umpire `AGENTS.md` §6.

## 11. Claim ceiling

No cost, paging-quality, model-quality, determinism, availability, redaction or safety claim. The
only determinism asserted anywhere in this work is **page-table derivation** (byte-identical
derivation across machines), never model output. A PASS licenses exactly the sentence in §6.4 and
nothing wider.

# Labelling worksheet — G3 held-out label set

One row per message. Fill `text` and `gold`; leave `notes` empty unless the policy needed a judgement
call — then say **why**, in the policy's terms, not in the model's terms. This worksheet is the
**authoring input**: `calibration/make_corpus_g3.py build` reads the same content from the set's
`authoring.json` (the worksheet is the human-readable side of it).

## Rules that make the set usable

1. **Blind.** No model output, confidence or artifact behaviour may be consulted while labelling. If you
   have seen any, say so in the independence attestation — the tag changes, not the labels.
2. **Policy first.** The label definitions and the tie-breaks are written in `policy.md` **before** the
   first row is labelled. If a row does not fit the policy, it is **excluded and counted** — not
   relabelled later.
3. **The vocabulary is the set's own** (2–5 labels), and the label *names* must be disjoint from the fit
   corpus's `billing, other, sales, technical` unless the definition differs (and then the policy says so).
4. **One population.** The rows come from the population named in the policy; they are not re-labelled
   messages from another set, and they are disjoint from the fit corpus by id and content hash.
5. **Rows are single-line ASCII, unique, and non-empty** — the builder enforces this and refuses the set
   otherwise (the same rule the existing corpora follow).
6. **The held-out part carries every reported number**; the fit part is used only for the within-set
   fit T_i and is never scored.

## Counts the builder expects

| item | value |
|---|---|
| sets | 5 (Q3 floor); more is welcome if the rows come with them |
| held-out rows per set | ≥ 100 (Q3's coupling; below that a set is **not evaluable**) |
| fit:held-out ratio | 2:1 (Q2 D5) — the builder's default |
| rows per label | balanced within the set; the builder splits per label |
| total rows per set at 2:1 and 144 held-out | 432 (2,160 corpus-wide; Q4 cap 2,200 decisions) |

## Worksheet

| id | text | gold | notes (policy tie-break, or "excluded: reason") |
|---|---|---|---|
| r0001 |  |  |  |
| r0002 |  |  |  |
| r0003 |  |  |  |
| … |  |  |  |

## Before the freeze, the author confirms

- [ ] the policy was written before the first label was assigned
- [ ] no model output was consulted while labelling
- [ ] every row's label follows the policy, or the row is excluded and counted
- [ ] the rows are unique, single-line ASCII and disjoint from the fit corpus and the other sets
- [ ] the population and its known limitations are written in `policy.md`
- [ ] the independence tag is set honestly, and the attestation date is filled

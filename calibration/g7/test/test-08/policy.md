# Set policy — test-08 (test)

## Label vocabulary

`sign`, `negotiate`, `terminate`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: terminate > negotiate > sign. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic contract step text (G7 candidate test-08); clear cues with occasional neutral context and hedged variants; agent-assisted authored under owner ratification; single-author ceiling declared

- synthetic template-generated text; not a sample of any real deployment population
- three-label vocabulary, uniform arity, Q1 pairwise-distinct first-character initials
- single-author, agent-assisted authoring; A4 provenance is visible, not verified
- English-only, ASCII rows
- candidate may be screened out before the freeze (clear regime)

## Authorship and independence

kapitaali <teppo@kapitaali.com>

none (no second reviewer; blind-single-author)

Independence tag: `blind-single-author`

Blind to the artifact's calibrated output: `True`

2026-12-22

## Split and check subset

- Role: `test`
- Split ratio: 1:2 fit:held-out
- Counts: `{"test": 576, "train": 288}`
- Per label: `{"negotiate": {"test": 192, "train": 96}, "sign": {"test": 192, "train": 96}, "terminate": {"test": 192, "train": 96}}`
- Per-set seed: `20261529` (root seed `20261222`)
- Check subset: 36 rows (12 per label) from the fit partition, frozen in check.json

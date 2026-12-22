# Set policy — fit-16 (fit)

## Label vocabulary

`award`, `bid`, `vet`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: award > bid > vet. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic tender decision text (G7 candidate fit-16); fresh replacement: all rows of the lowest-priority label carry a higher-priority conflicting cue (F-hard/mixed target); agent-assisted authored under owner ratification; single-author ceiling declared

- synthetic template-generated text; not a sample of any real deployment population
- three-label vocabulary, uniform arity, Q1 pairwise-distinct first-character initials
- single-author, agent-assisted authoring; A4 provenance is visible, not verified
- English-only, ASCII rows
- candidate may be screened out before the freeze (hard_rank2_all regime)

## Authorship and independence

kapitaali <teppo@kapitaali.com>

none (no second reviewer; blind-single-author)

Independence tag: `blind-single-author`

Blind to the artifact's calibrated output: `True`

2026-12-22

## Split and check subset

- Role: `fit`
- Split ratio: all-fit
- Counts: `{"test": 0, "train": 432}`
- Per label: `{"award": {"test": 0, "train": 144}, "bid": {"test": 0, "train": 144}, "vet": {"test": 0, "train": 144}}`
- Per-set seed: `20261635` (root seed `20261222`)
- Check subset: none (fit domain)

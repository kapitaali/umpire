# Set policy — fit-09 (fit)

## Label vocabulary

`feature`, `polish`, `retire`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: retire > polish > feature. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic content review text (G7 candidate fit-09); mixed target: indirect cue slots 2-3 with lighter hedged fallbacks; agent-assisted authored under owner ratification; single-author ceiling declared

- synthetic template-generated text; not a sample of any real deployment population
- three-label vocabulary, uniform arity, Q1 pairwise-distinct first-character initials
- single-author, agent-assisted authoring; A4 provenance is visible, not verified
- English-only, ASCII rows
- candidate may be screened out before the freeze (mixed_hedged_light regime)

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
- Per label: `{"feature": {"test": 0, "train": 144}, "polish": {"test": 0, "train": 144}, "retire": {"test": 0, "train": 144}}`
- Per-set seed: `20261544` (root seed `20261222`)
- Check subset: none (fit domain)

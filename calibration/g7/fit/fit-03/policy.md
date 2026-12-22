# Set policy — fit-03 (fit)

## Label vocabulary

`honor`, `inspect`, `void`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: void > inspect > honor. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic warranty claim text (G7 candidate fit-03); clear cues with occasional neutral context and hedged variants; agent-assisted authored under owner ratification; single-author ceiling declared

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

- Role: `fit`
- Split ratio: all-fit
- Counts: `{"test": 0, "train": 432}`
- Per label: `{"honor": {"test": 0, "train": 144}, "inspect": {"test": 0, "train": 144}, "void": {"test": 0, "train": 144}}`
- Per-set seed: `20261538` (root seed `20261222`)
- Check subset: none (fit domain)

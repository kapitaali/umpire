# Set policy — fit-05 (fit)

## Label vocabulary

`pay`, `dispute`, `withhold`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: withhold > dispute > pay. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic invoice routing text (G7 candidate fit-05); moderate regime with neutral context, hedged cues and some mixed rows; agent-assisted authored under owner ratification; single-author ceiling declared

- synthetic template-generated text; not a sample of any real deployment population
- three-label vocabulary, uniform arity, Q1 pairwise-distinct first-character initials
- single-author, agent-assisted authoring; A4 provenance is visible, not verified
- English-only, ASCII rows
- candidate may be screened out before the freeze (moderate regime)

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
- Per label: `{"dispute": {"test": 0, "train": 144}, "pay": {"test": 0, "train": 144}, "withhold": {"test": 0, "train": 144}}`
- Per-set seed: `20261540` (root seed `20261222`)
- Check subset: none (fit domain)

# Set policy — val-05

## Label vocabulary

`promote`, `coach`, `dismiss`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: dismiss > coach > promote. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic personnel review decision text (G6 candidate val-05); mixed regime with conflicting cues on a third of rows (mixed-regime validation candidate); agent-assisted authored under owner authorization; single-author ceiling declared

- synthetic template-generated text; not a sample of any real deployment population
- three-label vocabulary, uniform arity, Q1 pairwise-distinct first-character initials
- single-author, agent-assisted authoring; A4 provenance is visible, not verified
- English-only, ASCII rows
- candidate may be screened out before the freeze (mixed3 regime)

## Authorship and independence

kapitaali <teppo@kapitaali.com>

none (no second reviewer; blind-single-author)

Independence tag: `blind-single-author`

Blind to the artifact's calibrated output: `True`

2026-12-19

# Set policy — test-12

## Label vocabulary

`approve-expense`, `query-expense`, `reject-expense`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: reject-expense > query-expense > approve-expense. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic expense-report disposition text (G6 candidate test-12); clear single-cue rows with occasional neutral context and hedged cues; agent-assisted authored under owner authorization; single-author ceiling declared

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

2026-12-19

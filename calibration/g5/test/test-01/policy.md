# Set policy — test-01

## Label vocabulary

`reassure`, `diagnose`, `close`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: diagnose > close > reassure. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic customer-support disposition text (G5 candidate test-01); moderate regime with neutral context, hedged cues and some higher-priority mixed rows; agent-assisted authored under owner authorization; single-author ceiling declared

- synthetic template-generated text; not a sample of any real deployment population
- three-label vocabulary, uniform arity
- single-author, agent-assisted authoring; A4 provenance is visible, not verified
- English-only, ASCII rows
- candidate may be screened out before the freeze (moderate regime)

## Authorship and independence

kapitaali <teppo@kapitaali.com>

none (no second reviewer; blind-single-author)

Independence tag: `blind-single-author`

Blind to the artifact's calibrated output: `True`

2026-12-14

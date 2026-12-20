# Set policy — val-24

## Label vocabulary

`charge`, `waive`, `refund`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: refund > waive > charge. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic fee decision request text (G6 candidate val-24); mixed-regime replacement candidate: unseen indirect paraphrase cues (slots 2-3) on main rows with rare hedged fallback rows; agent-assisted authored under owner authorization; single-author ceiling declared

- synthetic template-generated text; not a sample of any real deployment population
- three-label vocabulary, uniform arity, Q1 pairwise-distinct first-character initials
- single-author, agent-assisted authoring; A4 provenance is visible, not verified
- English-only, ASCII rows
- candidate may be screened out before the freeze (mixed_indirect regime)

## Authorship and independence

kapitaali <teppo@kapitaali.com>

none (no second reviewer; blind-single-author)

Independence tag: `blind-single-author`

Blind to the artifact's calibrated output: `True`

2026-12-19

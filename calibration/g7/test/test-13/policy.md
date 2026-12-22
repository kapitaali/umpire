# Set policy — test-13 (test)

## Label vocabulary

`shortlist`, `waitlist`, `dismiss`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: dismiss > waitlist > shortlist. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic application screen text (G7 candidate test-13); harder regime with frequent neutral context, hedged cues and higher-priority mixed rows; agent-assisted authored under owner ratification; single-author ceiling declared

- synthetic template-generated text; not a sample of any real deployment population
- three-label vocabulary, uniform arity, Q1 pairwise-distinct first-character initials
- single-author, agent-assisted authoring; A4 provenance is visible, not verified
- English-only, ASCII rows
- candidate may be screened out before the freeze (hard regime)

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
- Per label: `{"dismiss": {"test": 192, "train": 96}, "shortlist": {"test": 192, "train": 96}, "waitlist": {"test": 192, "train": 96}}`
- Per-set seed: `20261534` (root seed `20261222`)
- Check subset: 36 rows (12 per label) from the fit partition, frozen in check.json

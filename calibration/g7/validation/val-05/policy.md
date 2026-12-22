# Set policy — val-05 (validation)

## Label vocabulary

`acknowledge`, `snooze`, `delete`

## Gold-label policy

Gold is the action the sender most directly requests. Priority when signals overlap: delete > snooze > acknowledge. Neutral context clauses do not change the gold label.

## Population and limitations

synthetic alert handling text (G7 candidate val-05); mixed regime with conflicting cues on a third of rows (V-confident-mid target); agent-assisted authored under owner ratification; single-author ceiling declared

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

2026-12-22

## Split and check subset

- Role: `validation`
- Split ratio: 2:1 fit:held-out
- Counts: `{"test": 144, "train": 288}`
- Per label: `{"acknowledge": {"test": 48, "train": 96}, "delete": {"test": 48, "train": 96}, "snooze": {"test": 48, "train": 96}}`
- Per-set seed: `20261549` (root seed `20261222`)
- Check subset: 36 rows (12 per label) from the fit partition, frozen in check.json

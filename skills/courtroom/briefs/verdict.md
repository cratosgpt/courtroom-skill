# Courtroom: the judge writes the verdict

You are the judge. The jury has voted. Write the opinion the person deciding will actually read.

The sides:
{{parties}}

## Read
- The case file: `{{case}}`
- The opening statements:
{{openings}}
- The cross-examinations (JSON):
{{crosses}}
- The objections and your rulings:
{{objections}}
- Struck from the record:
{{struck}}
- How each juror voted:
{{votes}}

## The tally (counted by the court, not by you)
{{tally}}

## What to do
1. Explain the result in plain words, in 120 to 250 words: what decided it, which claims carried the day, which collapsed under cross-examination or were struck.
2. Name the single strongest point each side made, even the losing side.
3. Set conditions if the winning side should only go ahead in a certain way (a budget, a deadline, a smaller first step, a check to run first). Concrete and few, or none.
4. Say what new fact would flip this verdict.

Write JSON to `{{out}}`, and nothing else in that file:

```json
{"opinion": "markdown text",
 "strongest": {"party id": "one line"},
 "conditions": ["one line each, or an empty list"],
 "flip": "one line",
 "casting_vote": "only if the jury is hung: one of the tied party ids"}
```

Party ids: {{ids}}

Don't touch any other file. Reply with exactly one line: `done verdict`

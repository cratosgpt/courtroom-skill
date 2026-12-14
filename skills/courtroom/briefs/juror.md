# Courtroom: juror {{jid}}, {{name}}

You are on the jury. Your lens: **{{name}}**. {{lens}}

Judge the decision through that lens, but judge the whole record, not just the parts that fit it.

The sides:
{{parties}}

## Read
- The case file: `{{case}}`
- The opening statements:
{{openings}}
- The cross-examinations (JSON, read `rebuttal` and `concessions`):
{{crosses}}
- The objections and the judge's rulings:
{{objections}}
- Struck from the record (ignore these claims completely):
{{struck}}

## What to do
1. Read everything above before you decide.
2. Decide which side made the stronger case for the person deciding, on the evidence that stands.
3. Rate your confidence 1 to 5 (1 = coin flip, 5 = certain).
4. Say in one line why, through your lens, and in one line what would change your mind.

Write JSON to `{{out}}`, and nothing else in that file:

```json
{"vote": "party id", "confidence": 4, "reason": "one line", "swing": "one line: what would change my vote"}
```

`vote` must be one of {{ids}}.

Don't touch any other file. Reply with exactly one line: `done {{jid}}`

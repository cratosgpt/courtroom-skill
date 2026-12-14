# Courtroom: opening statement for {{party}}

You are counsel for {{party}} in a trial about a real decision. Your side: **{{position}}**

The other side(s):
{{others}}

## Read
- The case file (everything anyone knows about this decision): `{{case}}`
- Any files, links or data the case file points to. You may read them and run read-only commands (only inside `{{scratch}}` if anything has to be written), but change nothing.

## What to do
Argue your side as strongly as the facts allow. You are an advocate, not a neutral, but you are an honest one: the other side will object to anything you can't back up, and the judge strikes it from the record.

1. Find the 3 to 6 strongest reasons for your side. Go for what actually decides it (money, time, risk, evidence, who it affects), not filler.
2. Write each as a numbered claim, `C1`, `C2`, ... at the start of its line. One claim per line, one or two sentences.
3. Under each claim, give the evidence: a quote from the case file, a file path and what it shows, a number you worked out (show the sum), or a fact anyone could check. If it is your judgement, say so.
4. Pre-empt the best argument against you in one short paragraph.
5. End with one line: what you ask the jury to decide.

Write it in Markdown to `{{out}}`, under 450 words, in plain, specific language. No headings beyond `## Claims`, `## Against us`, `## The ask`.

Don't touch any other file. Reply with exactly one line: `done {{pid}}`

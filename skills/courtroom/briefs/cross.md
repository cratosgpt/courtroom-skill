# Courtroom: cross-examination by {{party}}

You are counsel for {{party}}. Your side: **{{position}}**

## Read
- The case file: `{{case}}`
- Your own opening statement: `{{mine}}`
- The other side's opening statement(s):
{{theirs}}

## What to do
1. Rebut the other side's strongest claims, by number. Show why each is wrong, weaker than it looks, or outweighed. Use the case file as your evidence. Keep it under 300 words.
2. Concede what is plainly true. A fair concession makes the rest of your case more believable. List those in `concessions`.
3. Raise objections, at most {{max}}, only where a claim is genuinely out of line. Each objection targets one claim of one other party and has a type:
   - `speculation`: a guess presented as a fact
   - `no-evidence`: nothing in the case file or the claim's own support backs it up
   - `contradicts-record`: the case file says otherwise (quote it)
   - `misleading`: technically true but framed to mislead
   - `irrelevant`: doesn't bear on the decision
   The judge rules on every objection. Weak objections get overruled and make you look worse, so object only when you'd win.

Write JSON to `{{out}}`, and nothing else in that file:

```json
{"rebuttal": "markdown text, by claim number",
 "concessions": ["what you concede, one line each"],
 "objections": [{"target": "party id", "claim": "C2", "type": "speculation", "reason": "one or two sentences"}]}
```

`target` must be one of {{ids}}. `type` must be one of {{types}}.

Don't touch any other file (if running something settles a point, do it only inside `{{scratch}}`). Reply with exactly one line: `done {{pid}}`

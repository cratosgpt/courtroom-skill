---
name: courtroom
description: >-
  Put an idea on trial before you act on it. Two sub-agent lawyers argue it: the
  prosecution says it's a bad idea, the defence says it's a good one (or one
  counsel per option, for "A or B or C"). They open with numbered claims,
  cross-examine each other and raise objections; the judge rules on every
  objection and strikes what can't be backed up; a jury of sub-agents, each with
  a different lens (the accountant, future you, the customer, the risk
  officer...), votes; the court counts the votes; the judge writes the verdict,
  its conditions and what would flip it. Use when the user says "courtroom",
  "put it on trial", asks whether an idea, plan, PR or purchase is a good idea,
  or is torn between options and wants it stress-tested.
argument-hint: "[--jury N | --quick] [--option A --option B ...] [--model M] [--jury-model M] [--judge-model M] [--max-calls C] [--seed S] <the decision>"
---

# courtroom

For decisions that deserve more than one opinion. Instead of asking Claude "is this a good idea?" and getting a polite yes, you hold a trial: one side argues for, one side argues against, every claim has to survive objections, and a jury that looks at it from different angles decides. **You are the clerk. You never argue, vote or judge, and you never read the sides' arguments before the verdict.**

What the user typed after `/courtroom`: `$ARGUMENTS`
If that is blank, or still reads like a placeholder, take the decision from the conversation.

## The tool

All bookkeeping goes through `courtroom.py` in this skill's folder. Use the "Base directory for this skill" line Claude Code printed above this skill:

```bash
python3 "<base directory>/courtroom.py" <command>
```

Below, `COURT` means exactly that. State lives in `.courtroom/<case>/state.json` in the current directory, and every command finds the latest case through `.courtroom/LATEST`.

## Step 1: size it, and get a yes if nobody asked

| flag | meaning |
| --- | --- |
| `--jury N` | N jurors (1 to 24). Default 12. |
| `--quick` | 5 jurors. |
| `--option X` | Give 2 to 5 times for "which one?" trials: one counsel per option. Without it, the trial is for/against. |
| `--model M` | Model for counsel: `haiku`, `sonnet`, `opus` or `inherit` (default: what the user is running). |
| `--jury-model M` | Model for the jurors. Default `haiku`, a jury of cheap models. |
| `--judge-model M` | Model for the judge. Default: same as `--model`. |
| `--max-calls C` | Budget: refuse a trial that needs more sub-agent calls. |
| `--seed S` | Same jurors again. Default random, and recorded. |

Run `COURT plan` with the same flags. A for/against trial with 12 jurors is 18 sub-agent calls; `--quick` is 11.

- **The user asked for it** (typed `/courtroom`, said "put it on trial"): say in one line how big it is ("2 lawyers, 12 jurors, 18 sub-agent calls") and start.
- **It fired because the user asked "is this a good idea?"** and never mentioned a trial: ask once before spending anything. Offer the full court, `--quick`, or a plain answer from you. Wait.

Every sub-agent writes one file into `.courtroom/`. In the default permission mode that is one approval per file, so suggest accept-edits mode (Shift+Tab) first. Don't change the user's settings yourself.

## Step 2: write the case file (this decides the result)

Sub-agents can't see this conversation. Everything the lawyers, jurors and judge know is in the case file, so write `.courtroom/case.md` to stand on its own:
- First line: the decision as a question, in the user's words ("Should I quit my job to make videos full time?").
- Every fact the user gave anywhere in the conversation: numbers, deadlines, constraints, what they've tried, what they're afraid of, what they want.
- The context a stranger would need: absolute paths of files that matter (a PR: the repo path and the exact `git diff` command), pasted data, links.
- What's still unknown. Don't fill gaps with guesses: the lawyers should argue about the gaps, not be fooled by them.

Keep it neutral. Don't tell the court what you think.

## Step 3: open the case

```bash
COURT init --case-file .courtroom/case.md [--option A --option B] [--jury N | --quick] [--seed S]
```

## Step 4: the trial

Repeat until `next` says the trial is over:

1. `COURT next` says the phase: opening statements, cross-examination, rulings, deliberation, verdict.
2. `COURT prompts` writes every brief for that phase and prints one JSON line per job: `wave`, `job`, `model`, `brief`, `out`.
3. Launch the jobs with the Agent tool (called Task in older versions), **one sub-agent per job, up to 10 in parallel in a single message**. Each prompt is exactly: `Read <brief> and do exactly what it says. Reply with one line only.` Use the general-purpose agent type. If a job's `model` isn't `inherit`, pass it on that Agent call (`model: "haiku"`). Add nothing to the prompt and don't read the output files.
4. **Wait until every sub-agent of the phase has replied.** Never run `collect` while one is still working.
5. `COURT collect`. If it lists jobs, launch only those again with the same briefs, then `collect` again. A juror who keeps failing can be recorded by hand: `COURT record j03 --vote defence --confidence 3 --reason "..."`.

Keep the user posted with one short line per phase ("Cross-examination: 4 objections raised", "Rulings: 2 sustained", "The jury voted 8-4"). `COURT status` has the numbers. If the conversation is compacted mid-trial, `COURT next` picks it up from the state file.

## Step 5: the verdict

`COURT verdict --report` prints the result as JSON and writes `transcript.md` in the case folder. Then tell the user, in this order:

1. **The verdict**, big and plain: `GUILTY` (bad idea, don't), `NOT GUILTY` (go ahead), `NOT GUILTY, WITH CONDITIONS`, or `OPTION N WINS` with the option's text. Then the vote ("8-4"), and say so if the jury was hung and the judge decided.
2. The judge's opinion, from `opinion_file` (`opinion` field), in full.
3. The conditions, if any, as a short list, and what would flip the verdict.
4. The strongest point from each side, including the loser's.
5. The objections the judge sustained (claims struck because they couldn't be backed up).
6. Where the full record is: `transcript.md` and the case folder under `.courtroom/`.

If the verdict means changing their project, show the change and ask before applying it. Sub-agents never touch the project; only `.courtroom/` is written.

## Rules
- The case file is the only evidence. If a fact isn't in it, the court never hears it.
- Never argue, vote, judge or soften the verdict yourself. The court decides, and a GUILTY verdict is said plainly.
- Never skip a phase. Offer `--quick` instead.
- The jury's vote is counted by the tool, not by the judge.

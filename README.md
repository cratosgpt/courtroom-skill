# The Courtroom skill

Put your idea on trial before you bet on it. One Claude Code skill. Free, MIT, no signup, no API key, nothing to connect.

Ask Claude "is this a good idea?" and you usually get a polite yes. `/courtroom` holds a trial instead:
1. Two sub-agent lawyers argue it. **The prosecution** says it's a bad idea. **The defence** says it's a good one. Each opens with numbered claims and the evidence behind them.
2. They cross-examine each other, concede what's true, and **object** to anything that's a guess, unsupported, misleading or off the point.
3. **The judge rules** on every objection. Sustained claims are struck from the record.
4. **A jury** of sub-agents votes. Every juror judges through a different lens: the accountant, future you, the customer, the risk officer, the scientist, the grandparent and more.
5. The court counts the votes, and the judge writes **the verdict**: GUILTY (don't), NOT GUILTY (go), or NOT GUILTY WITH CONDITIONS. It also gives the strongest point each side made and what new fact would flip it.

Torn between options instead? Give it `--option` two to five times and every option gets its own lawyer.

**It never touches your files.** Every sub-agent writes inside `.courtroom/`, and you get the full transcript.

## Install

Paste this into Claude Code:

```
https://github.com/cratosgpt/courtroom-skill

Install this skill, then confirm /courtroom works.
```

Or copy the folder yourself:

```bash
git clone https://github.com/cratosgpt/courtroom-skill.git
cp -r courtroom-skill/skills/courtroom ~/.claude/skills/
```

Or as a plugin:

```
/plugin marketplace add cratosgpt/courtroom-skill
/plugin install courtroom-skill@courtroom-skill
```

As a plugin it shows up as `/courtroom-skill:courtroom`; copy the folder if you want plain `/courtroom`.

It needs **Claude Code** (it launches sub-agents) and Python 3.8+. Nothing to pip install.

## Use it

```
/courtroom should I quit my job to make videos full time?
/courtroom --quick is it worth rewriting our backend in Rust?
/courtroom is this PR safe to merge? (repo at ~/code/app, git diff main)
/courtroom --option "Hook A: ..." --option "Hook B: ..." --option "Hook C: ..." which hook should I post?
/courtroom --model sonnet --jury-model haiku should we raise prices 20%?
```

Tell it everything you know about the decision first: numbers, deadlines, what you're afraid of. The court only hears what's in the case file Claude writes for it, and the lawyers argue about the gaps.

| flag | what it does |
| --- | --- |
| `--jury N` | N jurors, 1 to 24. Default 12. |
| `--quick` | 5 jurors. |
| `--option X` | 2 to 5 times: a "which one?" trial, one lawyer per option. |
| `--model M` | The lawyers' model: `haiku`, `sonnet`, `opus`. Default: the model you're on. |
| `--jury-model M` | The jurors' model. Default `haiku`: a jury of cheap models. |
| `--judge-model M` | The judge's model. Default: same as the lawyers. |
| `--max-calls C` | A budget. Refuses a trial that needs more sub-agent calls and tells you the jury size that fits. |
| `--seed S` | The same jurors again. |

## What it costs

Each sub-agent call is a full Claude Code sub-agent, roughly 60K tokens with its setup. `plan` prints the numbers before anything is spent.

| trial | sub-agent calls | about |
| --- | --- | --- |
| for/against, 12 jurors (default) | 18 | 1.1M tokens |
| for/against, 7 jurors | 13 | 0.8M tokens |
| for/against, `--quick` (5 jurors) | 11 | 0.7M tokens |
| 3 options, `--quick` | 13 | 0.8M tokens |
| for/against, 1 juror | 7 | 0.4M tokens |

That's 2 openings, 2 cross-examinations, 1 set of rulings (skipped when nobody objects), one call per juror and 1 verdict. Jurors run on Haiku by default, so most of a trial is cheap. `--quick` with `--model haiku` is the cheapest full trial.

## A real trial

[examples/post-both-takes.md](examples/post-both-takes.md) is a full transcript, run with `--quick` on Haiku: should a creator post two near-identical takes of the same reel? The defence lost four claims to sustained objections, the jury voted 5-0, and the verdict came with two conditions.

## How it works

`skills/courtroom/courtroom.py` does the bookkeeping: it deals the jurors, writes every sub-agent's brief, checks every output, numbers the objections, counts the votes and writes the transcript. The Claude session running the skill is only the clerk: it launches the sub-agents and never argues, votes or judges.

A few rules are enforced in code, not left to the models:
- **Objections must be real.** An objection has to target an existing claim of another side, name one of five types (speculation, no-evidence, contradicts-record, misleading, irrelevant) and give a reason. Anything else is thrown out. Each side gets at most 5.
- **Struck means struck.** Jurors and the judge are told exactly which claims were sustained against and must ignore them.
- **The jury decides.** Votes are counted by the tool. The judge explains the verdict and sets conditions but can't change the result. Only a hung jury gives the judge a casting vote.
- **Nothing is lost.** Every brief, statement, objection, ruling and vote is kept in `.courtroom/<case>/`. An unreadable output is deleted and that one job is re-run. If the conversation gets compacted mid-trial, `next` picks it up from the state file.

## The fine print

- The court only knows the case file. A trial is as good as the facts in it: if a number or a constraint never made it in, nobody argued about it.
- A verdict is a structured second opinion, not legal, financial or medical advice. For anything high-stakes, read the transcript, not just the verdict.
- Juror lenses make the jury disagree in useful ways; they are not real people or experts.
- The lawyers argue from the case file and anything it points to. They can read files and run read-only commands for evidence, and they never change your project.

## Files

```
skills/courtroom/
  SKILL.md          what Claude does when you run /courtroom
  courtroom.py      the bookkeeping: state, briefs, validation, tally, transcript (standard library only)
  jurors.json       24 juror lenses, dealt at random (seeded)
  briefs/           the brief each sub-agent gets: opening, cross, rulings, juror, verdict
tests/              12 tests: full trials with stand-in sub-agents, objection rules, hung juries, budgets
examples/           a full transcript from a real run
```

Tests: `python3 -m unittest discover -s tests`

MIT licensed. By [@cratosgpt](https://github.com/cratosgpt).

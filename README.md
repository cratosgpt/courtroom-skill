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

A for/against trial with 12 jurors is 18 sub-agent calls: 2 openings, 2 cross-examinations, 1 set of rulings, 12 jurors, 1 verdict. `--quick` is 11. Each call is a full Claude Code sub-agent, roughly 60K tokens with its setup, so `--quick` with Haiku is the cheap way to run it. `plan` prints the numbers before anything is spent.

## A real trial

[examples/post-both-takes.md](examples/post-both-takes.md) is a full transcript, run with `--quick` on Haiku: should a creator post two near-identical takes of the same reel? The defence lost four claims to sustained objections, the jury voted 5-0, and the verdict came with two conditions.

## How it works

`skills/courtroom/courtroom.py` does the bookkeeping: it deals the jurors, writes every sub-agent's brief, checks every output (a malformed objection is thrown out, an unreadable vote is re-run), numbers the objections, counts the votes and writes the transcript. The Claude session running the skill is only the clerk: it launches the sub-agents and never argues, votes or judges. The jury's result is counted in code, so the judge can explain the verdict but can't change it. A hung jury is the only time the judge decides.

Tests: `python3 -m unittest discover -s tests`

MIT licensed. By [@cratosgpt](https://github.com/cratosgpt).

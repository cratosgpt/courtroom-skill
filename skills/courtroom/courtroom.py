#!/usr/bin/env python3
"""Courtroom: the bookkeeping behind the /courtroom Claude Code skill. Standard library only.

Put an idea on trial. Two sub-agent lawyers argue it: the prosecution says it's a bad idea, the
defence says it's a good one (or, with --option, one counsel per option). Each side opens with
numbered claims, then cross-examines the other and raises objections. The judge rules on every
objection (sustained claims are struck from the record), a jury of sub-agents with different
lenses votes, this tool counts the votes, and the judge writes the verdict and its conditions.

The orchestrating Claude session never argues, votes or judges. It runs this tool, launches the
jobs it lists, and calls `collect`. All state lives in .courtroom/<case>/state.json.

    python3 courtroom.py plan [--jury N | --quick] [--option A --option B ...]
    python3 courtroom.py init --case-file case.md [--option A --option B ...] [--jury N | --quick]
                              [--model M] [--jury-model M] [--judge-model M] [--seed S] [--max-calls C]
    python3 courtroom.py next          # what to do now
    python3 courtroom.py prompts       # write the briefs for the current phase, list the jobs in waves
    python3 courtroom.py collect       # check the outputs of the current phase and move on
    python3 courtroom.py record j03 --vote defence --confidence 3 --reason "..."   # a juror by hand
    python3 courtroom.py status
    python3 courtroom.py verdict [--report]
"""
import argparse
import datetime
import json
import math
import os
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_JURY = 12
QUICK_JURY = 5
MAX_JURY = 24  # one distinct juror card each
WAVE = 10
MAX_OBJECTIONS = 5  # per party
MODELS = ("inherit", "haiku", "sonnet", "opus")
OBJECTION_TYPES = ("speculation", "no-evidence", "contradicts-record", "misleading", "irrelevant")
PHASES = ("opening", "cross", "rulings", "jury", "verdict", "done")
TOKENS_PER_CALL = 60_000  # measured on Colosseum: a Claude Code sub-agent call, mostly harness setup


def base_dir():
    return Path(os.environ.get("COURTROOM_DIR", ".courtroom")).resolve()


# ------------------------------------------------------------------------------------------ parties
def make_parties(options):
    if not options:
        return [
            {"id": "prosecution", "label": "The Prosecution", "verdict": "GUILTY",
             "position": "This is a bad idea. Don't do it (or not like this)."},
            {"id": "defence", "label": "The Defence", "verdict": "NOT GUILTY",
             "position": "This is a good idea. Do it."},
        ]
    if not 2 <= len(options) <= 5:
        raise SystemExit("give between 2 and 5 --option values")
    return [{"id": f"counsel-{i + 1}", "label": f"Counsel for option {i + 1}",
             "verdict": f"OPTION {i + 1} WINS", "option": o,
             "position": f"Choose option {i + 1}: {o}"} for i, o in enumerate(options)]


def deal_jurors(n, rng):
    cards = json.loads((HERE / "jurors.json").read_text())
    if not 1 <= n <= min(MAX_JURY, len(cards)):
        raise SystemExit(f"the jury must have between 1 and {min(MAX_JURY, len(cards))} jurors")
    picked = rng.sample(range(len(cards)), n)
    return [{"id": f"j{i + 1:02d}", **cards[c]} for i, c in enumerate(picked)]


def plan_calls(parties, jury):
    """openings + cross-examinations + objection rulings (at most 1) + jurors + verdict."""
    return {"opening": parties, "cross": parties, "rulings": 1, "jury": jury, "verdict": 1,
            "total": 2 * parties + jury + 2}


def jury_size(a):
    if getattr(a, "quick", False):
        return QUICK_JURY
    return a.jury if a.jury else DEFAULT_JURY


def cmd_plan(a):
    n = len(make_parties(a.option))
    j = jury_size(a)
    p = plan_calls(n, j)
    toks = p["total"] * TOKENS_PER_CALL
    if a.max_calls and p["total"] > a.max_calls:
        fit = a.max_calls - 2 * n - 2
        hint = f" A jury of {fit} fits." if fit >= 1 else " Even a jury of one does not fit."
        raise SystemExit(f"this trial needs {p['total']} sub-agent calls, over the budget of {a.max_calls}.{hint}")
    print(f"parties: {n}  jury: {j}")
    for k in ("opening", "cross", "rulings", "jury", "verdict"):
        print(f"  {k:<8} {p[k]:>3} call(s)")
    print(f"total: {p['total']} sub-agent calls (at most; no objections means no rulings call), "
          f"about {toks / 1e6:.1f}M tokens")


# ------------------------------------------------------------------------------------------ state
def run_dir():
    b = base_dir()
    latest = b / "LATEST"
    if not latest.exists():
        raise SystemExit("no case yet: run `init` first")
    return b / latest.read_text().strip()


def load():
    d = run_dir()
    return d, json.loads((d / "state.json").read_text())


def save(d, st):
    tmp = d / "state.json.tmp"
    tmp.write_text(json.dumps(st, indent=2))
    tmp.replace(d / "state.json")


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:40] or "case"


def cmd_init(a):
    case = Path(a.case_file)
    if not case.exists() or not case.read_text().strip():
        raise SystemExit(f"case file missing or empty: {case}")
    for m in (a.model, a.jury_model, a.judge_model):
        if m and m not in MODELS:
            raise SystemExit(f"unknown model {m!r}: use one of {', '.join(MODELS)}")
    parties = make_parties(a.option)
    n = jury_size(a)
    calls = plan_calls(len(parties), n)["total"]
    if a.max_calls and calls > a.max_calls:
        raise SystemExit(f"this trial needs {calls} sub-agent calls, over the budget of {a.max_calls}: run `plan`")
    seed = a.seed if a.seed is not None else random.randrange(1, 10**6)
    rng = random.Random(seed)
    jurors = deal_jurors(n, rng)
    b = base_dir()
    b.mkdir(parents=True, exist_ok=True)
    first = case.read_text().strip().splitlines()[0].lstrip("# ").strip()
    name = datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + slug(first)
    d, k = b / name, 2
    while d.exists():  # two cases opened in the same second
        d, k = b / f"{name}-{k}", k + 1
    name = d.name
    (d / "record").mkdir(parents=True)
    (d / "case.md").write_text(case.read_text())
    st = {
        "version": 1, "name": name, "seed": seed, "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "mode": "options" if a.option else "binary", "parties": parties, "jurors": jurors,
        "model": a.model or "inherit", "jury_model": a.jury_model or "haiku",
        "judge_model": a.judge_model or a.model or "inherit",
        "phase": "opening", "objections": [], "rulings": {}, "votes": {}, "verdict": None, "calls": 0,
        "dropped_objections": 0,
    }
    save(d, st)
    (b / "LATEST").write_text(name)
    print(f"case opened: {d}")
    print(f"parties: {', '.join(p['label'] for p in parties)}  jury: {n}  seed: {seed}")
    print(f"models: counsel {st['model']}, jury {st['jury_model']}, judge {st['judge_model']}")
    print(f"at most {calls} sub-agent calls. Next: `prompts`")


# ------------------------------------------------------------------------------------------ briefs
def fill(template, **kw):
    text = (HERE / "briefs" / template).read_text()
    for k, v in kw.items():
        text = text.replace("{{" + k + "}}", str(v))
    left = re.findall(r"\{\{(\w+)\}\}", text)
    if left:
        raise SystemExit(f"brief {template} has unfilled fields: {left}")
    return text


def rec(d, name):
    return str((d / "record" / name).resolve())


def opening_path(d, pid):
    return rec(d, f"opening-{pid}.md")


def cross_path(d, pid):
    return rec(d, f"cross-{pid}.json")


def juror_path(d, jid):
    return rec(d, f"juror-{jid}.json")


def party_list(st, exclude=None):
    return "\n".join(f"- `{p['id']}` ({p['label']}): {p['position']}" for p in st["parties"] if p["id"] != exclude)


def objection_lines(st, with_rulings):
    if not st["objections"]:
        return "(no objections were raised)"
    out = []
    for o in st["objections"]:
        line = f"- {o['id']}: {o['by']} objects to {o['target']} claim {o['claim']} ({o['type']}): {o['reason']}"
        if with_rulings and o["id"] in st["rulings"]:
            r = st["rulings"][o["id"]]
            line += f"  RULING: {r['ruling'].upper()} ({r['reason']})"
        out.append(line)
    return "\n".join(out)


def struck_lines(st):
    struck = [o for o in st["objections"] if st["rulings"].get(o["id"], {}).get("ruling") == "sustained"]
    if not struck:
        return "(nothing was struck)"
    return "\n".join(f"- {o['target']} claim {o['claim']} (objection {o['id']}, {o['type']})" for o in struck)


def tally(st):
    counts = {p["id"]: 0 for p in st["parties"]}
    for v in st["votes"].values():
        counts[v["vote"]] += 1
    top = max(counts.values()) if counts else 0
    leaders = [pid for pid, c in counts.items() if c == top]
    return counts, leaders


def tally_text(st):
    counts, leaders = tally(st)
    label = {p["id"]: p["label"] for p in st["parties"]}
    lines = [f"- {label[pid]} (`{pid}`): {c} vote(s)" for pid, c in counts.items()]
    if len(leaders) == 1:
        lines.append(f"The jury finds for `{leaders[0]}`. That result stands: you write the opinion, you don't change it.")
    else:
        lines.append("The jury is HUNG between: " + ", ".join(f"`{x}`" for x in leaders)
                     + ". You must cast the deciding vote (`casting_vote`), one of those ids.")
    return "\n".join(lines)


def jobs_for(d, st):
    """(job id, brief text, output path, model) for the current phase."""
    case = str((d / "case.md").resolve())
    scratch = str((d / "scratch").resolve())
    ph = st["phase"]
    jobs = []
    openings = "\n".join(f"- {p['label']} (`{p['id']}`): `{opening_path(d, p['id'])}`" for p in st["parties"])
    crosses = "\n".join(f"- {p['label']} (`{p['id']}`): `{cross_path(d, p['id'])}`" for p in st["parties"])
    if ph == "opening":
        for p in st["parties"]:
            jobs.append((p["id"], fill("opening.md", case=case, party=p["label"], pid=p["id"], position=p["position"],
                                       others=party_list(st, p["id"]), out=opening_path(d, p["id"]), scratch=scratch),
                         opening_path(d, p["id"]), st["model"]))
    elif ph == "cross":
        for p in st["parties"]:
            theirs = "\n".join(f"- {q['label']} (`{q['id']}`): `{opening_path(d, q['id'])}`"
                               for q in st["parties"] if q["id"] != p["id"])
            ids = ", ".join(f"`{q['id']}`" for q in st["parties"] if q["id"] != p["id"])
            jobs.append((p["id"], fill("cross.md", case=case, party=p["label"], pid=p["id"], position=p["position"],
                                       mine=opening_path(d, p["id"]), theirs=theirs, ids=ids,
                                       types=", ".join(f"`{t}`" for t in OBJECTION_TYPES), max=MAX_OBJECTIONS,
                                       out=cross_path(d, p["id"]), scratch=scratch),
                         cross_path(d, p["id"]), st["model"]))
    elif ph == "rulings":
        ids = ", ".join(o["id"] for o in st["objections"])
        jobs.append(("rulings", fill("rulings.md", case=case, openings=openings, objections=objection_lines(st, False),
                                     ids=ids, out=rec(d, "rulings.json"), scratch=scratch),
                     rec(d, "rulings.json"), st["judge_model"]))
    elif ph == "jury":
        ids = ", ".join(f"`{p['id']}`" for p in st["parties"])
        for j in st["jurors"]:
            jobs.append((j["id"], fill("juror.md", case=case, name=j["name"], lens=j["lens"], parties=party_list(st),
                                       openings=openings, crosses=crosses, objections=objection_lines(st, True),
                                       struck=struck_lines(st), ids=ids, jid=j["id"], out=juror_path(d, j["id"]),
                                       scratch=scratch),
                         juror_path(d, j["id"]), st["jury_model"]))
    elif ph == "verdict":
        votes = "\n".join(f"- {j['id']} ({j['name']}): {st['votes'][j['id']]['vote']}, confidence "
                          f"{st['votes'][j['id']]['confidence']}/5: {st['votes'][j['id']]['reason']}"
                          for j in st["jurors"] if j["id"] in st["votes"])
        jobs.append(("verdict", fill("verdict.md", case=case, parties=party_list(st), openings=openings, crosses=crosses,
                                     objections=objection_lines(st, True), struck=struck_lines(st), votes=votes,
                                     tally=tally_text(st), ids=", ".join(f"`{p['id']}`" for p in st["parties"]),
                                     out=rec(d, "verdict.json"), scratch=scratch),
                     rec(d, "verdict.json"), st["judge_model"]))
    return jobs


def cmd_prompts(a):
    d, st = load()
    if st["phase"] == "done":
        print("the trial is over: run `verdict`")
        return
    jobs = jobs_for(d, st)
    bd = d / "briefs" / st["phase"]
    bd.mkdir(parents=True, exist_ok=True)
    (d / "scratch").mkdir(exist_ok=True)
    for jid, text, _, _ in jobs:
        (bd / f"{jid}.md").write_text(text)
    models = sorted({m for *_, m in jobs})
    print(f"phase: {st['phase']}  jobs: {len(jobs)}  waves of {WAVE}: {math.ceil(len(jobs) / WAVE)}")
    if models != ["inherit"]:
        print("sub-agent model: " + ", ".join(models) + "  (pass each job's model on its Agent call: model: \"<model>\")")
    print("Launch one sub-agent per job, up to the wave size in parallel. Prompt for each, word for word:")
    print("    Read <brief> and do exactly what it says. Reply with one line only.")
    for i, (jid, _, out, model) in enumerate(jobs):
        print(json.dumps({"wave": i // WAVE + 1, "job": jid, "model": model,
                          "brief": str((bd / f"{jid}.md").resolve()), "out": out}))


# ------------------------------------------------------------------------------------------ collect
CLAIM_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?\s*C(\d+)\b", re.M)


def claims_in(path):
    return sorted({int(n) for n in CLAIM_RE.findall(Path(path).read_text())})


def read_json(path):
    try:
        text = Path(path).read_text().strip()
        if text.startswith("```"):
            text = re.sub(r"^```\w*\s*|\s*```$", "", text)
        return json.loads(text)
    except (OSError, ValueError):
        return None


def norm_claim(c):
    m = re.search(r"(\d+)", str(c))
    return f"C{int(m.group(1))}" if m else None


def check_opening(path):
    p = Path(path)
    if not p.exists():
        return "missing"
    if len(p.read_text().strip()) < 200:
        return "too short"
    if not claims_in(path):
        return "no numbered claims (C1, C2, ...)"
    return None


def check_cross(st, pid, path):
    data = read_json(path)
    if data is None:
        return "missing or not valid JSON", None
    if not isinstance(data.get("rebuttal"), str) or not data["rebuttal"].strip():
        return "no rebuttal", None
    if not isinstance(data.get("objections", []), list):
        return "objections must be a list", None
    return None, data


def gather_objections(d, st, crosses):
    """Number every valid objection O1, O2, ... in party order. Invalid ones are dropped and counted."""
    ids = {p["id"] for p in st["parties"]}
    claims = {p["id"]: {f"C{n}" for n in claims_in(opening_path(d, p["id"]))} for p in st["parties"]}
    out, dropped = [], 0
    for p in st["parties"]:
        kept = 0
        for o in crosses[p["id"]].get("objections", []):
            if not isinstance(o, dict):
                dropped += 1
                continue
            target, claim, typ = o.get("target"), norm_claim(o.get("claim")), str(o.get("type", "")).lower()
            reason = str(o.get("reason", "")).strip()
            if target not in ids or target == p["id"] or claim not in claims[target] \
                    or typ not in OBJECTION_TYPES or not reason or kept >= MAX_OBJECTIONS:
                dropped += 1
                continue
            kept += 1
            out.append({"id": f"O{len(out) + 1}", "by": p["id"], "target": target, "claim": claim,
                        "type": typ, "reason": reason})
    return out, dropped


def check_rulings(st, path):
    data = read_json(path)
    if data is None or not isinstance(data.get("rulings"), list):
        return "missing or not valid JSON", None
    got = {}
    for r in data["rulings"]:
        if isinstance(r, dict) and r.get("id") and str(r.get("ruling", "")).lower() in ("sustained", "overruled"):
            got[r["id"]] = {"ruling": str(r["ruling"]).lower(), "reason": str(r.get("reason", "")).strip()}
    need = [o["id"] for o in st["objections"]]
    miss = [i for i in need if i not in got]
    if miss:
        return "no ruling for " + ", ".join(miss), None
    return None, {i: got[i] for i in need}


def check_vote(st, path):
    data = read_json(path)
    ids = [p["id"] for p in st["parties"]]
    if data is None:
        return "missing or not valid JSON", None
    if data.get("vote") not in ids:
        return f"vote must be one of {ids}", None
    try:
        conf = int(data.get("confidence"))
    except (TypeError, ValueError):
        return "confidence must be 1-5", None
    if not 1 <= conf <= 5:
        return "confidence must be 1-5", None
    return None, {"vote": data["vote"], "confidence": conf, "reason": str(data.get("reason", "")).strip(),
                  "swing": str(data.get("swing", "")).strip()}


def check_verdict(st, path):
    data = read_json(path)
    if data is None:
        return "missing or not valid JSON", None
    if not isinstance(data.get("opinion"), str) or len(data["opinion"].strip()) < 80:
        return "opinion missing or too short", None
    _, leaders = tally(st)
    if len(leaders) > 1 and data.get("casting_vote") not in leaders:
        return f"hung jury: casting_vote must be one of {leaders}", None
    return None, data


def advance(st, phase):
    st["phase"] = phase
    print(f"next phase: {phase}" + ("" if phase == "done" else ". Run `prompts`."))


def cmd_collect(a):
    d, st = load()
    ph = st["phase"]
    if ph == "done":
        print("the trial is over: run `verdict`")
        return
    problems = []
    if ph == "opening":
        for p in st["parties"]:
            err = check_opening(opening_path(d, p["id"]))
            if err:
                problems.append((p["id"], err))
        if not problems:
            st["calls"] += len(st["parties"])
            advance(st, "cross")
    elif ph == "cross":
        crosses = {}
        for p in st["parties"]:
            err, data = check_cross(st, p["id"], cross_path(d, p["id"]))
            if err:
                problems.append((p["id"], err))
            else:
                crosses[p["id"]] = data
        if not problems:
            st["calls"] += len(st["parties"])
            st["objections"], st["dropped_objections"] = gather_objections(d, st, crosses)
            print(f"objections raised: {len(st['objections'])}"
                  + (f" ({st['dropped_objections']} malformed or over the limit, dropped)" if st["dropped_objections"] else ""))
            advance(st, "rulings" if st["objections"] else "jury")
    elif ph == "rulings":
        err, rulings = check_rulings(st, rec(d, "rulings.json"))
        if err:
            problems.append(("rulings", err))
        else:
            st["calls"] += 1
            st["rulings"] = rulings
            s = sum(1 for r in rulings.values() if r["ruling"] == "sustained")
            print(f"rulings: {s} sustained, {len(rulings) - s} overruled")
            advance(st, "jury")
    elif ph == "jury":
        for j in st["jurors"]:
            if j["id"] in st["votes"]:
                continue
            err, vote = check_vote(st, juror_path(d, j["id"]))
            if err:
                problems.append((j["id"], err))
            else:
                st["votes"][j["id"]] = vote
                st["calls"] += 1
        if not problems:
            counts, leaders = tally(st)
            print("votes: " + ", ".join(f"{k} {v}" for k, v in counts.items()) + ("  (hung)" if len(leaders) > 1 else ""))
            advance(st, "verdict")
    elif ph == "verdict":
        err, data = check_verdict(st, rec(d, "verdict.json"))
        if err:
            problems.append(("verdict", err))
        else:
            st["calls"] += 1
            st["verdict"] = data
            advance(st, "done")
    outs = {jid: out for jid, _, out, _ in jobs_for(d, st)} if ph != "done" and problems else {}
    for jid, err in problems:
        f = Path(outs.get(jid, ""))
        if outs.get(jid) and f.suffix == ".json" and f.exists():
            f.unlink()  # unreadable or invalid: delete so the re-run starts clean
    save(d, st)
    if problems:
        print("not done yet. Launch these jobs again with the same briefs, then `collect`:")
        for jid, err in problems:
            print(f"  {jid}: {err}")
        sys.exit(2)


def cmd_record(a):
    d, st = load()
    if st["phase"] != "jury":
        raise SystemExit("`record` sets a juror's vote by hand, during the jury phase only")
    if a.job not in {j["id"] for j in st["jurors"]}:
        raise SystemExit(f"no juror {a.job}")
    if a.vote not in {p["id"] for p in st["parties"]}:
        raise SystemExit("vote must be a party id: " + ", ".join(p["id"] for p in st["parties"]))
    if not 1 <= a.confidence <= 5:
        raise SystemExit("confidence must be 1-5")
    Path(juror_path(d, a.job)).write_text(json.dumps({"vote": a.vote, "confidence": a.confidence,
                                                      "reason": a.reason, "swing": ""}))
    print(f"recorded {a.job}: {a.vote}. Run `collect` when every juror is in.")


# ------------------------------------------------------------------------------------------ status / verdict
def cmd_next(a):
    d, st = load()
    ph = st["phase"]
    msg = {
        "opening": "Opening statements: each counsel argues its side with numbered claims.",
        "cross": "Cross-examination: each counsel rebuts the others and raises objections.",
        "rulings": f"Rulings: the judge rules on {len(st['objections'])} objection(s).",
        "jury": f"Deliberation: {len(st['jurors'])} jurors read the record and vote.",
        "verdict": "Verdict: the judge writes the opinion on the jury's result.",
        "done": "The trial is over. Run `verdict --report`.",
    }[ph]
    print(f"phase: {ph}. {msg}" + ("" if ph == "done" else " Run `prompts`, launch every job, wait for all, then `collect`."))


def cmd_status(a):
    d, st = load()
    counts, _ = tally(st)
    print(json.dumps({"case": st["name"], "phase": st["phase"], "parties": [p["id"] for p in st["parties"]],
                      "jury": len(st["jurors"]), "objections": len(st["objections"]),
                      "sustained": sum(1 for r in st["rulings"].values() if r["ruling"] == "sustained"),
                      "votes": counts if st["votes"] else {}, "calls_so_far": st["calls"]}, indent=2))


def result(d, st):
    if st["phase"] != "done":
        raise SystemExit("no verdict yet: run `next`")
    counts, leaders = tally(st)
    v = st["verdict"]
    winner = leaders[0] if len(leaders) == 1 else v["casting_vote"]
    party = {p["id"]: p for p in st["parties"]}
    conditions = [str(c) for c in v.get("conditions", []) if str(c).strip()]
    label = party[winner]["verdict"]
    if st["mode"] == "binary" and winner == "defence" and conditions:
        label = "NOT GUILTY, WITH CONDITIONS"
    sustained = [o for o in st["objections"] if st["rulings"].get(o["id"], {}).get("ruling") == "sustained"]
    confs = [x["confidence"] for x in st["votes"].values()]
    return {
        "case": st["name"], "verdict": label, "winner": winner, "winner_label": party[winner]["label"],
        "option": party[winner].get("option"), "hung": len(leaders) > 1,
        "votes": counts, "jury": len(st["jurors"]),
        "mean_confidence": round(sum(confs) / len(confs), 1) if confs else None,
        "objections": len(st["objections"]), "sustained": [f"{o['id']}: {o['target']} {o['claim']} ({o['type']})" for o in sustained],
        "conditions": conditions, "flip": v.get("flip", ""), "strongest": v.get("strongest", {}),
        "opinion_file": str((d / "record" / "verdict.json").resolve()),
        "transcript": str((d / "transcript.md").resolve()), "calls": st["calls"], "seed": st["seed"],
    }


def write_transcript(d, st, res):
    party = {p["id"]: p for p in st["parties"]}
    L = [f"# Courtroom transcript: {st['name']}", "", "## The case", "", (d / "case.md").read_text().strip(), ""]
    L += ["## Opening statements", ""]
    for p in st["parties"]:
        L += [f"### {p['label']}: {p['position']}", "", Path(opening_path(d, p["id"])).read_text().strip(), ""]
    L += ["## Cross-examination", ""]
    for p in st["parties"]:
        data = read_json(cross_path(d, p["id"])) or {}
        L += [f"### {p['label']}", "", str(data.get("rebuttal", "")).strip(), ""]
        for c in data.get("concessions", []) or []:
            L.append(f"- Concedes: {c}")
        L.append("")
    L += ["## Objections", ""]
    for o in st["objections"]:
        r = st["rulings"].get(o["id"], {})
        L.append(f"- **{o['id']}** {party[o['by']]['label']} objects to {party[o['target']]['label']} {o['claim']} "
                 f"({o['type']}): {o['reason']} **{r.get('ruling', '').upper()}**: {r.get('reason', '')}")
    if not st["objections"]:
        L.append("None raised.")
    L += ["", "## The jury", "", "| juror | lens | vote | confidence | reason |", "| --- | --- | --- | --- | --- |"]
    for j in st["jurors"]:
        v = st["votes"].get(j["id"], {})
        L.append(f"| {j['id']} | {j['name']} | {v.get('vote', '')} | {v.get('confidence', '')}/5 | {v.get('reason', '')} |")
    v = st["verdict"]
    L += ["", f"## Verdict: {res['verdict']}", "", v["opinion"].strip(), ""]
    if res["conditions"]:
        L += ["**Conditions:**", ""] + [f"- {c}" for c in res["conditions"]] + [""]
    if res["flip"]:
        L += [f"**What would change the verdict:** {res['flip']}", ""]
    (d / "transcript.md").write_text("\n".join(L))


def cmd_verdict(a):
    d, st = load()
    res = result(d, st)
    if a.report:
        write_transcript(d, st, res)
    print(json.dumps(res, indent=2))


# ------------------------------------------------------------------------------------------ cli
def main(argv=None):
    ap = argparse.ArgumentParser(prog="courtroom.py", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def sizing(p):
        g = p.add_mutually_exclusive_group()
        g.add_argument("--jury", type=int)
        g.add_argument("--quick", action="store_true")
        p.add_argument("--option", action="append", default=[])
        p.add_argument("--max-calls", type=int)

    p = sub.add_parser("plan")
    sizing(p)
    p = sub.add_parser("init")
    sizing(p)
    p.add_argument("--case-file", required=True)
    p.add_argument("--model")
    p.add_argument("--jury-model")
    p.add_argument("--judge-model")
    p.add_argument("--seed", type=int)
    for name in ("next", "prompts", "collect", "status"):
        sub.add_parser(name)
    p = sub.add_parser("record")
    p.add_argument("job")
    p.add_argument("--vote", required=True)
    p.add_argument("--confidence", type=int, default=3)
    p.add_argument("--reason", default="")
    p = sub.add_parser("verdict")
    p.add_argument("--report", action="store_true")
    a = ap.parse_args(argv)
    {"plan": cmd_plan, "init": cmd_init, "next": cmd_next, "prompts": cmd_prompts, "collect": cmd_collect,
     "record": cmd_record, "status": cmd_status, "verdict": cmd_verdict}[a.cmd](a)


if __name__ == "__main__":
    main()

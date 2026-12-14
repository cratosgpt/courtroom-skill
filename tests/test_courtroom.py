"""Tests for courtroom.py: full trials with stand-in sub-agents, plus the objection, tally and budget rules."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "courtroom"))
import courtroom as C  # noqa: E402

OPENING = """## Claims
C1. The savings cover nine months of rent and food, per the case file.
Evidence: the case file says $14,000 saved and $1,500 a month spent.
C2. Two sponsors already asked for rates, so income can start in month one.
Evidence: case file, "two brands emailed asking for my rates".
C3. Everyone who goes full time doubles their views within a month.
Evidence: my judgement.
## Against us
The job is stable income. But the runway covers the risk.
## The ask
Find for our side.
"""


def run(*args):
    buf = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(buf):
        try:
            C.main(list(args))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            if not isinstance(e.code, int) and e.code:
                buf.write(str(e.code))
    return code, buf.getvalue()


def jobs(out):
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


class Trial(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["COURTROOM_DIR"] = str(Path(self.tmp.name) / ".courtroom")
        self.case = Path(self.tmp.name) / "case.md"
        self.case.write_text("# Should I quit my job to make videos full time?\n\n$14,000 saved, $1,500 a month. "
                             "Two brands emailed asking for my rates.")

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("COURTROOM_DIR", None)

    # stand-in sub-agents ------------------------------------------------------------------
    def phase(self, writer):
        code, out = run("prompts")
        self.assertEqual(code, 0, out)
        js = jobs(out)
        for j in js:
            self.assertTrue(Path(j["brief"]).exists())
            self.assertNotIn("{{", Path(j["brief"]).read_text())
            text = writer(j)
            if text is not None:
                Path(j["out"]).write_text(text)
        return js

    def objection(self, target, claim="C3", typ="speculation"):
        return {"target": target, "claim": claim, "type": typ, "reason": "No evidence for this beyond a hunch."}

    def run_trial(self, votes, objections=True, casting=None, conditions=()):
        self.phase(lambda j: OPENING)
        self.assertEqual(run("collect")[0], 0)

        def cross(j):
            other = "defence" if j["job"] == "prosecution" else "prosecution"
            obs = [self.objection(other)] if objections else []
            return json.dumps({"rebuttal": f"C1 is overstated by {other}.", "concessions": ["C2 is true."],
                               "objections": obs})
        self.phase(cross)
        code, out = run("collect")
        self.assertEqual(code, 0, out)
        if objections:
            self.phase(lambda j: json.dumps({"rulings": [{"id": "O1", "ruling": "sustained", "reason": "a guess"},
                                                         {"id": "O2", "ruling": "overruled", "reason": "fine"}]}))
            self.assertEqual(run("collect")[0], 0)
        it = iter(votes)
        self.phase(lambda j: json.dumps({"vote": next(it), "confidence": 4, "reason": "runway", "swing": "debt"}))
        self.assertEqual(run("collect")[0], 0)
        v = {"opinion": "The defence showed nine months of runway and real sponsor interest. " * 3,
             "strongest": {"prosecution": "Stable income.", "defence": "Runway."},
             "conditions": list(conditions), "flip": "If the sponsors fall through."}
        if casting:
            v["casting_vote"] = casting
        self.phase(lambda j: json.dumps(v))
        code, out = run("collect")
        self.assertEqual(code, 0, out)
        code, out = run("verdict", "--report")
        self.assertEqual(code, 0, out)
        return json.loads(out)

    # tests --------------------------------------------------------------------------------
    def test_full_binary_trial(self):
        run("init", "--case-file", str(self.case), "--quick", "--seed", "7")
        res = self.run_trial(["defence", "defence", "prosecution", "defence", "prosecution"])
        self.assertEqual(res["verdict"], "NOT GUILTY")
        self.assertEqual(res["votes"], {"prosecution": 2, "defence": 3})
        self.assertEqual(len(res["sustained"]), 1)
        self.assertIn("C3", res["sustained"][0])
        self.assertEqual(res["calls"], 2 + 2 + 1 + 5 + 1)
        t = Path(res["transcript"]).read_text()
        for bit in ("## Opening statements", "SUSTAINED", "OVERRULED", "| j01 |", "## Verdict: NOT GUILTY"):
            self.assertIn(bit, t)

    def test_conditions_label_and_guilty(self):
        run("init", "--case-file", str(self.case), "--quick", "--seed", "1")
        res = self.run_trial(["defence"] * 4 + ["prosecution"], conditions=["Keep the job for 3 months first."])
        self.assertEqual(res["verdict"], "NOT GUILTY, WITH CONDITIONS")
        run("init", "--case-file", str(self.case), "--quick", "--seed", "2")
        res = self.run_trial(["prosecution"] * 3 + ["defence"] * 2)
        self.assertEqual(res["verdict"], "GUILTY")

    def test_no_objections_skips_rulings(self):
        run("init", "--case-file", str(self.case), "--quick")
        res = self.run_trial(["defence"] * 5, objections=False)
        self.assertEqual(res["objections"], 0)
        self.assertEqual(res["calls"], 2 + 2 + 5 + 1)

    def test_hung_jury_needs_casting_vote(self):
        run("init", "--case-file", str(self.case), "--jury", "4")
        self.phase(lambda j: OPENING)
        run("collect")
        self.phase(lambda j: json.dumps({"rebuttal": "no", "objections": []}))
        run("collect")
        it = iter(["defence", "prosecution", "defence", "prosecution"])
        self.phase(lambda j: json.dumps({"vote": next(it), "confidence": 3, "reason": "r"}))
        code, out = run("collect")
        self.assertIn("hung", out)
        self.phase(lambda j: json.dumps({"opinion": "x" * 100}))
        code, out = run("collect")
        self.assertEqual(code, 2)
        self.assertIn("casting_vote", out)
        self.phase(lambda j: json.dumps({"opinion": "x" * 100, "casting_vote": "prosecution"}))
        self.assertEqual(run("collect")[0], 0)
        res = json.loads(run("verdict")[1])
        self.assertTrue(res["hung"])
        self.assertEqual(res["verdict"], "GUILTY")

    def test_options_mode(self):
        run("init", "--case-file", str(self.case), "--quick", "--option", "Hook A", "--option", "Hook B",
            "--option", "Hook C")
        js = self.phase(lambda j: OPENING)
        self.assertEqual([j["job"] for j in js], ["counsel-1", "counsel-2", "counsel-3"])
        run("collect")
        self.phase(lambda j: json.dumps({"rebuttal": "r", "objections": []}))
        run("collect")
        it = iter(["counsel-2", "counsel-2", "counsel-1", "counsel-3", "counsel-2"])
        self.phase(lambda j: json.dumps({"vote": next(it), "confidence": 5, "reason": "r"}))
        run("collect")
        self.phase(lambda j: json.dumps({"opinion": "y" * 100}))
        run("collect")
        res = json.loads(run("verdict")[1])
        self.assertEqual(res["verdict"], "OPTION 2 WINS")
        self.assertEqual(res["option"], "Hook B")

    def test_bad_objections_are_dropped(self):
        run("init", "--case-file", str(self.case), "--quick")
        self.phase(lambda j: OPENING)
        run("collect")

        def cross(j):
            me = j["job"]
            other = "defence" if me == "prosecution" else "prosecution"
            return json.dumps({"rebuttal": "r", "objections": [
                self.objection(other),                      # fine
                self.objection(me),                         # objects to itself
                self.objection(other, claim="C9"),          # no such claim
                self.objection(other, typ="rude"),          # unknown type
                {"target": other, "claim": "C1", "type": "irrelevant", "reason": ""},  # no reason
            ] + [self.objection(other, "C1", "misleading")] * 6})  # over the limit of 5
        self.phase(cross)
        code, out = run("collect")
        self.assertEqual(code, 0, out)
        st = json.loads((C.run_dir() / "state.json").read_text())
        self.assertEqual(len(st["objections"]), 2 * C.MAX_OBJECTIONS)
        self.assertEqual([o["id"] for o in st["objections"]][:2], ["O1", "O2"])

    def test_invalid_output_is_deleted_and_rerun(self):
        run("init", "--case-file", str(self.case), "--quick")
        self.phase(lambda j: OPENING if j["job"] == "prosecution" else "too short")
        code, out = run("collect")
        self.assertEqual(code, 2)
        self.assertIn("defence: too short", out)
        self.phase(lambda j: OPENING)
        self.assertEqual(run("collect")[0], 0)
        self.phase(lambda j: "not json" if j["job"] == "defence" else json.dumps({"rebuttal": "r"}))
        code, out = run("collect")
        self.assertEqual(code, 2)
        self.assertFalse(Path(C.cross_path(C.run_dir(), "defence")).exists())

    def test_vote_validation_and_record(self):
        run("init", "--case-file", str(self.case), "--jury", "3")
        self.phase(lambda j: OPENING)
        run("collect")
        self.phase(lambda j: json.dumps({"rebuttal": "r"}))
        run("collect")
        self.phase(lambda j: json.dumps({"vote": "defence", "confidence": 9}) if j["job"] == "j02"
                   else json.dumps({"vote": "defence", "confidence": 2, "reason": "r"}))
        code, out = run("collect")
        self.assertEqual(code, 2)
        self.assertIn("j02: confidence", out)
        code, out = run("record", "j02", "--vote", "prosecution", "--confidence", "3", "--reason", "by hand")
        self.assertEqual(code, 0, out)
        self.assertEqual(run("collect")[0], 0)
        st = json.loads((C.run_dir() / "state.json").read_text())
        self.assertEqual(st["votes"]["j02"]["vote"], "prosecution")

    def test_plan_and_budget(self):
        code, out = run("plan")
        self.assertIn("total: 18", out)
        code, out = run("plan", "--quick", "--option", "a", "--option", "b", "--option", "c")
        self.assertIn("total: 13", out)
        code, out = run("plan", "--max-calls", "10")
        self.assertNotEqual(code, 0)
        self.assertIn("A jury of 4 fits", out)

    def test_jurors_are_distinct_and_seeded(self):
        run("init", "--case-file", str(self.case), "--seed", "42")
        a = json.loads((C.run_dir() / "state.json").read_text())["jurors"]
        self.assertEqual(len({j["name"] for j in a}), 12)
        run("init", "--case-file", str(self.case), "--seed", "42")
        b = json.loads((C.run_dir() / "state.json").read_text())["jurors"]
        self.assertEqual([j["name"] for j in a], [j["name"] for j in b])

    def test_rejects_bad_input(self):
        self.assertNotEqual(run("init", "--case-file", "nope.md")[0], 0)
        self.assertNotEqual(run("init", "--case-file", str(self.case), "--model", "gpt")[0], 0)
        self.assertNotEqual(run("init", "--case-file", str(self.case), "--option", "only one")[0], 0)
        self.assertNotEqual(run("init", "--case-file", str(self.case), "--jury", "40")[0], 0)

    def test_fenced_json_is_accepted(self):
        run("init", "--case-file", str(self.case), "--jury", "1")
        self.phase(lambda j: OPENING)
        run("collect")
        self.phase(lambda j: "```json\n" + json.dumps({"rebuttal": "r"}) + "\n```")
        self.assertEqual(run("collect")[0], 0)


if __name__ == "__main__":
    unittest.main()

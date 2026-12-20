import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import braindance as b
from bd_papers import collect
from bd_runtime import Budget, Session, invoke
from bd_skills import SKILLS


class Test(unittest.TestCase):
    def test_mutations(self):
        for field in ("judge", "scores", "code", "provider", "tools"):
            with self.assertRaises(ValueError):
                b.edit(b.SEED, dict(field=field, value="override"))
        self.assertFalse(
            b.edit(b.SEED, dict(field="critique", value=False))["critique"]
        )

    def test_unverified(self):
        papers = [dict(id="P1", abstract="A sufficiently long and true quotation")]
        n = b.gate(
            dict(
                status="plausible",
                risks="r",
                comparisons=[dict(id="P1", quote="fabricated evidence")],
            ),
            papers,
        )
        self.assertEqual(n["status"], "unknown")
        self.assertFalse(n["comparisons"])
        self.assertEqual(
            b.score(
                dict(evidence=4, feasibility=4, falsifiability=4),
                n,
                dict(state="untested"),
            ),
            4,
        )

    def test_search(self):
        def ar(q, timeout):
            return [dict(title="Same", abstract="same source", url="u")]

        with (
            patch("bd_papers.arxiv", ar),
            patch("bd_papers.scholar", lambda q, t: ar(q, t)),
        ):
            x = collect(["one"], dict(cache={}, errors=[]), lambda: None, lambda: 2)
            self.assertEqual(len(x), 1)

    def test_external(self):
        def call(cmd, **kw):
            self.assertIn("--ephemeral", cmd)
            self.assertIn("read-only", cmd)
            self.assertNotIn("resume", cmd)
            self.assertEqual(list(Path(kw["cwd"]).iterdir()), [])
            Path(kw["cwd"], "answer.txt").write_text("{}")
            return type("P", (), dict(returncode=0))

        with patch("bd_runtime.subprocess.run", call):
            invoke("judge", "x", 10)

    def test_code(self):
        with tempfile.TemporaryDirectory() as d:
            s = Session(Path(d), 1, 1)
            with patch.object(
                s, "ask", return_value={"findings": [dict(file="a", line=7)]}
            ):
                with self.assertRaises(ValueError):
                    b.inspect_code(s, "x", {"a": "line"})

    def test_cycle(self):
        rows = [
            dict(
                id="P" + str(i),
                title=str(i),
                abstract="Real abstract evidence from source " + str(i),
                date="2026",
                url="x",
            )
            for i in range(2)
        ]
        responses = {
            "landscape": dict(queries=["VLA"]),
            "deep-research": dict(queries=["HTP"], map=[]),
            "ideate": dict(claim="fixed", mechanism="m", falsifier="f", query="robot"),
            "countersearch": dict(query="VLA"),
            "novelty": dict(
                status="partial",
                comparisons=[dict(id=x["id"], quote=x["abstract"]) for x in rows],
                risks="",
            ),
            "validate": dict(state="supported"),
            "judge": dict(evidence=4, feasibility=4, falsifiability=4, weakness="w"),
            "evolve": dict(field="critique", value=False, why="test"),
        }

        def answer(stage, prompt, timeout):
            self.assertIn(stage, SKILLS)
            if stage == "judge":
                packet = json.loads(prompt.splitlines()[-1])
                self.assertTrue(
                    set(packet).isdisjoint(
                        {
                            "attack",
                            "score",
                            "parent",
                            "policy",
                            "history",
                            "judge",
                            "novelty",
                        }
                    )
                )
            return responses.get(stage, dict(dummy="ok")).copy()

        with (
            tempfile.TemporaryDirectory() as d,
            patch("braindance.collect", return_value=rows),
            patch("bd_runtime.invoke", answer),
            patch.dict(os.environ, {"BD_EXCHANGE": ""}),
        ):
            s = Session(Path(d), 2, 1)
            brief = s.s["brief"] = dict(topic="VLA", fixed_idea="")
            with self.assertRaises(Budget):
                b.evolve(s, brief, None, {}, 2, 2, 42)
            s = Session(Path(d), 50, 1)
            b.evolve(s, brief, None, {}, 2, 2, 42)
            self.assertEqual(len(s.s["archive"]), 2)
            self.assertEqual(s.s["archive"][1]["parent"], 0)
            self.assertEqual(s.s["archive"][0]["validation"]["state"], "untested")
            self.assertEqual(s.s["archive"][0]["score"], 9)
            self.assertEqual(
                len([r for r in s.s["receipts"] if r["stage"] == "judge"]), 2
            )
            self.assertTrue(Path(d, "morning.md").is_file())


if __name__ == "__main__":
    unittest.main()

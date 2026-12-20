import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from braindance_research import explore as e, scope

POLICY = dict(
    subject="wearable audio",
    objective="lower energy",
    requirements={"delay": "10 ms"},
    counterfactuals={"stream": "offline replacement"},
)
CHECKS = dict(subject=True, objective=True, delay=True, stream=True)


def proposal():
    x = dict.fromkeys(
        "title problem mechanism contract nearest delta experiment metric failure".split(),
        "stream test",
    )
    return dict(
        **x,
        code="def sample(seed,enabled,inherited):\n    return [seed+(not enabled),seed]",
        threshold=0,
        reuse=0,
        evidence=dict(delay="two frames", stream="prior samples only"),
    )


class ContractTest(unittest.TestCase):
    def test_generic(self):
        scope.validate(POLICY)
        query = e.prompt("audio", [], "", policy=POLICY) + e.audit_prompt(POLICY, {})
        self.assertIn("offline replacement", query)
        for name in ["VLA", "HTP", "NPU"]:
            self.assertNotIn(name, query)
        for change in [
            dict(subject=""),
            dict(counterfactuals={}),
            dict(requirements=dict(stream="duplicate")),
        ]:
            with self.assertRaises(ValueError):
                scope.validate(dict(POLICY, **change))

    def test_missing_and_unknown(self):
        review = dict(checks=CHECKS, why="independent")
        self.assertEqual(scope.failures(POLICY, {}, review), ["missing_evidence"])
        for checks in [dict(CHECKS, delay="true"), dict(CHECKS, stream=None), {}]:
            with self.assertRaises(ValueError):
                scope.failures(POLICY, proposal(), dict(review, checks=checks))

    def run_pair(self, second):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        d = root / "g1"
        d.mkdir()
        (root / "g0").mkdir()
        e.save(root / "g0/row.json", {})
        pair = {"child": proposal(), "scout": dict(proposal(), title="tempting")}
        score = dict(N=100, F=100, why="appealing", valid=True, seeds=list(range(1, 9)))
        e.save(d / "audit.json", {"A": score, "B": dict(score, N=1)})
        e.save(
            d / "gate.json",
            dict(
                A=dict(checks=dict(CHECKS, stream=False), why="offline"),
                B=dict(checks=dict(CHECKS, delay=second), why="time"),
            ),
        )
        a = SimpleNamespace(exchange=True, recheck=False, policy=POLICY)
        args = (a, d, 0, 1, pair, "agent")
        return args, e.select(*args)

    def test_novelty_cannot_override(self):
        args, row = self.run_pair(True)
        self.assertEqual(row["winner"], "child")
        self.assertEqual(row["trials"]["scout"]["rejected"], ["stream"])
        self.assertFalse(row["trials"]["scout"]["ok"])
        self.assertEqual(e.select(*args), row)
        row.update(winner="scout", proposal=args[4]["scout"])
        e.save(args[1] / "row.json", row)
        with self.assertRaises(ValueError):
            e.select(*args)

    def test_abstain_and_resume(self):
        args, row = self.run_pair(False)
        self.assertIsNone(row["winner"])
        self.assertIsNone(row["proposal"])
        self.assertEqual(row["credit"], 0)
        self.assertEqual(e.select(*args), row)
        args[0].policy = dict(POLICY, objective="changed")
        with self.assertRaises(ValueError):
            e.select(*args)

    def test_next_prompt_keeps_only_approved_ancestry(self):
        from unittest.mock import patch
        from json import loads

        x = proposal()
        approved = dict(
            winner="child",
            generation=1,
            proposal=x,
            critique="accepted",
            dev={},
            credit=0,
        )
        empty = dict(
            winner=None,
            generation=2,
            proposal=None,
            critique="rejected",
            dev={},
            credit=0,
        )
        prompts = {}

        def capture(d, key, stage, prompt, exchange):
            prompts[key] = prompt
            return x

        with (
            TemporaryDirectory() as tmp,
            patch.object(
                e, "make_agent", return_value=({"skills": {}, "graph": []}, None)
            ),
            patch.object(e, "rank_for_research", return_value=[]),
            patch.object(e, "ask", side_effect=capture),
        ):
            a = SimpleNamespace(run=Path(tmp), exchange=True)
            cfg = dict(policy=POLICY, task="audio", papers=[])
            for h in [[empty], [approved, empty]]:
                e.prepare(a, cfg, "guide", 0, 3, h)
                ctx = loads(prompts["child"].splitlines()[-2])["context"]
                self.assertEqual(ctx["parent"], x if len(h) > 1 else None)
                self.assertEqual(len(ctx["history"]), len(h) - 1)
                self.assertIsNone(loads(prompts["scout"].splitlines()[-2])["context"])

    def test_no_selection_is_valid_output(self):
        from unittest.mock import patch

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "line0/g1"
            d.mkdir(parents=True)
            for k in ("child", "scout"):
                e.save(d / (k + ".json"), proposal())
            a = SimpleNamespace(baseline=None, run=root, exchange=True)
            t = dict(ok=False, rejected=["stream"])
            row = dict(winner=None, generation=1, trials=dict(child=t, scout=t))
            review = dict(N=100, F=100, valid=True, why="strong outside scope")
            with patch.object(e, "ask", return_value=dict(A=review, B=review)):
                e.finish(a, dict(policy=POLICY, papers=[]), [[row]])
            result = e.read(root / "results.json")
            self.assertEqual(result["unfilled"], 1)
            self.assertIsNone(result["summary"]["selected"]["N"])
            self.assertFalse(any(r["verified"] for r in result["records"]))

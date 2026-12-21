import unittest
from braindance_research import council as c, specialize as s, traits, explore

# A radio wake-up can be shared only if arrivals cluster and a buffer exists.
RADIO = """def sample(seed,enabled,inherited,present=None):
    buffer,cluster=[True,True] if present is None else present
    arrivals=[(i//2 if cluster else i) for i in range(4+seed%5)]
    wakes=len(set(arrivals)) if enabled and buffer else len(arrivals)
    return [wakes*3+len(arrivals),seed]
"""


class TraitsTest(unittest.TestCase):
    def test_domain_transfer(self):
        x = dict(code=RADIO, threshold=0)
        seeds = list(range(8))
        base = explore.measure(x, seeds)
        result = traits.audit(x, ["buffer", "cluster"], seeds, base)
        self.assertTrue(result["supported"])
        self.assertEqual(result["gain"], result["synergy"])
        self.assertFalse(
            traits.audit(x, ["buffer", "cluster"], seeds, dict(delta=9e9))["supported"]
        )

    def test_reject_inert_or_confounded(self):
        for code in (
            RADIO.replace("and buffer", ""),
            RADIO.replace(",seed]", ",seed+enabled]"),
        ):
            r = traits.factorial(
                dict(code=code, threshold=0), ["buffer", "cluster"], [1, 2, 3]
            )
            self.assertFalse(r["supported"])
        self.assertTrue(traits.missing(dict(traits={"radio": {}}), ["radio"]))

    def test_count_real_work(self):
        x = c.control(4, True)
        x["code"] = x["code"].replace("return []", "return pack([z,z,z],0,[p,p,p])")
        r = s.benchmark(x, c.cases(0, "dev"))
        self.assertEqual((r["calls"], r["lanes"], r["post"]), (5, 7, 4))
        self.assertEqual(r["contribution"]["input"], 0)
        self.assertFalse(r["supported"])
        self.assertEqual(len(r["worlds"]), 8)
        x["code"] = x["code"].replace("[z,z,z]", "[z,z,z,z]")
        self.assertIn("error", s.benchmark(x, c.cases(1, "dev")))

    def test_no_free_inactive_property(self):
        r = traits.effects(["a", "b"], {(): 2, ("a",): 2, ("b",): 1, ("a", "b"): 1})
        self.assertFalse(r["supported"])
        self.assertEqual(r["synergy"], 0)

    def test_selection_requires_both_properties(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace

        ids = ["buffer", "cluster"]
        policy = dict(
            subject="sensor",
            objective="energy",
            requirements={"lossless": "keep packets"},
            counterfactuals=dict.fromkeys(ids, "remove"),
        )
        item = dict(
            fact="bursts",
            source="trace",
            status="hypothesis",
            use="share wake",
            remove="spread arrivals",
        )
        x = dict.fromkeys(
            "title problem mechanism contract nearest delta experiment metric failure discovery synergy".split(),
            "batch packets",
        )
        x.update(
            code=RADIO,
            threshold=0,
            reuse=0,
            evidence=dict.fromkeys([*ids, "lossless"], "preserve all"),
            traits=dict.fromkeys(ids, item),
        )
        pair = {"child": x, "scout": dict(x, code=RADIO.replace("and buffer", ""))}
        with TemporaryDirectory() as root:
            d = Path(root) / "g1"
            d.mkdir()
            (d.parent / "g0").mkdir()
            explore.save(d.parent / "g0/row.json", {})
            explore.save(d / "inventory.json", {})
            explore.save(d / "papers.json", [])
            checks = dict.fromkeys(["subject", "objective", "lossless", *ids], True)
            explore.save(
                d / "gate.json", dict.fromkeys("AB", dict(why="ok", checks=checks))
            )
            explore.save(
                d / "audit.json",
                dict.fromkeys(
                    "AB",
                    dict(N=75, F=70, valid=True, why="test", seeds=list(range(1, 9))),
                ),
            )
            args = SimpleNamespace(
                exchange=True,
                recheck=False,
                policy=policy,
                traits=True,
                papers=d / "papers.json",
            )
            row = explore.select(args, d, 0, 1, pair, "test")
            self.assertEqual(row["winner"], "child")
            self.assertIn("unsupported_trait", row["trials"]["scout"]["rejected"])

import unittest
from copy import deepcopy
from collections import Counter
from braindance_research import rigorous as r, traits
from braindance_research.challenge import challenge


def metric():
    return dict(
        ok=True,
        lanes=8,
        gain=1,
        post_gain=1,
        shuffle_effect=True,
        contribution=dict(npu=2, vla=1, input=1),
        coupled_delta=1,
    )


class StrictTests(unittest.TestCase):
    def test_paired_endings(self):
        for i in range(2):
            seen = set()
            for split in ("dev", "test"):
                data = challenge(i, split)
                counts = Counter((tuple(p), tuple(z), b) for p, z, g, b in data)
                self.assertEqual(len(counts), 8)
                self.assertEqual(set(counts.values()), {4})
                self.assertFalse(seen.intersection(counts))
                seen.update(counts)
                self.assertEqual(len({str(x) for x in data}), 32)

    def test_no_compensation(self):
        candidate = dict(
            diagnostic=True,
            provisional=True,
            rejected=[],
            blind=dict(N=100, F=100, valid=True, failed=[]),
            dev=metric(),
            stress=metric(),
            test=metric(),
            attack=metric(),
        )
        self.assertTrue(r.admitted(candidate))
        for split in ("dev", "stress", "test", "attack"):
            for key in r.s.IDS:
                t = deepcopy(candidate)
                t[split]["contribution"][key] = 0
                self.assertFalse(r.admitted(t))
        for k, v in [
            ("lanes", 10),
            ("post_gain", 0),
            ("shuffle_effect", False),
            ("coupled_delta", 0),
        ]:
            t = deepcopy(candidate)
            t["attack"][k] = v
            self.assertFalse(r.admitted(t))
        for field in ["N", "F"]:
            t = deepcopy(candidate)
            t["blind"][field] = 59
            self.assertFalse(r.admitted(t))
        candidate["provisional"] = False
        self.assertFalse(r.admitted(candidate))

    def test_rival(self):
        x = dict(
            code="""def sample(seed,enabled,inherited,present=None):
    frames=seed%3+2
    share=enabled and (present is None or present[0])
    return [1 if share else frames,seed]""",
            threshold=0,
        )
        for src, expected in [
            (x["code"], False),
            (x["code"].replace("share=enabled", "share=False"), True),
            (x["code"].replace("else frames", "else frames+1"), False),
        ]:
            result = traits.compete(x, dict(code=src), ["sharing"], [1, 2, 3])
            self.assertEqual(result["supported"], expected)

    def test_execution_state_is_fresh(self):
        x = dict(
            code="""def sample(p,z,b,state=[]):
    state.append(1)
    return [flow(z,0,p) for i in state]
def finish(cache,p,z,g):
    return z"""
        )
        m = r.s.benchmark(x, r.c.cases(0, "stress"))
        self.assertEqual(m["calls"], 1)

import unittest
from braindance_research import replicate as rep


class ReplicationTest(unittest.TestCase):
    def test_separate_cases(self):
        for line in range(2):
            rows = rep.holdout(line)
            self.assertEqual(len(rows), 96)
            self.assertEqual(rows, rep.holdout(line))
            for split in ("dev", "test", "stress"):
                self.assertFalse(any(x in rep.c.cases(line, split) for x in rows))
            self.assertTrue(all(-1 <= v <= 1 for p,z,g,b in rows for v in p+z+g))

    def test_unmatched_inputs(self):
        cfg = dict(task="a", policy={}, papers=[], rounds=1, skill="s")
        archive = dict(config=cfg, records=[])
        with self.assertRaisesRegex(ValueError, "differ"):
            rep.frozen(archive, dict(cfg, task="b"))
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            rep.frozen(archive, cfg)

    def test_remove_only_optional_refresh(self):
        code = """def finish(cache,p,z,g):
    w=z
    if sum(p)>0:
        w=flow(w,.8,g)
    return w
"""
        self.assertNotIn("flow", rep.without_refresh(code))
        self.assertIsNone(rep.without_refresh(code.replace("    w=z\n","")))
        self.assertIsNone(rep.without_refresh(code.replace("flow", "pack")))
        self.assertIsNone(rep.without_refresh(code.replace("return w","else:\n        w=g\n    return w")))

    def test_review_order(self):
        records = [dict(diagnostic=True, proposal=dict.fromkeys(
            ("mechanism","nearest","experiment","failure","code","evidence"), i
        )) for i in range(60)]
        a, b = [rep.r.blind_set(records, seed)[1] for seed in rep.SEEDS.values()]
        self.assertNotEqual(a, b)
        self.assertCountEqual(a.values(), b.values())

    def test_count_all_lanes(self):
        self.assertFalse(rep.accurate(dict(ok=True, lanes=10)))
        self.assertFalse(rep.accurate(dict(ok=False)))

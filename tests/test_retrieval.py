import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from braindance_research import app
from braindance_research.integrations import bd_papers as papers


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.state = {"cache": {}, "errors": []}
        self.anchor = "2605.12160"
        self.row = dict(
            id="P1", title="Premover", abstract="Example abstract for a cited paper.",
            url="https://arxiv.org/abs/2605.12160v2",
        )

    def collect(self, queries):
        with patch.object(papers.time, "sleep"):
            return papers.collect(queries, self.state, lambda: None, lambda: 18)

    def test_long_queries_keep_whole_words_and_reject_empty_input(self):
        self.assertEqual(app.queries(["  VLA   " + "x" * 190]), ["VLA"])
        self.assertEqual(app.queries(["가" * 220]), ["가" * 180])
        for values in ([], [""], ["  "], [False]):
            with self.assertRaises(ValueError):
                app.queries(values)

    def test_rate_limit_is_shared_across_queries_and_resume(self):
        def arxiv(q, timeout):
            return [self.row]

        attempts = []

        def scholar(q, timeout):
            attempts.append(q)
            raise HTTPError("url", 429, "busy", {"Retry-After": "60"}, None)

        with patch.object(papers, "arxiv", arxiv), patch.object(papers, "scholar", scholar):
            with patch.object(papers.time, "time", return_value=100):
                self.assertEqual(len(self.collect(["q" + str(i) for i in range(12)])), 1)
                self.collect(["another"])
                self.assertEqual(len(attempts), 1)
                self.assertEqual(self.state["cooldown"]["scholar"], 160)
            with patch.object(papers.time, "time", return_value=161):
                self.collect(["another"])
                self.assertEqual(len(attempts), 2)

    def test_anchor_lookup_retries_timeout_and_uses_cache(self):
        feed = b"""<feed><entry><title>Premover</title>
        <id>https://arxiv.org/abs/2605.12160v2</id>
        <summary>Sample abstract</summary></entry></feed>"""
        with patch.object(papers, "fetch", side_effect=[TimeoutError(), feed]) as fetch:
            self.assertEqual(self.collect([self.anchor])[0]["title"], "Premover")
            self.collect([self.anchor])
            self.assertEqual(fetch.call_count, 2)
            self.assertIn("id_list=2605.12160", fetch.call_args.args[0])

    def test_relaxed_query_and_deduplication(self):
        def arxiv(q, timeout):
            return [self.row] if q == "action step reduction" else []

        def scholar(q, timeout):
            return [self.row]

        with patch.object(papers, "arxiv", arxiv), patch.object(papers, "scholar", scholar):
            self.assertEqual(len(self.collect(["action step reduction input latency"])), 1)
            self.assertEqual(self.state["retrieval"]["sources"], ["arxiv", "scholar"])

    def test_missing_evidence_blocks_positive_claims(self):
        full = dict(sources=["arxiv", "scholar"], failed=[])
        for rows, ids, coverage, expected in [
            ([], [], full, "unknown"),
            ([self.row], ["P2"], full, "unknown"),
            ([self.row], ["P1"], dict(sources=["arxiv"], failed=[]), "unknown"),
            ([self.row], ["P1"], dict(full, failed=["scholar q"]), "unknown"),
            ([self.row], ["P1"], full, "plausible"),
        ]:
            n = dict(status="plausible", comparisons=[dict(id=i) for i in ids])
            app.check_coverage(n, rows, [self.anchor], coverage)
            self.assertEqual(n["status"], expected)
        n = dict(status="overlap", comparisons=[])
        app.check_coverage(n, [], [self.anchor], full)
        self.assertEqual(n["status"], "overlap")

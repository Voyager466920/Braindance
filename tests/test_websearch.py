"""Exercise the CLI search path without a Claude login or a network connection."""

import json
import subprocess
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from braindance_research import app
from braindance_research.common.bd_runtime import Session
from braindance_research.integrations import bd_papers as papers


URL = "https://arxiv.org/abs/2605.12160"
CANDIDATE = dict(title="Second paper", url=URL, year=2025)


def stream(row=CANDIDATE, link=URL):
    use = dict(type="tool_use", name="WebSearch", id="a")
    answer = dict(type="tool_result", tool_use_id="a", content=link)
    return "\n".join(json.dumps(x) for x in [
        dict(type="assistant", message=dict(content=[use])),
        dict(type="user", message=dict(content=[answer])),
        dict(type="result", result=json.dumps([row])),
    ])


class WebSearchTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = stack.enter_context(tempfile.TemporaryDirectory())
        self.session = Session(Path(root), 10, 1)
        self.session.web_limit = self.session.limit
        self.state = self.session.s
        stack.enter_context(patch.object(papers.time, "sleep"))
        stack.enter_context(patch.object(papers.shutil, "which", return_value="claude"))
        self.fetch = stack.enter_context(patch.object(papers, "fetch", side_effect=self.feed))
        self.run_cli = stack.enter_context(patch.object(papers.subprocess, "run"))
        self.run_cli.return_value.stdout = stream()

    def feed(self, url, *args):
        if "semanticscholar" in url:
            raise HTTPError(url, 429, "busy", {}, None)
        if "id_list=" in url:
            self.assertIn("id_list=2605.12160", url)
            title, link = "Second paper", URL + "v2"
        else:
            title, link = "First paper", "https://arxiv.org/abs/2501.12345"
        return f"""<feed><entry><title>{title}</title><id>{link}</id>
        <summary>Actual abstract returned for {title}</summary>
        <published>2026-05-01</published></entry></feed>""".encode()

    def review(self, queries=("vla",)):
        docs = app.search(self.session, {}, queries)
        comparisons = [dict(id=p["id"], quote=p["abstract"]) for p in docs]
        n = app.gate(dict(status="plausible", comparisons=comparisons, risks=[]), docs)
        app.check_coverage(n, docs, [], self.state["retrieval"])
        judge = dict(evidence=4, feasibility=4, falsifiability=4)
        return docs, app.score(judge, n, dict(state="pending"))

    def test_rate_limit_recovered_and_cached(self):
        docs, score = self.review()
        self.assertEqual(score, 12)
        self.assertEqual(docs[1]["date"], "2026-05-01")
        self.assertEqual(docs[1]["url"], URL + "v2")
        self.assertEqual(self.state["retrieval"]["sources"], ["arxiv", "websearch"])
        self.assertEqual(self.state["retrieval"]["recovered"], ["scholar vla"])
        self.assertEqual(self.review()[0], docs)
        self.assertEqual(self.fetch.call_count, 3)
        self.run_cli.assert_called_once()
        cmd = self.run_cli.call_args.args[0]
        for flag in ("--tools", "--allowedTools"):
            self.assertEqual(cmd[cmd.index(flag) + 1], "WebSearch")
        self.assertEqual(self.state["calls"], 1)

    def test_no_tool_evidence_or_untrusted_url(self):
        for i, output in enumerate([
            stream().splitlines()[-1], stream(link="https://arxiv.org/abs/1111.12345"),
            stream(dict(CANDIDATE, url="https://example.org/abs/2605.12160")),
            stream(dict(CANDIDATE, abstract="fabricated")), "bad json",
        ]):
            self.run_cli.return_value.stdout = output
            self.assertEqual(self.review([str(i)])[1], 4)
        self.assertFalse(any("id_list" in c.args[0] for c in self.fetch.call_args_list))

    def test_unresolved_query_still_blocks_promotion(self):
        self.run_cli.return_value.stdout = stream(dict(CANDIDATE, title="Wrong"))
        self.assertEqual(self.review()[1], 4)
        self.run_cli.return_value.stdout = stream()
        docs, score = self.review(["vla", "other"])
        self.assertEqual(len(docs), 2)
        self.assertEqual(score, 4)
        self.assertEqual(self.state["retrieval"]["failed"], ["scholar vla"])

    def test_timeout_preserves_search_results(self):
        self.run_cli.side_effect = subprocess.TimeoutExpired("claude", 1)
        self.assertEqual(self.review()[1], 4)
        self.assertEqual(self.state["receipts"][0]["failure"], "TimeoutExpired")

    def test_anchor_budget_and_healthy_providers_skip_claude(self):
        self.review(["2605.12160"])
        self.session.web_limit = 0
        self.assertEqual(self.review()[1], 4)
        self.session.web_limit = 10
        self.state["cache"]["scholar vla"] = self.state["cache"]["arxiv vla"]
        self.assertEqual(self.review()[1], 4)  # one unique paper
        self.run_cli.assert_not_called()

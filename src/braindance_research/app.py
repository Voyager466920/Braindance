"""Braindance: bounded evolution of research procedures."""

import argparse
import fcntl
import json
import os
import random
import shutil
import sys
from pathlib import Path

from braindance_research.common.bd_runtime import Budget, Session
from braindance_research.common.storage import digest, save
from braindance_research.integrations.bd_papers import ARXIV_ID, collect

SEED = {
    "landscape": "Include terms from systems and ML.",
    "ideate": "Distinguish known mechanisms from their new use.",
    "plan": "Isolate one variable per ablation.",
    "revise": "Repair the central threat to validity first.",
    "evolve": "Prefer targeted remedies to the parent failure.",
    "critique": True,
}


def require(test, message):
    if not test:
        raise ValueError(message)


def edit(parent, patch):
    k, v = patch["field"], patch["value"]
    require(k in SEED and v != parent[k], "Invalid or unchanged field")
    require(
        type(v) == bool
        if k == "critique"
        else isinstance(v, str) and 0 < len(v.strip()) <= 800,
        "Invalid mutation",
    )
    return {**parent, k: v}


def queries(items):
    require(isinstance(items, list) and items, "Missing search queries")
    require(
        all(isinstance(x, str) and x.strip() for x in items),
        "Bad search term",
    )
    result = []
    for item in items:
        text = " ".join(item.split())
        if len(text) > 180:
            text = text[:181].rsplit(" ", 1)[0][:180]
        result.append(text)
    return result


def ground(items, papers):
    by_id = {p["id"]: p["abstract"] for p in papers}
    return [
        x
        for x in items
        if x.get("id") in by_id
        and 20 <= len(x.get("quote", "")) <= 180
        and x["quote"] in by_id[x["id"]]
    ]


def gate(n, papers):
    rows = ground(n["comparisons"], papers)
    require(n["status"] in ("overlap", "partial", "plausible", "unknown"), "Bad status")
    status = n["status"]
    if len(rows) != len(n["comparisons"]) or len({r["id"] for r in rows}) < 2:
        status = "unknown"
    return dict(status=status, comparisons=rows, risks=n["risks"])


def check_coverage(n, papers, anchors, retrieval):
    reasons = []
    if retrieval is not None:
        n["retrieval"] = retrieval
        if len(retrieval["sources"]) < 2:
            reasons.append("Only one or no search provider returned abstracts")
        if retrieval["failed"]:
            reasons.append("Some queries could not be checked")
    compared = {r["id"] for r in n["comparisons"]}
    for anchor in anchors:
        matches = set()
        for paper in papers:
            paper_id = paper["url"].partition("arxiv.org/abs/")[2]
            if paper_id == anchor or ("v" not in anchor and paper_id.split("v")[0] == anchor):
                matches.add(paper["id"])
        if not matches:
            reasons.append("Missing required paper " + anchor)
        elif not matches.intersection(compared):
            reasons.append("No grounded comparison to " + anchor)
    if reasons:
        n["coverage_warnings"] = reasons
        if n["status"] != "overlap":
            n["status"] = "unknown"


def score(j, n, v):
    vals = [j[k] for k in ("evidence", "falsifiability", "feasibility")]
    require(all(type(x) == int and 0 <= x <= 4 for x in vals), "Invalid judge response")
    cap = {"unknown": 4, "overlap": 3, "partial": 9, "plausible": 12}[n["status"]]
    if v["state"] in ("blocked", "contradicted"):
        cap = min(cap, 3)
    return min(cap, sum(vals))


def inspect_code(session, topic, files):
    result = session.ask("code-review", dict(topic=topic, files=files))
    for x in result["findings"]:
        require(
            x["file"] in files
            and type(x["line"]) == int
            and 1 <= x["line"] <= len(files[x["file"]].splitlines()),
            "Unverifiable code location",
        )
    return result


def search(session, brief, q):
    docs = collect(
        q, session.s, session.checkpoint, session.remaining,
        web_limit=getattr(session, "web_limit", None),
    )
    if docs and "agent" in brief:
        from braindance_research.agents.bd_dgm import rank_for_research

        return rank_for_research(brief["agent"], brief["topic"], docs)
    return docs


def review_novelty(session, policy, brief, idea, papers):
    anchors = brief.get("anchors", [])
    extra = {}
    if anchors:
        extra["instruction"] = (
            "Include each required arXiv paper in comparisons with a verbatim "
            "abstract quote. If a required paper is absent, report unknown."
        )
    context = dict(
        brief={k: v for k, v in brief.items() if k != "agent"},
        proposal=idea, papers=papers, **extra,
    )
    n = gate(session.ask("novelty", context, policy.get("novelty", "")), papers)
    check_coverage(n, papers, anchors, session.s.get("retrieval"))
    return n


def judge_packet(brief, idea, plan, papers, n, code, logs):
    # No archive, mutation, draft, previous ratings or critic conversation.
    evidence = [p for p in papers if p["id"] in {r["id"] for r in n["comparisons"]}]
    return dict(
        topic=brief["topic"],
        claim=idea["claim"],
        mechanism=idea["mechanism"],
        falsifier=idea["falsifier"],
        plan=plan,
        abstracts=evidence,
        comparisons=n["comparisons"],
        pilot_logs=logs,
        code_findings=code,
    )


def literature_checked(node):
    return node["novelty"]["status"] in {"overlap", "partial", "plausible"}


def recheck(session, node, brief, code, logs):
    """Revisit the same proposal without regenerating its plan or objections."""
    state = session.s
    for query in node["queries"]:
        for provider in ("arxiv", "scholar"):
            key = provider + " " + query
            if state["cache"].get(key) == []:
                del state["cache"][key]
    papers = search(session, brief, node["queries"])
    coverage = state.get("retrieval")
    if not papers or (coverage and (coverage["failed"] or len(coverage["sources"]) < 2)):
        return
    n = review_novelty(session, node["policy"], brief, node["idea"], papers)
    packet = judge_packet(brief, node["idea"], node["plan"], papers, n, code, logs)
    packet_hash = digest(packet)
    judge = node["judge"]
    if packet_hash != node["packet_hash"]:
        judge = session.ask("judge", packet)
    update = dict(
        papers=papers, novelty=n, packet_hash=packet_hash, judge=judge,
        score=score(judge, n, node["validation"]),
    )
    if any(node[k] != v for k, v in update.items()):
        node.setdefault("review_history", []).append({k: node[k] for k in update})
        node.update(update)


def propose(session, policy, brief, history, code, logs, survey_only=False):
    def ask(stage, **kw):
        return session.ask(
            stage,
            dict(brief={k: v for k, v in brief.items() if k != "agent"}, **kw),
            policy.get(stage, ""),
        )

    anchors = brief.get("anchors", [])
    q = anchors + queries(ask("landscape")["queries"])[:3]
    initial = search(session, brief, q)
    require(initial, "No abstracts retrieved. Check providers and resume.")
    deep = ask("deep-research", papers=initial)
    deep["map"] = ground(deep["map"], initial)
    q += queries(deep["queries"])[:2]
    expanded = search(session, brief, q)
    if survey_only:
        synthesis = ask("deep-research", papers=expanded)
        synthesis["map"] = ground(synthesis["map"], expanded)
        return dict(survey=synthesis, queries=q, papers=expanded)
    idea = ask("ideate", survey=deep, papers=expanded, avoid=history[-8:])
    if brief["fixed_idea"]:
        idea["claim"] = brief["fixed_idea"]
    counter = ask("countersearch", proposal=idea)
    q += queries([idea["query"], counter["query"]])
    papers = search(session, brief, q)
    n = review_novelty(session, policy, brief, idea, papers)
    plan = ask("plan", proposal=idea, novelty=n, code=code)
    original = plan
    critique = None
    if "agent" in brief:
        from braindance_research.agents.bd_dgm import council

        critique = council(brief["agent"], ask, idea, papers)
        plan = ask("revise", proposal=idea, novelty=n, plan=plan, objection=critique)
    elif policy["critique"]:
        critique = ask("challenge", proposal=idea, novelty=n, plan=plan, code=code)
        plan = ask("revise", proposal=idea, novelty=n, plan=plan, objection=critique)
    v = ask("validate", proposal=idea, plan=plan, code=code, pilot_logs=logs)
    require(
        v["state"] in ("untested", "blocked", "supported", "contradicted"),
        "Invalid validation",
    )
    if not logs and v["state"] in ("supported", "contradicted"):
        v["state"] = "untested"
    packet = judge_packet(brief, idea, plan, papers, n, code, logs)
    j = session.ask("judge", packet)
    return dict(
        queries=q,
        papers=papers,
        survey=deep,
        idea=idea,
        novelty=n,
        draft=original,
        attack=critique,
        plan=plan,
        validation=v,
        judge=j,
        score=score(j, n, v),
        packet_hash=digest(packet),
    )


def select(nodes, rng):
    nodes = [n for n in nodes if literature_checked(n)]
    if not nodes:
        return None
    counts = [sum(n["parent"] == p["id"] for n in nodes) for p in nodes]
    weights = [(0.12 + (p["score"] / 12) ** 2) / (1 + c) for p, c in zip(nodes, counts)]
    return rng.choices(nodes, weights)[0]


def evolve(session, brief, code, logs, total, width, seed):
    nodes = session.s["archive"]
    session.s.setdefault("phase", "exploration")
    # Resume literature checks even if the candidate budget was already filled.
    report(session)
    session.checkpoint()
    for node in nodes:
        if not literature_checked(node):
            # Keep responses for interrupted proposal generation separate.
            pending = session.s["pending"]
            previous = set(pending)
            recheck(session, node, brief, code, logs)
            for key in set(pending) - previous:
                del pending[key]
            report(session)
            session.checkpoint()
    while len(nodes) < total:
        i = len(nodes)
        generation = 0 if not i else 1 + (i - 1) // width
        policy = SEED
        patch = None
        pool = [n for n in nodes if n["generation"] < generation]
        parent = select(pool, random.Random(seed + i))
        if parent is not None:
            for attempt in range(3):
                patch = session.ask(
                    "evolve",
                    {
                        "parent": parent["policy"],
                        "weakness": parent["judge"]["weakness"],
                        "validation": parent["validation"],
                        "prior_changes": [n["patch"] for n in nodes[-5:]],
                        "slot": i,
                        "attempt": attempt,
                    },
                    parent["policy"]["evolve"],
                )
                try:
                    policy = edit(parent["policy"], patch)
                except (KeyError, ValueError):
                    continue
                if not any(n["policy"] == policy for n in nodes):
                    break
            else:
                raise ValueError("No valid distinct mutation in three proposals")
        result = propose(
            session, policy, brief, [n["idea"]["claim"] for n in nodes], code, logs
        )
        nodes.append(
            dict(
                id=i,
                generation=generation,
                parent=parent["id"] if parent else None,
                policy=policy,
                patch=patch,
                **result,
            )
        )
        session.s["pending"] = {}
        report(session)
        session.checkpoint()


def report(session):
    s = session.s
    nodes = s["archive"]
    lines = [
        "# Braindance",
        s["brief"]["topic"],
        f"CLI calls: {s['calls']} · retrieval errors: {len(s['errors'])}",
        "Abstract-only screen. Scores assess proposals, not proven scientific progress.",
    ]

    def block(title, data):
        lines.extend(
            [
                "## " + title,
                "",
                json.dumps(data, ensure_ascii=False, indent=2)
                if not isinstance(data, str)
                else data,
                "",
            ]
        )

    if s.get("survey"):
        block("Evidence map", s["survey"]["survey"])
        block("Search queries", s["survey"]["queries"])
        lines.extend(
            f"- {p['id']} · {p['title']} · {p['url']}" for p in s["survey"]["papers"]
        )
    if s.get("code"):
        block("Code review", s["code"])
    eligible = [node for node in nodes if literature_checked(node)]
    pending = [node["id"] for node in nodes if not literature_checked(node)]
    champion = session.root / "champion.json"
    if nodes or s.get("phase"):
        s["phase"] = "evolution" if eligible else "exploration"
        s["pending_literature"] = pending
        lines.append(f"Phase: {s['phase']} · literature checks pending: {pending}")
        if pending:
            lines.append("Resume the same run after provider cooldown to recheck these candidates.")
    if eligible:
        best = max(eligible, key=lambda n: n["score"])
        save(champion, best["policy"])
        lines.append(f"Highest provisional score: #{best['id']} ({best['score']}/12)")
    elif nodes or s.get("phase"):
        champion.unlink(missing_ok=True)
        lines.append("No literature-verified parent or champion yet.")
    for n in sorted(nodes, key=lambda n: -n["score"]):
        lines += [
            "",
            f"# Candidate {n['id']} · parent {n['parent']} · generation {n['generation']} · {n['score']}/12",
            n["idea"]["claim"],
        ]
        for key in (
            "idea",
            "novelty",
            "validation",
            "attack",
            "plan",
            "judge",
            "patch",
            "survey",
            "queries",
        ):
            if n[key]:
                block(key, n[key])
        lines += ["## Sources"] + [
            f"- {p['id']} · {p['date']} · {p['title']} · {p['url']}"
            for p in n["papers"]
        ]
    if s["errors"]:
        block("Retrieval warnings", s["errors"])
    (session.root / "morning.md").write_text("\n\n".join(lines) + "\n")


def numbered(paths):
    out = {}
    for name in paths:
        path = Path(name)
        require(
            path.is_file() and not path.is_symlink() and path.stat().st_size <= 60000,
            "Use small regular input files",
        )
        require(
            path.name not in out and not path.name.startswith("."),
            "Use distinct non-hidden names",
        )
        out[path.name] = "\n".join(
            f"{i}: {line}" for i, line in enumerate(path.read_text().splitlines(), 1)
        )
    require(sum(map(len, out.values())) <= 80000, "Reduce input size")
    return out


MODULES = {
    "aris": "braindance_research.integrations.bd_aris",
    "dual": "braindance_research.search.bd_dual",
    "open": "braindance_research.search.bd_open",
    "qd": "braindance_research.search.bd_qd",
    "swarm": "braindance_research.search.bd_swarm",
    "depth": "braindance_research.search.bd_depth",
    "adaptive": "braindance_research.search.bd_adaptive",
    "frontier": "braindance_research.search.bd_frontier",
    "dgm": "braindance_research.agents.bd_dgm",
}
MODULES["evolve"] = "braindance_research.cli"
MODULES["explore"] = "braindance_research.explore"
MODULES["council"] = "braindance_research.council"
MODULES["specialize"] = "braindance_research.specialize"
MODULES["replicate"] = "braindance_research.replicate"


def main():
    from importlib import import_module

    if len(sys.argv) > 1 and sys.argv[1] in MODULES:
        return import_module(MODULES[sys.argv.pop(1)]).main()
    from braindance_research.integrations.bd_skills import SKILLS

    command = "overnight"
    if len(sys.argv) > 1:
        aliases = {
            "idea-discovery": "discover",
            "kill-argument": "adversarial-review",
            "research-lit": "deep-research",
            "validate": "idea-validation",
        }
        sub = sys.argv[1].removeprefix("/")
        sys.argv[1] = aliases.get(sub, sub)
    if len(sys.argv) > 1 and sys.argv[1] in ("skills", "status", "doctor"):
        if sys.argv[1] == "skills":
            if len(sys.argv) > 2:
                print(SKILLS[sys.argv[2]])
            else:
                for k, v in SKILLS.items():
                    print(f"{k:18} {v.splitlines()[2][13:]}")
        elif sys.argv[1] == "doctor":
            for c in ["claude", "codex"]:
                print(c, shutil.which(c) or "missing")
        else:
            for path in sorted(Path("runs").glob("*/state.json")):
                s = json.loads(path.read_text())
                print(
                    path.parent, len(s["archive"]), "candidates", s["calls"], "calls",
                    s.get("phase", ""), "pending literature:", s.get("pending_literature", []),
                )
        return
    if len(sys.argv) > 1 and sys.argv[1] in (
        "deep-research",
        "idea-validation",
        "adversarial-review",
        "discover",
        "overnight",
        "novelty-check",
        "code-review",
    ):
        command = sys.argv.pop(1)
        if command == "code-review":
            sys.argv.append("--code-only")
        if (
            command in ("novelty-check", "idea-validation", "adversarial-review")
            and len(sys.argv) > 1
        ):
            sys.argv.extend(["--idea", sys.argv[1], "--candidates", "1"])
        if command == "discover" and "--candidates" not in sys.argv:
            sys.argv.extend(["--candidates", "1"])
    ap = argparse.ArgumentParser(
        description=__doc__,
        epilog="Commands: dgm, discover, overnight, novelty-check, deep-research, adversarial-review, idea-validation, code-review, skills, status, doctor",
    )
    ap.add_argument("topic")
    ap.add_argument(
        "--agent", type=Path, help="DGM champion.json for live retrieval and council"
    )
    ap.add_argument("--idea", default="")
    ap.add_argument(
        "--anchor", action="append", default=[], metavar="ARXIV_ID",
        help="Require a grounded comparison with this arXiv paper (repeatable)",
    )
    ap.add_argument(
        "--run", help="Persistent run name (default: command plus topic hash)"
    )
    ap.add_argument("--code", nargs="+", default=[])
    ap.add_argument("--logs", nargs="+", default=[])
    ap.add_argument("--code-only", action="store_true")
    ap.add_argument("--hours", type=float, default=8)
    ap.add_argument("--calls", type=int, default=120)
    ap.add_argument("--candidates", type=int, default=8)
    ap.add_argument("--width", type=int, default=2)
    ap.add_argument("--seed", type=int, default=17)
    a = ap.parse_args()
    if any(not ARXIV_ID.fullmatch(x) for x in a.anchor):
        ap.error("--anchor expects an arXiv ID such as 2605.12160")
    if not a.run:
        a.run = command + "-" + digest(a.topic)[:8]
    require(
        Path(a.run).name == a.run and a.run not in ("", ".", ".."),
        "Use a simple run name",
    )
    require(min(a.hours, a.calls, a.candidates, a.width) > 0, "Use positive budgets")
    require(not a.code_only or a.code, "Provide files for code review")
    required = (
        ["codex"]
        if a.code_only
        else (["claude"] if command == "deep-research" else ["claude", "codex"])
    )
    for cmd in required:
        require(
            os.getenv("BD_EXCHANGE") or shutil.which(cmd), cmd + " CLI not installed"
        )
    root = Path("runs") / a.run
    root.mkdir(exist_ok=True, parents=True)
    lock = (root / ".lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    session = Session(root, a.calls, a.hours)
    if not os.getenv("BD_EXCHANGE") and os.getenv("BD_WEBSEARCH", "1") != "0":
        session.web_limit = session.limit
    files, logs = numbered(a.code), numbered(a.logs)
    brief = dict(topic=a.topic, fixed_idea=a.idea)
    if a.anchor:
        brief["anchors"] = list(dict.fromkeys(a.anchor))
    if a.agent:
        from braindance_research.agents.bd_dgm import check

        brief["agent"] = check(json.loads(a.agent.read_text()))
    fingerprint = digest([brief, files, logs, a.seed, a.width, a.code_only, command])
    require(
        session.s.setdefault("job", fingerprint) == fingerprint,
        "Use another run name for changed inputs",
    )
    session.s["brief"] = brief
    session.s["mode"] = command
    try:
        if files and "code" not in session.s:
            session.s["code"] = inspect_code(session, a.topic, files)
            session.checkpoint()
        if command == "deep-research":
            session.s["survey"] = propose(
                session, SEED, brief, [], None, {}, survey_only=True
            )
        elif not a.code_only:
            evolve(
                session,
                brief,
                session.s.get("code"),
                logs,
                a.candidates,
                a.width,
                a.seed,
            )
    except Budget as e:
        print("Checkpointed:", e)
    finally:
        report(session)
        session.checkpoint()
        print(root / "morning.md")
        lock.close()


if __name__ == "__main__":
    main()

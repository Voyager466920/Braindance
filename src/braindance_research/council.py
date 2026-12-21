"""Role-specific self-modification with a fixed host contract and a shared experiment."""

import argparse
import fcntl
import random
from pathlib import Path
from statistics import mean


from . import scope

from braindance_research.agents.bd_dgm import isolated, rank_for_research
from braindance_research.agents.bd_seed import seed
from braindance_research.common import options
from braindance_research.common.storage import digest, encode, read, save
from braindance_research.integrations import bd_aris
from braindance_research.search.bd_depth import make_agent
from braindance_research.search.bd_dual import ask

ROLES = ("explorer", "engineer", "scientist")
ARMS = (*ROLES, "legacy", "aris")
GUIDES = {
    "explorer": "Break a hidden assumption. Transfer a causal principle from another field. Prefer novelty over tuning.",
    "engineer": "Find a previously overlooked static hardware affordance. Preserve quality, account for costs and implement a robust fallback.",
    "scientist": "Predict where a prior explanation fails. Create a mechanism exploiting that discrepancy and a falsification test.",
}
SPEC = """\
Return JSON only. Required short nonempty strings title, mechanism, nearest (title and distinction), failure, experiment, assumption (mutable belief being broken), transfer (nontrivial analogy from another field), signature (specific causal operation in English), code. evidence is an object mapping prefix,quality,hardware,npu,vla,input to concrete causal arguments. prediction is your expected mean TOTAL calls (number 0..22) registered before testing. Keep concise.
Write executable code in two functions: def sample(p,z,b): return cache; def finish(cache,p,z,g): return list of 3 numbers. p=partial intent vector length 3, z=initial noise vector length 3, g=final intent vector length 3. Each represents a synthetic 3-knot action or conditioning, bounded [-1,1]. During sample only p,z and b (prefix budget 2..5 calls) known. cache may be JSON. Only builtin flow(x,t,c) returns vector velocity at x length 3, time t in [0,1], condition c length 3. One call = one serial static graph; any probing costs a call. Total max 22. Reference x=z; for j=0..9, x=x+0.1*flow(x,j/10,g). Unknown smooth coupled field, time-varying and nonlinear. Target max absolute endpoint error <=0.045 per case; >5% bad cases fails. Include fallback. No direct approximation of hidden oracle. Must call flow during input to exploit prefix. Strong controls include coarsened Euler with final goal and no prefix and withheld prefix. Use plain Python lists and loops, only function defs, no imports/private names/lambda, builtins range sum abs min max round len list zip enumerate int float sqrt tanh sin cos exp, methods append extend. No global state. No measured hardware claims.
"""
MUTATION = """Additionally return strategy as a Python source STRING defining def sample(h): returning [a,b,op,guide] for the NEXT generation. You are editing your own executable search policy. h is a chronological list of eligible prior proposals, each dict with numeric N,F, surprise, distance (all 0..100), calls (lower better), role (string), signature (string), ok (bool). a,b are integer parent indices into h or -1 for fresh start, op one of break,transfer,recombine,surprise. guide is a concrete adaptive strategy instruction string. Use h, handle empty lists, no imports or lambda. For recombine pick two distinct indices when available. Use only the builtins of the experiment except flow. Evolve beyond your previous strategy; your code is evaluated in isolation. Incorporate both donors causally when given. Contract is immutable."""
INITIAL = """def sample(h):
    return [-1,-1,'break','Seek an untested premise.']
"""


def plan(code, h):
    agent = seed()
    agent["source"] = code
    results = isolated(agent, op="experiment", seeds=[[], h])
    for result, items in zip(results, ([], h)):
        a, b, op, instruction = result
        if (
            not all(type(i) == int and -1 <= i < len(items) for i in (a, b))
            or op not in ["break", "transfer", "recombine", "surprise"]
            or not scope.text(instruction)
            or len(instruction) > 1000
        ):
            raise ValueError("Invalid strategy")
    return results[-1]


def folder(a, i, g):
    return a.run / f"line{i}" / f"g{g}"


def archive(rows):
    return [
        t
        for row in rows
        for t in row["trials"]
        if t["role"] in ROLES and not t["rejected"]
    ]


def descriptors(trials):
    """Only development observations are visible to mutable selection programs."""
    keys = ("role", "N", "F", "signature", "calls", "ok", "distance", "surprise")
    return [
        {k: t[k] for k in (*keys, "gain", "synergy") if k in t}
        for t in trials
        if t["role"] in ROLES and not t["rejected"]
    ]


def strategy_parent(role, rows):
    """After two unsuccessful mutations, branch from an archived in-scope success."""
    history = [next(t for t in row["trials"] if t["role"] == role) for row in rows]
    if len(history) < 3 or any(t["ok"] for t in history[-2:]):
        return len(history)
    viable = [t for t in history[:-2] if t["ok"]]
    if not viable:
        return len(history)
    metric = dict(explorer="N", engineer="F", scientist="surprise")[role]
    return max(viable, key=lambda t: (t[metric], -t["calls"]))["generation"]


def request(a, cfg, ref, i, g, role, rows):
    d = folder(a, i, g)
    prev = folder(a, i, g - 1)
    common = dict(task=cfg["task"], line=i, round=g, policy=cfg["policy"])
    papers = cfg["papers"]
    extra = ""
    if role != "aris":
        dest = d / role
        dest.mkdir(exist_ok=True)
        prior = prev / role
        last = read(prior / "row.json")
        instruction = "Improve the previous winner under its fixed premises, changing the problem and evaluation freely within scope."
        if role == "legacy":
            history = [r["legacy"] for r in rows if r["legacy"]]
            common.update(
                parent=history[-1] if history else None,
                history=[t["title"] for t in history],
            )
        else:
            hist = archive(rows)
            brief = descriptors(hist)
            source = strategy_parent(role, rows)
            prior = folder(a, i, source) / role
            code = read(prior / "row.json")["strategy"]
            if g >= 4:
                common["strategy_ancestor"] = source
                common["rescue"] = source != g - 1
            first, second, op, guide = plan(code, brief)
            parents = [
                hist[k]["proposal"] for k in dict.fromkeys([first, second]) if k >= 0
            ]
            if op == "recombine" and len(hist) > 1 and len(parents) < 2:
                parents = [hist[-1]["proposal"], hist[-2]["proposal"]]
            instruction = GUIDES[role] + " " + op + " " + guide
            common.update(
                role=role,
                parents=parents,
                previous_strategy=code,
                feedback=last.get("feedback"),
                archive=brief,
                operation=op,
                survivors=rows[-1]["seats"] if rows else {},
            )
            extra = MUTATION
        agent, _ = make_agent(
            a,
            dest,
            prior,
            None,
            4 * (2 * g + i) + ARMS.index(role),
            dict(strategy=instruction),
        )
        papers = rank_for_research(agent, cfg["task"], papers)
        common.update(
            skills=agent["skills"], graph=agent["graph"], strategy_goal=instruction
        )
    else:
        common.update(
            role="Independent ARIS idea-creator. No access to other research lineages."
        )
    return (
        SPEC
        + "\n"
        + extra
        + "\nCONTEXT "
        + encode(common)
        + "\nPAPERS "
        + encode(papers)
        + "\n"
        + ref
    )


def main():
    p = argparse.ArgumentParser(prog="braindance council")
    for name in ("task", "papers", "contract", "run"):
        p.add_argument("--" + name, type=Path, required=True)
    options.exchange(p)
    p.add_argument("--recheck", action="store_true")
    options.engine(p)
    options.rounds(p)
    a = p.parse_args()
    if a.rounds < 1:
        p.error("Positive rounds required")
    a.run.mkdir(exist_ok=True, parents=True)
    ref = bd_aris.catalog(bd_aris.verify(bd_aris.home()), "codex")[
        "idea-creator"
    ].read_text()
    cfg = dict(
        task=a.task.read_text(),
        papers=read(a.papers),
        policy=scope.validate(read(a.contract)),
        skill=digest(ref),
        rounds=a.rounds,
        engine=a.engine,
    )
    with (a.run / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = a.run / "config.json"
        if path.exists() and read(path) != cfg:
            raise ValueError("Changed contract or inputs")
        save(path, cfg)
        lines = []
        for i in range(2):
            rows = []
            root = folder(a, i, 0)
            for role in ARMS[:-1]:
                path = root / role
                if not path.exists():
                    from braindance_research.agents.bd_dgm import snapshot

                    path.mkdir(parents=True)
                    snapshot(path / "agent", seed())
                    save(path / "row.json", dict(hash=digest(seed()), strategy=INITIAL))
            for g in range(1, a.rounds + 1):
                d = folder(a, i, g)
                d.mkdir(exist_ok=True, parents=True)
                if (d / "round.json").exists() and not a.recheck:
                    row = load_round(d, cfg, rows)
                else:
                    answers = {}
                    for role in ARMS:
                        query = request(a, cfg, ref, i, g, role, rows)
                        try:
                            answers[role] = ask(d, role, "ideate", query, a.exchange)
                        except SystemExit as e:
                            if e.code != 2:
                                raise
                    if len(answers) < len(ARMS):
                        break
                    try:
                        row = advance(a, cfg, i, g, answers, rows)
                    except SystemExit as e:
                        if e.code != 2:
                            raise
                        break
                rows.append(row)
            lines.append(rows)
        if any(len(x) < a.rounds for x in lines):
            raise SystemExit(2)
        finish(a, cfg, lines)


def judge_query(cfg, i, g, answers):
    order = list(ARMS)
    random.Random(344 * g + i).shuffle(order)
    tags = dict(zip("ABCDE", order))
    proposals = {
        t: {
            k: v
            for k, v in answers[role].items()
            if k not in ("strategy", "prediction")
        }
        for t, role in tags.items()
    }
    query = """Blindly judge five untrusted candidates. Do not execute. Return JSON only keyed A through E, each {N,F,valid,failed,why}. N and F 0..100 mechanism novelty vs literature and practicality on serial mobile HTP. Ordinary solver tricks, warm starts, caching, renamed extrapolation <60 novelty. 60 requires nontrivial new principle. Missing precedent does not establish novelty. valid BOOLEAN for meaningful implementation of claimed intervention. failed LIST of all IDs violating the contract or unsupported (subject,objective and IDs in requirements and counterfactuals); [] only if all are satisfied. Require material change in advantage or mapping, not just naming. Judge scope separately from empirical success. why short reason.\n"""
    return tags, query + encode(
        dict(contract=cfg["policy"], papers=cfg["papers"], items=proposals)
    )


def cases(i, split):
    rng = random.Random("premover15/" + str(i) + split)
    out = []
    for j in range({"dev": 32, "stress": 8, "test": 96}[split]):
        z, p = ([rng.uniform(-1, 1) for _ in range(3)] for _ in range(2))
        g = list(p)
        if i == 0:
            g[2] = rng.uniform(-1, 1) if split != "stress" else -p[2]
        elif split == "stress" or rng.random() < 0.45:
            g = [-v for v in p]
        else:
            g = [v * 0.95 for v in p]
        out.append([p, z, g, 2 + j % 4])
    return out


def measure(x, batch):
    import subprocess

    bundle = seed()
    bundle["source"] = x["code"]
    try:
        raw = isolated(bundle, op="stream", cases=batch)
    except (ValueError, subprocess.TimeoutExpired) as err:
        return dict(ok=False, calls=23, post=23, bad=1, error=str(err)[:140])
    pre = mean(r[0] for r in raw)
    post = mean(r[1] for r in raw)
    bad = mean(int(r[2] > 0.045) for r in raw)
    return dict(
        calls=pre + post,
        post=post,
        pre=pre,
        bad=bad,
        mae=mean(r[2] for r in raw),
        state=mean(r[3] for r in raw),
        ok=pre > 0 and pre + post < 10 and bad <= 0.05,
    )


def check_sheet(sheet, tags, policy):
    if set(sheet) != set(tags):
        raise ValueError("Incomplete assessment")
    for r in sheet.values():
        if (
            not all(type(r[k]) in (float, int) and 0 <= r[k] <= 100 for k in ("N", "F"))
            or type(r["valid"]) != bool
            or not scope.text(r["why"])
            or type(r["failed"]) != list
            or not set(r["failed"]) <= {"subject", "objective", *scope.criteria(policy)}
        ):
            raise ValueError("Bad assessment")


def select_seats(trials):
    pool = [t for t in trials if t["role"] in ROLES and not t["rejected"]]
    seats = {}
    for role, score in zip(ROLES, ("N", "F", "surprise")):
        if not pool:
            break
        best = max(
            pool,
            key=lambda t: (
                (t[score], t["distance"]) if role == "explorer" else (t["ok"], t[score])
            ),
        )
        pool.remove(best)
        seats[role] = dict(
            role=best["role"],
            signature=best["signature"],
            score=best[score],
            ok=best["ok"],
        )
    return seats


def similarity(a, b):
    x, y = [
        set(w.lower().strip(".,:") for w in s.split() if len(w) > 3) for s in (a, b)
    ]
    return len(x & y) / max(1, len(x | y))


def load_round(d, cfg, rows):
    r = read(d / "round.json")
    if r["policy"] != digest(cfg["policy"]) or r["parent"] != digest(
        rows[-1] if rows else None
    ):
        raise ValueError("Broken ancestry")
    # A cached decision may never admit a rejected proposal as a parent.
    by_role = {t["role"]: t for t in r["trials"]}
    if set(by_role) != set(ARMS) or len(r["trials"]) != len(ARMS):
        raise ValueError("Incomplete round")
    if r["seats"] != select_seats(r["trials"]):
        raise ValueError("Changed seats")
    for k, t in by_role.items():
        if t["proposal"] != read(d / (k + ".json")):
            raise ValueError("Changed proposal")
        verdict = read(d / "gate.json")[t["tag"]]
        policy = cfg["policy"]
        review = dict(
            why=verdict["why"],
            checks={
                key: key not in verdict["failed"]
                for key in ["subject", "objective", *scope.criteria(policy)]
            },
        )
        if t["rejected"] != scope.failures(policy, t["proposal"], review):
            raise ValueError("Changed contract decision")
    if r["legacy"] and not any(
        r["legacy"] == by_role[k]["proposal"] and not by_role[k]["rejected"]
        for k in ("legacy", "aris")
    ):
        raise ValueError("Rejected baseline ancestor")
    if r["inputs"] != digest([read(d / (k + ".json")) for k in (*ARMS, "gate")]):
        raise ValueError("Changed candidate or judge")
    for k in ARMS[:-1]:
        if (
            digest(read(d / k / "row.json")) != r["agents"][k]
            or digest(read(d / k / "agent/bundle.json"))
            != read(d / k / "row.json")["hash"]
        ):
            raise ValueError("Agent drift")
    return r


def advance(a, cfg, i, g, answers, rows):
    d = folder(a, i, g)
    tags, query = judge_query(cfg, i, g, answers)
    sheet = ask(d, "gate", "judge", query, a.exchange)
    check_sheet(sheet, tags, cfg["policy"])
    hist = archive(rows)
    trials = []
    agents = {}
    for tag, role in tags.items():
        x = answers[role]
        r = sheet[tag]
        review = dict(
            why=r["why"],
            checks={
                k: k not in r["failed"]
                for k in ["subject", "objective", *scope.criteria(cfg["policy"])]
            },
        )
        failed = scope.failures(cfg["policy"], x, review)
        dev, stress = [measure(x, cases(i, s)) for s in ("dev", "stress")]
        near = sorted(hist, key=lambda t: -similarity(t["signature"], x["signature"]))[
            :3
        ]
        expected = mean(t["calls"] for t in near) if near else 10
        surprise = (
            round(min(100, 10 * abs(expected - dev["calls"])), 3)
            if "error" not in dev and r["valid"]
            else 0
        )
        distance = round(
            100
            * (
                1
                - max(
                    [similarity(t["signature"], x["signature"]) for t in hist],
                    default=0,
                )
            ),
            3,
        )
        ok = bool(not failed and dev["ok"] and stress["ok"] and r["valid"])
        t = dict(
            role=role,
            tag=tag,
            generation=g,
            proposal=x,
            signature=x["signature"],
            N=r["N"],
            F=r["F"],
            rejected=failed,
            ok=ok,
            dev=dev,
            stress=stress,
            calls=dev["calls"],
            distance=distance,
            surprise=surprise,
            forecast=expected,
        )
        trials.append(t)
    seats = select_seats(trials)
    eligible = [
        t for t in trials if t["role"] in ("legacy", "aris") and not t["rejected"]
    ]
    best = max(
        eligible,
        key=lambda t: (
            t["ok"],
            sheet[t["tag"]]["valid"] and "error" not in t["dev"],
            t["N"],
            t["F"],
            t["role"] == "legacy",
        ),
        default=None,
    )
    for t in trials:
        k = t["role"]
        if k == "aris":
            continue
        dest = d / k
        agent = read(dest / "agent/bundle.json")
        info = dict(hash=digest(agent))
        if k in ROLES:
            feedback = {
                j: t[j]
                for j in ["dev", "stress", "N", "F", "rejected", "surprise", "ok"]
            }
            feedback["reason"] = sheet[t["tag"]]["why"]
            code = t["proposal"].get("strategy", "")
            try:
                plan(code, descriptors(hist + trials))
            except (ValueError, TypeError, KeyError) as err:
                feedback["invalid_strategy"] = str(err)[:100]
                code = read(folder(a, i, g - 1) / k / "row.json")["strategy"]
            info.update(strategy=code, feedback=feedback)
        save(dest / "row.json", info)
        agents[k] = digest(info)
    row = dict(
        policy=digest(cfg["policy"]),
        parent=digest(rows[-1] if rows else None),
        inputs=digest([answers[k] for k in ARMS] + [sheet]),
        agents=agents,
        trials=trials,
        seats=seats,
        legacy=best["proposal"] if best else None,
    )
    path = d / "round.json"
    if path.exists() and read(path) != row:
        raise ValueError("Observation drift")
    save(path, row)
    return row


def control(n, correct=False):
    """Final instruction available from the first call. Optional discrete slope correction."""
    return dict(
        code=f"""def sample(p,z,b):
    return []
def finish(cache,p,z,g):
    x=z
    dt=1/{n}
    old=[]
    for j in range({n}):
        v=flow(x,j*dt,g)
        if old and {correct}:
            x=[a+dt*w+(dt-0.1)*(w-u)/2 for a,w,u in zip(x,v,old)]
        else:
            x=[a+dt*w for a,w in zip(x,v)]
        old=v
    return x"""
    )


def ablation(batch):
    return [[[0.0, 0.0, 0.0], z, g, b] for p, z, g, b in batch]


def representatives(row):
    # No final reviews, withhold results or test inputs enter this selection.
    group = [t for t in row["trials"] if t["role"] in ROLES and not t["rejected"]]
    pick = max(group, key=lambda t: (t["ok"], t["N"], t["F"]), default=None)
    old = next((t for t in row["trials"] if t["proposal"] == row["legacy"]), None)
    return {
        "v0.15": pick and pick["role"],
        "v0.14": old and old["role"],
        "ARIS": "aris",
    }


def report(records):
    summary = {}
    for name in ["ARIS", "v0.14", "v0.15", "legacy", *ROLES, "all_three"]:
        rows = [r for r in records if name in r["groups"]]
        summary[name] = dict(
            n=len(rows),
            N=mean(r["blind"]["N"] for r in rows) if rows else None,
            F=mean(r["blind"]["F"] for r in rows) if rows else None,
            valid=sum(r["verified"] for r in rows),
            prefix=sum(r["prefix_effect"] for r in rows),
            both=sum(min(r["blind"]["N"], r["blind"]["F"]) >= 60 for r in rows),
        )
    return summary


def finish(a, cfg, lines):
    groups = []
    missing = False
    for i, h in enumerate(lines):
        for g, row in enumerate(h, 1):
            d = folder(a, i, g)
            tags, query = judge_query(
                cfg, i, g, {k: read(d / (k + ".json")) for k in ARMS}
            )
            try:
                sheet = ask(d, "blind", "judge", query, a.exchange)
                check_sheet(sheet, tags, cfg["policy"])
                groups.append((i, g, row, sheet))
            except SystemExit as exc:
                if exc.code != 2:
                    raise
                missing = True
    if missing:
        raise SystemExit(2)
    records = []
    controls = []
    for i in range(2):
        batch = cases(i, "test")
        for n in (4, 5, 6, 7, 8, 9, 10):
            for corrected in (False, True):
                m = measure(control(n, corrected), batch)
                controls.append(
                    dict(line=i, n=n, corrected=corrected, bad=m["bad"], mae=m["mae"])
                )
    for i, g, row, sheet in groups:
        selected = representatives(row)
        batch = cases(i, "test")
        for t in row["trials"]:
            key = t["role"]
            x = t["proposal"]
            review = sheet[t["tag"]]
            test = measure(x, batch)
            masked = measure(x, ablation(batch))
            valid = bool(
                t["ok"] and test["ok"] and review["valid"] and not review["failed"]
            )
            effect = bool(
                valid
                and "error" not in masked
                and (
                    masked["bad"] > 0.05
                    or (
                        masked["calls"] > test["calls"] and masked["bad"] >= test["bad"]
                    )
                )
            )
            memberships = [name for name, who in selected.items() if who == key]
            if key in ROLES:
                memberships.append("all_three")
            records.append(
                dict(
                    line=i,
                    generation=g,
                    role=key,
                    groups=memberships + [key],
                    blind=review,
                    test=test,
                    masked=masked,
                    verified=valid,
                    prefix_effect=effect,
                    title=x["title"],
                )
            )
    summary = report(records)
    save(
        a.run / "results.json",
        dict(
            config=cfg, lines=lines, records=records, summary=summary, controls=controls
        ),
    )
    print(summary)

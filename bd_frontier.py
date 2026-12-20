"""Evolve research questions while retaining a fixed, independently measured anchor."""

import argparse
import ast
import fcntl
import random
from pathlib import Path
from statistics import mean

import bd_adaptive as base
import bd_aris
from bd_depth import CONTRACT, ROOTS, folder, founder
from bd_dual import ask, encode, read
from bd_open import validate
from bd_runtime import digest, save

SIGNAL = """def sample(seed):
    s=seed
    x=[]
    for j in range(112):
        s=s*48271%2147483647
        x.append(s%4096-2048)
    if seed%4==0:x[:96]=x[:12]*8
    if seed%4==1:x[:48]=[x[0]]*48
    if seed%4==2:x[32:48]=x[96:]
    return [x[:96],x[96:]]
"""
SENSOR = [
    {
        "title": "Template retrieval",
        "mechanism": "Find exact earliest minimum and squared distance of a 16-sample template over signed 12-bit readings.",
        "oracle": SIGNAL
        + """def reference(data):
    x,t=data
    d=[sum((x[i+j]-t[j])**2 for j in range(16)) for i in range(81)]
    return [d.index(min(d)),min(d)]
""",
    },
    {
        "title": "Boundary detection",
        "mechanism": "Find earliest split with maximum absolute difference of consecutive 16-sample sums. Return split and magnitude.",
        "oracle": SIGNAL
        + """def reference(data):
    x,t=data
    d=[abs(sum(x[i-16:i])-sum(x[i:i+16])) for i in range(16,81)]
    return [16+d.index(max(d)),max(d)]
""",
    },
]
PAPERS = [
    {
        "title": "UCR Suite",
        "url": "https://www.cs.ucr.edu/~eamonn/UCRsuite.html",
        "abstract": "Exact time series subsequence search with pruning and early abandoning for ED and DTW.",
    },
    {
        "title": "Window sliding segmentation",
        "url": "https://centre-borelli.github.io/ruptures-docs/user-guide/detection/window/",
        "abstract": "A discrepancy between neighboring windows identifies a candidate change point.",
    },
    {
        "title": "Matrix Profile",
        "url": "https://www.cs.ucr.edu/~eamonn/Top_Ten_Things_Matrix_Profile.pdf",
        "abstract": "Distance profiles and joins for time-series subsequences.",
    },
]
TASK = "Low-power machine vibration monitoring on a microcontroller, signed 12-bit observations. Find novel practical mechanisms beyond window tuning. No real hardware available. Include buffer and arithmetic costs."


def sensor_stress(root):
    return (
        root["oracle"].replace("def sample(seed):", "def normal(seed):")
        + """
def sample(seed):
    x,t=normal(seed)
    k=seed%6
    if k==0:x=[2047]*96
    if k==1:x=[-2048,2047]*48
    if k==2:x=[-2048]*48+[2047]*48
    if k==3:x=[0]*95+[1]
    if k==4:x=t*6
    if k==5:x=[0]*96
    return [x,t]
"""
    )


def aris(a, cfg, ref, i):
    root = cfg["roots"][i]
    prev = read(folder(a, "", i, 0) / "row.json")["proposal"]
    contract = CONTRACT.replace(
        "def sample(data)", "def sample(data, enabled=True)"
    ).replace(
        "change the parent's computation while preserving its research question",
        "generate a distinct research idea using the common kernel",
    )
    if a.topic == "sensor":
        contract = contract.replace("fixed-shape HTP", "embedded MCU")
    contract += " False removes only the new mechanism, both modes exact. Generate independent ARIS ideas. No evolving agent or donor. Avoid repeats."
    history = []
    for g in range(1, a.rounds + 1):
        d = folder(a, "", i, g)
        d.mkdir(exist_ok=True, parents=True)
        path = d / "row.json"
        if not path.exists():
            errors = []
            for k in range(4):
                key = f"candidate{k}"
                prompt = (
                    contract
                    + "\n"
                    + encode(
                        {
                            "root": root,
                            "task": cfg["task"],
                            "papers": cfg["papers"],
                            "avoid": history,
                            "errors": errors,
                        }
                    )
                    + "\nARIS reference:\n"
                    + ref
                )
                x = ask(d, key, "ideate", prompt, a.exchange)
                try:
                    validate(x)
                    issue = base.switch_issue(x["code"])
                    if issue:
                        raise ValueError(issue)
                    if x["title"] in history:
                        raise ValueError("Repeat")
                    v = base.trial(d, key, root["oracle"], x, prev, "dev")
                    if not v["exact"]:
                        raise ValueError(v["error"])
                    save(
                        path,
                        {
                            "proposal": x,
                            "key": key,
                            "line": i,
                            "generation": g,
                            "dev": v,
                        },
                    )
                    break
                except ValueError as e:
                    errors.append(str(e))
            else:
                raise ValueError(errors)
        history.append(read(path)["proposal"]["title"])
    return True


def main():
    p = argparse.ArgumentParser(prog="braindance frontier")
    p.add_argument("--run", required=True, type=Path)
    p.add_argument("--topic", choices=["sensor", "vla"], required=True)
    p.add_argument(
        "--arm", choices=["aris", "adaptive", "frontier"], default="frontier"
    )
    p.add_argument("--exchange", action="store_true")
    p.add_argument("--backend", choices=["codex", "claude"], default="codex")
    p.add_argument("--rounds", type=int, default=10)
    p.add_argument("--task", type=Path)
    p.add_argument("--papers", type=Path)
    for name in ["aris", "adaptive", "frontier"]:
        p.add_argument("--" + name, type=Path)
    a = p.parse_args()
    if any([a.aris, a.adaptive, a.frontier]):
        if not all([a.aris, a.adaptive, a.frontier]):
            p.error("Supply three result paths")
        return compare(a)
    if a.rounds < 10:
        p.error("At least ten rounds")
    if a.topic == "vla" and not (a.task and a.papers):
        p.error("Provide --task and --papers")
    a.engine = "local"
    a.solo = False
    a.run.mkdir(parents=True, exist_ok=True)
    ref = bd_aris.catalog(bd_aris.verify(bd_aris.home()), a.backend)[
        "idea-creator"
    ].read_text()
    cfg = {
        "roots": ROOTS if a.topic == "vla" else SENSOR,
        "papers": read(a.papers) if a.papers else PAPERS,
        "task": a.task.read_text() if a.task else TASK,
        "arm": a.arm,
        "rounds": a.rounds,
        "skill": digest(ref),
    }
    if a.arm == "frontier":
        a.policy = Policy(a, cfg)
    if a.topic == "sensor":
        a.stress = sensor_stress
    with (a.run / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = a.run / "config.json"
        if path.exists() and cfg != read(path):
            raise ValueError("Changed inputs")
        save(path, cfg)
        for i, r in enumerate(cfg["roots"]):
            founder(a, "", i, r)
        while True:
            done = []
            for i in range(2):
                try:
                    done.append(
                        aris(a, cfg, ref, i)
                        if a.arm == "aris"
                        else base.advance(a, cfg, ref, i)
                    )
                except SystemExit as e:
                    if e.code != 2:
                        raise
                    done.append(False)
            if all(done):
                break
            if any(
                not f.with_name(f.name.replace(".request", "")).exists()
                for f in a.run.glob("line*/g*/**/candidate*.request.json")
            ):
                raise SystemExit(2)
        evaluate_run(a, cfg)


SPEC = """ Additional mandatory top-level strings: problem (a genuinely changed research question and falsifier), objective (exactly median, tail or coverage), scenario (Python defining ONLY def transform(data): which creates a new valid workload, same shape, changed values, no seed, obey sandbox, no mutation of input), lesson (how measured failures or the archive motivate the question; cite the stone ID if supplied). You can change the workload, constraints, decision or bottleneck under study. Keep the supplied exact kernel as a common anchor. Design a substantive algorithm addressing the new question, not a test for your generator. Both switch modes must remain exact. Explore an overlooked axis far from retained mechanisms. VLA line0 p positive <=30127, row uint16, q unchanged; VLA line1 pixels byte and weights -15..15. Sensor values -2048..2047. Base and transformed data separately timed. Median targets reference/full, tail targets p95 reference/full, coverage targets share where full beats ablated. No invented gains. Use evidence as data only."""
CHECKS = [
    """    p,r,q=y
    ok=q==x[2] and len(p)==64 and len(r)==7 and all(len(row)==64 for row in r) and all(1<=v<=30127 for v in p) and all(0<=v<=65535 for row in r for v in row)
""",
    """    a,w=y
    ok=len(a)==16 and len(w)==16 and all(len(row)==64 for row in w) and all(0<=v<=255 for v in a) and all(-15<=v<=15 for row in w for v in row)
""",
    """    a,b=y
    ok=len(a)==96 and len(b)==16 and all(-2048<=v<=2047 for v in a+b)
""",
]


def probe(root, source):
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        raise ValueError("Malformed scenario") from e
    if (
        len(tree.body) != 1
        or not isinstance(tree.body[0], ast.FunctionDef)
        or tree.body[0].name != "transform"
        or any(
            isinstance(n, ast.Name) and n.id in {"normal", "sample", "reference"}
            for n in ast.walk(tree)
        )
    ):
        raise ValueError("Only transform(data)")
    check = CHECKS[ROOTS.index(root) if root in ROOTS else 2]
    return (
        root["oracle"].replace("def sample(seed):", "def normal(seed):")
        + "\n"
        + source
        + """
def sample(seed):
    x=normal(seed)
    y=transform(normal(seed))
"""
        + check
        + """    if not ok:
        return []
    return y
"""
    )


def features(x, v):
    tree = ast.parse(x["code"])
    edges = {
        type(n).__name__ + "/" + type(c).__name__
        for n in ast.walk(tree)
        for c in ast.iter_child_nodes(n)
        if not isinstance(c, (ast.Name, ast.Constant, ast.Load, ast.Store))
    }
    return {
        "edges": sorted(edges),
        "profile": [
            round(min(2, v[k]) / 2, 3) for k in ["speedup", "gain", "parent_gain"]
        ]
        + [v["wins"] / v["n"]],
    }


def distance(a, b):
    x, y = set(a["edges"]), set(b["edges"])
    return 0.65 * (1 - len(x & y) / max(1, len(x | y))) + 0.35 * mean(
        abs(u - v) for u, v in zip(a["profile"], b["profile"])
    )


def score(v, obj):
    if obj == "tail":
        return v["p95_ns"][0] / v["p95_ns"][1]
    if obj == "coverage":
        return v["wins"] / v["n"]
    return v["speedup"]


class Policy:
    def __init__(self, a, cfg):
        self.a = a
        self.cfg = cfg

    def past(self, i, g):
        return {
            f"g{k}/{branch}": item
            for k in range(1, g)
            for branch, item in read(folder(self.a, "", i, k) / "row.json")[
                "options"
            ].items()
        }

    def memory(self, i, g):
        past = self.past(i, g)
        archived = sorted(past, key=lambda k: past[k]["distance"], reverse=True)[:4]
        used = {v["stone"] for v in past.values()}
        failed = [
            k for k, v in past.items() if k not in used and not base.supported(v["dev"])
        ]
        pick = max(failed, key=lambda k: past[k]["distance"], default=None)
        return archived, pick

    def prepare(self, contract, data, i, g):
        past = self.past(i, g)
        top, stone = self.memory(i, g)

        def brief(k):
            x = past[k]
            return {
                "id": k,
                "mechanism": x["proposal"]["mechanism"],
                "problem": x["question"]["problem"],
                "dev": x["dev"],
                "probe": x["probe_dev"],
                "objective": x["question"]["objective"],
            }

        data.update(
            archive=[brief(k) for k in top],
            stone=brief(stone) if stone else None,
            previous_question=read(folder(self.a, "", i, g - 1) / "row.json").get(
                "question"
            ),
        )
        return contract.replace(
            "while preserving its research question",
            "while preserving the anchor output",
        ) + SPEC, data

    def unpack(self, x):
        return {
            k: v
            for k, v in x.items()
            if k not in ("problem", "objective", "scenario", "lesson")
        }

    def assess(self, x, d, key, i, g, v, prev):
        p = self.unpack(x)
        q = {k: x.get(k) for k in ["problem", "objective", "scenario", "lesson"]}
        if not all(isinstance(t, str) and t.strip() for t in q.values()) or q[
            "objective"
        ] not in ("median", "tail", "coverage"):
            raise ValueError("Missing question fields")
        past = self.past(i, g)
        top, stone = self.memory(i, g)
        if stone and stone not in q["lesson"]:
            raise ValueError("Cite " + stone + " in lesson")
        oracle = probe(self.cfg["roots"][i], q["scenario"])
        if any(
            z["question"]["problem"] == q["problem"]
            or ast.dump(ast.parse(z["question"]["scenario"]))
            == ast.dump(ast.parse(q["scenario"]))
            for z in past.values()
        ):
            raise ValueError("Change the question and workload")
        obs = base.trial(d, key, oracle, p, prev, "probe-dev")
        if not obs["exact"]:
            raise ValueError(obs["error"])
        raw = read(d / (key + "-probe-dev.json"))["raw"]
        anchor = read(d / (key + "-dev.json"))["raw"]
        if all(u[0] == w[0] for u, w in zip(raw, anchor)):
            raise ValueError("Need a workload changing at least one reference result")
        f = features(p, v)
        ds = sorted(distance(f, z["features"]) for z in past.values())
        return {
            "question": q,
            "features": f,
            "distance": round(mean(ds[:3]), 5) if ds else 0,
            "stone": stone,
            "archive": top,
            "probe_dev": obs,
            "utility": score(obs, q["objective"]),
        }

    def select(self, options):
        # No loss of the v0.10 cross acceptance gates.
        if base.choose(options) == "cross":
            x = options["cross"]
            if x["distance"] >= options["solo"]["distance"] or x["utility"] > score(
                x["dev"], x["question"]["objective"]
            ):
                return "cross"
        return "solo"


def evaluate_run(a, cfg):
    rows = []
    if a.arm == "aris":
        for i, root in enumerate(cfg["roots"]):
            prev = read(folder(a, "", i, 0) / "row.json")["proposal"]
            for g in range(1, a.rounds + 1):
                d = folder(a, "", i, g)
                r = read(d / "row.json")
                if r["proposal"] != read(d / (r["key"] + ".json")):
                    raise ValueError("Changed response")
                for split, oracle in [
                    ("dev", root["oracle"]),
                    ("test", root["oracle"]),
                    ("stress", getattr(a, "stress", base.adverse)(root)),
                ]:
                    result = base.trial(d, r["key"], oracle, r["proposal"], prev, split)
                    if split == "dev" and r[split] != result:
                        raise ValueError("Changed dev")
                    r[split] = result
                rows.append(dict(r, selected=True, branch="solo"))
    else:
        rows = base.collect(a, cfg)
    if a.arm == "frontier":
        for r in rows:
            i, g = r["line"], r["generation"]
            d = folder(a, "", i, g) / r["branch"]
            prev = read(folder(a, "", i, g - 1) / "row.json")["proposal"]
            q = r["question"]
            x = dict(r["proposal"], **q)
            checks = a.policy.assess(x, d, r["key"], i, g, r["dev"], prev)
            if any(r[k] != v for k, v in checks.items()):
                raise ValueError("Broken novelty or stone history")
            oracle = probe(cfg["roots"][i], q["scenario"])
            v = base.trial(d, r["key"], oracle, r["proposal"], prev, "probe-test")
            r["probe_test"] = v
            r["test_utility"] = score(v, q["objective"]) if v["exact"] else None
            r["target_supported"] = base.supported(v) and base.supported(r["probe_dev"])
        save(
            a.run / "archive.json",
            {str(i): a.policy.memory(i, a.rounds + 1)[0] for i in range(2)},
        )
    save(a.run / "results.json", {"config": cfg, "rows": rows})
    print(len(rows), "submissions", sum(r["selected"] for r in rows), "selected")


def compare(a):
    ref = bd_aris.catalog(bd_aris.verify(bd_aris.home()), a.backend)[
        "novelty-check"
    ].read_text()
    peers = []
    cfg = None
    for name, path in [("ARIS", a.aris), ("v0.10", a.adaptive), ("v0.11", a.frontier)]:
        old = read(path)
        if a.topic in old:
            old = old[a.topic]
        expected = {"ARIS": "aris", "v0.10": "adaptive", "v0.11": "frontier"}[name]
        if old["config"].get("arm", expected) != expected:
            raise ValueError("Mislabeled comparison arm")
        if not cfg:
            cfg = old["config"]
        if any(
            cfg[k] != old["config"][k] for k in ("task", "papers", "roots", "rounds")
        ):
            raise ValueError("Mismatched baseline")
        items = [r for r in old["rows"] if r.get("selected")]
        if sorted((r["line"], r["generation"]) for r in items) != [
            (i, g) for i in range(2) for g in range(1, cfg["rounds"] + 1)
        ]:
            raise ValueError("Incomplete arm")
        for r in items:
            peers.append(
                {
                    **{
                        k: r[k]
                        for k in [
                            "line",
                            "generation",
                            "proposal",
                            "dev",
                            "test",
                            "stress",
                            "branch",
                        ]
                    },
                    "method": name,
                }
            )
    if cfg["roots"] != (ROOTS if a.topic == "vla" else SENSOR):
        raise ValueError("Wrong topic")
    random.Random(73721).shuffle(peers)
    pool = {f"R{i:03}": r for i, r in enumerate(peers)}
    a.run.mkdir(parents=True, exist_ok=True)
    keyfile = a.run / "key.json"
    if keyfile.exists() and read(keyfile) != pool:
        raise ValueError("Changed comparison")
    save(keyfile, pool)
    pending = False
    target = (
        "one active HTP graph on mobile VLA"
        if a.topic == "vla"
        else "MCU machine vibration sensor with bounded memory and integer widths"
    )
    for offset in range(0, len(peers), 6):
        group = list(pool)[offset : offset + 6]
        for judge in "AB":
            ordered = group if judge == "A" else group[::-1]
            items = {
                tag: {
                    k: pool[tag]["proposal"][k]
                    for k in ("title", "mechanism", "assumptions", "nearest")
                }
                for tag in ordered
            }
            import json

            prompt = (
                base.RUBRIC
                + target
                + "\n"
                + json.dumps(items, ensure_ascii=False)
                + "\nLiterature:\n"
                + encode(cfg["papers"])
                + "\nARIS reference:\n"
                + ref
            )
            try:
                sheet = ask(
                    a.run, f"judge{judge}{offset // 6:02}", "judge", prompt, a.exchange
                )
            except SystemExit as e:
                if e.code != 2:
                    raise
                pending = True
                continue
            if set(sheet) != set(group):
                raise ValueError("Missing ratings")
            for tag, v in sheet.items():
                if (
                    set(v) != {"N", "F", "why"}
                    or not isinstance(v["why"], str)
                    or not v["why"].strip()
                    or not all(
                        type(v[k]) in (int, float) and 0 <= v[k] <= 100 for k in "NF"
                    )
                ):
                    raise ValueError("Bad rating")
                pool[tag].setdefault("reviews", {})[judge] = v
    if pending:
        raise SystemExit(2)
    for r in peers:
        for k in "NF":
            r[k] = mean(v[k] for v in r["reviews"].values())
        r["passes"] = all(r[k]["exact"] for k in ("dev", "test", "stress"))
        r["gain"] = r["passes"] and all(base.supported(r[k]) for k in ("dev", "test"))
    summary = {}
    for name in ("ARIS", "v0.10", "v0.11"):
        rows = [r for r in peers if r["method"] == name]
        summary[name] = {
            "N": mean(r["N"] for r in rows),
            "F": mean(r["F"] for r in rows),
            "both": sum(min(r["N"], r["F"]) >= 60 for r in rows),
            "exact": sum(r["passes"] for r in rows),
        }
    save(a.run / "comparison.json", {"stats": summary, "rows": pool})
    print(summary)


# Fixed by the evaluator, independent of generated workload descriptions.
SHIFTS = [
    """    p,r,q=normal(seed+7993917)
    p[seed%64]=9000
    p[(seed+17)%64]=9500
    for row in r:
        row[8:32]=row[:8]*3
    return [p,r,q]
""",
    """    x,w=normal(seed+7993917)
    x[4:8]=x[:4]
    x[-1]=(x[-2]+1)%256
    for row in w:
        for i in range(seed%3,64,3):
            row[i]=0
    return [x,w]
""",
    """    x,t=normal(seed+7993917)
    x[12:36]=x[36:60]
    x[61:77]=t
    x[61+seed%16]=2047
    return [x,t]
""",
    """    x,t=normal(seed+7993917)
    x=[max(-2048,min(2047,(v//8)+19*i-1100)) for i,v in enumerate(x)]
    x[seed%96]=-2048
    return [x,t]
""",
]


def shifted(topic, i):
    r = (ROOTS if topic == "vla" else SENSOR)[i]
    return (
        r["oracle"].replace("def sample(seed):", "def normal(seed):")
        + "\ndef sample(seed):\n"
        + SHIFTS[i if topic == "vla" else i + 2]
    )


def replay(path, topic, dest):
    from bd_depth import measure

    dest.mkdir(parents=True, exist_ok=True)
    pool = read(path)
    if topic in pool:
        pool = pool[topic]["rows"]
    scores = {}
    for tag, r in pool.items():
        if not tag.startswith("R") or not tag[1:].isdigit() or r["line"] not in (0, 1):
            raise ValueError("Unexpected replay ID or lineage")
        oracle = shifted(topic, r["line"])
        code = r["proposal"]["code"]
        stamp = digest([code, oracle])
        f = dest / (tag + ".json")
        if not f.exists():
            save(f, dict(measure(oracle, code, "test"), stamp=stamp))
        data = read(f)
        if data["stamp"] != stamp:
            raise ValueError("Replay changed")
        scores[tag] = data["summary"]
    save(dest / "shift.json", scores)
    print(len(scores), "replays", sum(r["exact"] for r in scores.values()), "exact")


def report(topic, comparison, evolution, shift, audit):
    """Combine anonymous ratings, numerical ablations and independent code checks."""
    pool = read(comparison)["rows"]
    shifted_results = read(shift)
    judgments = read(audit)
    history = read(evolution)
    selected = {
        (r["line"], r["generation"]): r for r in history["rows"] if r["selected"]
    }
    if set(pool) != set(shifted_results) or not set(judgments) <= set(pool):
        raise ValueError("Mismatched evaluation")
    for tag, r in pool.items():
        r["shift"] = shifted_results[tag]
        r["exact"] = r["passes"] and r["shift"]["exact"]
        if r["method"] == "v0.11":
            v = selected[r["line"], r["generation"]]
            if v["proposal"] != r["proposal"]:
                raise ValueError("Changed proposal")
            for k in (
                "question",
                "distance",
                "stone",
                "archive",
                "probe_dev",
                "probe_test",
                "target_supported",
                "trigger",
                "hash",
                "parent",
                "transfer",
            ):
                r[k] = v[k]
        if r["gain"] or r["method"] == "v0.11":
            audit_row = judgments[tag]
            if type(audit_row.get("valid")) is not bool or not audit_row.get("why"):
                raise ValueError("Invalid audit")
            r["audit"] = audit_row
        r["verified"] = r["gain"] and r["exact"] and r["audit"]["valid"]
        r["qualified"] = (
            r["verified"]
            and min(r["N"], r["F"]) >= 60
            and all(
                r[k]["speedup"] > 1 and r[k]["p95_ns"][1] <= r[k]["p95_ns"][0]
                for k in ("dev", "test", "shift")
            )
        )
    stats = {}
    for method in ("ARIS", "v0.10", "v0.11"):
        group = [r for r in pool.values() if r["method"] == method]
        stats[method] = {
            "n": len(group),
            **{k: mean(r[k] for r in group) for k in "NF"},
            **{k: sum(r[k] for r in group) for k in ("exact", "verified", "qualified")},
            "both": sum(min(r["N"], r["F"]) >= 60 for r in group),
            "by_judge": {
                j: [mean(r["reviews"][j][k] for r in group) for k in "NF"] for j in "AB"
            },
        }
    return {
        "topic": topic,
        "stats": stats,
        "rows": pool,
        "other_siblings": [
            {
                k: r[k]
                for k in (
                    "line",
                    "generation",
                    "branch",
                    "proposal",
                    "question",
                    "dev",
                    "test",
                    "probe_test",
                    "distance",
                    "stone",
                )
            }
            for r in history["rows"]
            if not r["selected"]
        ],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(
        description="Replay anonymous candidates on a common shifted input distribution"
    )
    p.add_argument("key", type=Path)
    p.add_argument("topic", choices=["sensor", "vla"])
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    replay(args.key, args.topic, args.dest)

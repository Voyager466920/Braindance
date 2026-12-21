"""Repeat the Premover trial with frozen comparison arms, fresh tests and two reviews."""
import argparse
import ast
import fcntl
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

import bd_aris
from bd_dual import read
from bd_runtime import digest,save
from . import rigorous as r, council as c, specialize as s, scope

VERSION="v0.18"
SEEDS={"blind":811027,"independent":417029}

def frozen(archive,cfg):
    if any(archive["config"][k]!=cfg[k] for k in ("task","policy","papers","rounds","skill")):
        raise ValueError("Comparison inputs differ")
    expected={(v,i,g,k) for v in ("ARIS","v0.17") for i in range(2) for g in range(1,cfg["rounds"]+1) for k in (("aris",) if v=="ARIS" else c.ROLES)}
    seen=set()
    diagnostics=set()
    result=[]
    for t in archive["records"]:
        if t["version"] not in ("ARIS","v0.17"):
            continue
        key=tuple(t[k] for k in ("version","line","generation","role"))
        if key in seen:raise ValueError("Duplicate proposal")
        seen.add(key)
        if t["diagnostic"]:
            if key[:3] in diagnostics:raise ValueError("Duplicate diagnostic")
            diagnostics.add(key[:3])
        # Exclude historical scores and tests from all new evaluations.
        result.append({k:t[k] for k in ("version","line","generation","role","diagnostic","proposal","rejected")})
    if seen!=expected or diagnostics!={v[:3] for v in expected}:raise ValueError("Incomplete comparison")
    return result

def holdout(i):
    """New observations with modest drift and partial corrections; never used for search."""
    rng=random.Random(f"replication18/{i}")
    rows=[]
    for n in range(96):
        p,z=([rng.uniform(-1,1) for _ in range(3)] for _ in range(2))
        g=[max(-1,min(1,a+rng.uniform(-.04,.04))) for a in p]
        if i==0:g[2]=rng.uniform(-1,1)
        elif n%3==1:g=[-a for a in g]
        elif n%3==2:g[n//3%3]*=-1
        rows.append([p,z,g,2+n%4])
    return rows

def without_refresh(source):
    """Recognize the pilot's optional final re-evaluation, never arbitrary guards."""
    tree = ast.parse(source)
    fn = next((node for node in tree.body if getattr(node, "name", None) == "finish"), None)
    if fn is None:
        return None
    for node in reversed(fn.body):
        if not isinstance(node, ast.If) or node.orelse or len(node.body) != 1:
            continue
        stmt = node.body[0]
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
            continue
        target = stmt.targets[0]
        value = stmt.value
        if not (isinstance(target, ast.Name) and isinstance(value, ast.Call)
                and isinstance(value.func, ast.Name) and value.func.id == "flow"):
            continue
        if not any(isinstance(prev, ast.Assign) and any(
            isinstance(k, ast.Name) and k.id == target.id for k in prev.targets
        ) for prev in fn.body[:fn.body.index(node)]):
            return None
        fn.body.remove(node)
        return ast.unparse(tree)
    return None


def sensitivity(t):
    """Post hoc falsification, kept separate from the original scoring rule."""
    try:
        src = without_refresh(t["proposal"]["code"])
    except (SyntaxError, ValueError, RecursionError):
        return {"status": "unavailable"}
    if src is None:
        return {"status": "unavailable"}
    i = t["line"]
    data = {"test": r.batch(i, "test"), "attack": r.batch(i, "attack_test"), "fresh": holdout(i)}
    runs = {k: s.benchmark({"code": src}, samples) for k, samples in data.items()}
    if any("error" in m for m in runs.values()):
        status = "unavailable"
    elif all(accurate(m) and m["calls"] <= t[k]["calls"] for k, m in runs.items()):
        status = "simpler_passes"
    else:
        status = "needs_review"
    return {"status": status, "code": src, "runs": runs}


def check(t):
    i=t["line"]
    if t["version"]!=VERSION:
        t["dev"],t["stress"]=r.evaluate(t["proposal"],i,False)
        t["provisional"]=t["diagnostic"] and not t["rejected"] and not r.failures(t["dev"],t["stress"])
    t["test"],t["attack"]=r.evaluate(t["proposal"],i,True)
    t["violations"]=r.failures(t["dev"],t["stress"],t["test"],t["attack"])
    t["fresh"]=s.benchmark(t["proposal"],holdout(i))
    if t["diagnostic"] and t["version"]==VERSION:
        t["refresh_audit"]=sensitivity(t)
    return t

def accurate(m):
    return m["ok"] and m["lanes"]<10

def summarize(records):
    summary={}
    for v in ("ARIS","v0.17",VERSION):
        group=[t for t in records if t["version"]==v and t["diagnostic"]]
        for t in group:
            t["selected"]=all(r.admitted({**t,"blind":t[k]}) for k in SEEDS) and accurate(t["fresh"])
        summary[v]=dict(n=len(group),**{k:mean(t[j][k] for t in group for j in SEEDS) for k in ("N","F")},
            both=sum(all(min(t[j]["N"],t[j]["F"])>=60 for j in SEEDS) for t in group),
            robust=sum(not {"execution","quality_or_prefix","work"}.intersection(t["violations"]) for t in group),
            fresh=sum(accurate(t["fresh"]) for t in group),selected=sum(t["selected"] for t in group))
    return summary

def run(a,provider=None):
    ref=bd_aris.catalog(bd_aris.verify(bd_aris.home()),"codex")["idea-creator"].read_text()
    archive=read(a.baseline)
    cfg=dict(task=a.task.read_text(),papers=read(a.papers),policy=scope.validate(read(a.contract)),rounds=a.rounds,engine=a.engine,skill=digest(ref),baseline=digest(archive),review_seeds=SEEDS)
    path=a.run/"config.json"
    if path.exists() and read(path)!=cfg:raise ValueError("Changed comparison inputs")
    records=frozen(archive,cfg)
    save(path,cfg)
    with ThreadPoolExecutor(2) as pool:
        for rows in pool.map(lambda i:r.lineage(a,cfg,ref,i,provider,VERSION),range(2)):records.extend(rows)
    pending=False
    for k,seed in SEEDS.items():
        try:r.review(a,cfg,records,seed,k)
        except SystemExit as e:
            if e.code!=2:raise
            pending=True
    if pending:
        raise SystemExit(2)
    with ThreadPoolExecutor(4) as pool:records=list(pool.map(check,records))
    for t in records:
        t["selected"]=False
    summary=summarize(records)
    save(a.run/"results.json",dict(config=cfg,summary=summary,records=records))
    print(summary)

def main():
    p=argparse.ArgumentParser(prog="braindance replicate")
    for flag in ("task","papers","contract","baseline","run"):p.add_argument("--"+flag,type=Path,required=True)
    p.add_argument("--rounds",type=int,default=10)
    p.add_argument("--engine",choices=["local","claude"],default="local")
    p.add_argument("--exchange",action="store_true")
    a=p.parse_args()
    if a.rounds<1:p.error("Positive rounds required")
    a.run.mkdir(exist_ok=True,parents=True)
    with (a.run/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        run(a)

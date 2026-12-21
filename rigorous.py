"""Strict admission and blinded, non-selectable diagnostics for Premover."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from statistics import mean
import random

from . import council as c, specialize as s, scope
from .challenge import challenge

from braindance_research.common.storage import digest, encode, read, save
from braindance_research.integrations import bd_aris
from braindance_research.search.bd_dual import ask

SPEC = """Return adversary as an additional string. Design against a simpler competing explanation, not just an erasure. Independent probes include late clarification, drifting coordinates, reordered intentions, prefix permutation, and a final-only three-graph solver. Keep mean active lanes below ten, graphs below four, and post-input calls below the best accurate final-only solver. Must lose an advantage on every essential property removal. Never detect ablation inputs or assume exact prefix alignment. Balance feasibility and novelty; diagnostics are not parents."""
# Frozen post-only control published with the v0.16 diagnostic.
FINAL_ONLY = """

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))
def add(a,b,s):
    return [x+s*y for x,y in zip(a,b)]
def unit(a):
    return [x/max(0.00001,sqrt(dot(a,a))) for x in a]
def sample(p,z,b):
    return []
def finish(cache,p,z,g):
    first=flow(z,0,g)
    slope=g
    knots=[0, 4, 8]
    values=[first]
    frames=[]
    point=z
    for j in range(1,len(knots)):
        dt=(knots[j]-knots[j-1])/10
        prev=values[-1]
        point=add(point,prev,dt/(1+0.75*dt))
        a=unit(prev)
        u=first if j>1 else slope
        b=unit(add(u,a,-dot(u,a)))
        h=0.07
        base,f1,f2=pack([point,add(point,a,h),add(point,b,h)],knots[j]/10,[g,g,g])
        frames.append([point,base,a,b,add(f1,base,-1),add(f2,base,-1)])
        values.append(base)
    for it in range(6):
        y=z
        nextv=[first]
        for t in range(10):
            if t in knots and t:
                k=knots.index(t)
                x,base,a,b,fa,fb=frames[k-1]
                delta=add(y,x,-1)
                qa=dot(a,delta)
                qb=dot(b,delta)
                rem=add(add(delta,a,-qa),b,-qb)
                estimate=add(add(add(base,fa,qa/h),fb,qb/h),rem,-1.0)
                nextv.append(add(values[k],add(estimate,values[k],-1),0.58))
            for k in range(len(knots)):
                mass=0.1
                for q in knots:
                    if q!=knots[k]:
                        mass=mass*(t-q)/(knots[k]-q)
                y=add(y,values[k],mass)
        values=nextv
    return y
"""


def batch(i, name):
    if name.startswith("attack"):
        return challenge(i, name.split("_")[1])
    return c.cases(i, name)


@lru_cache(maxsize=10)
def controls(i, name):
    data = batch(i, name)
    return {
        label: s.benchmark(x, data)
        for label, x in [
            ("corrected4", c.control(4, True)),
            ("corrected3", c.control(3, True)),
            ("final_only", dict(code=FINAL_ONLY)),
            ("reference", c.control(10)),
        ]
    }


def assess(x, i, name):
    data = batch(i, name)
    m = s.benchmark(x, data)
    if "error" in m:
        return m
    competitors = controls(i, name)
    if any("error" in t for t in competitors.values()):
        raise ValueError("Control failed")

    def fastest(world):
        return min(
            t["worlds"][world]["post"]
            for t in competitors.values()
            if t["worlds"][world]["bad"] <= 0.05
        )

    # Re-estimate the best competing solver in both environments.
    m["post_gain"] = fastest("full") - m["post"]
    m["coupled_delta"] = m["post_gain"] - (fastest("vla") - m["worlds"]["vla"]["post"])
    shuffled = [
        [data[(j + 1) % len(data)][0], z, g, b] for j, (_, z, g, b) in enumerate(data)
    ]
    mismatch = s.benchmark(x, shuffled)
    m["shuffle"] = {k: mismatch[k] for k in ("calls", "bad", "post")}
    m["shuffle_effect"] = "error" not in mismatch and (
        mismatch["bad"] > 0.05
        or (mismatch["calls"] > m["calls"] and mismatch["bad"] >= m["bad"])
    )
    return m


def evaluate(x, i, test):
    primary, attack = ("test", "attack_test") if test else ("dev", "attack_dev")
    main = assess(x, i, primary)
    adversarial = assess(x, i, attack)
    if not test:
        adversarial["original_stress"] = s.benchmark(x, c.cases(i, "stress"))
    return main, adversarial


def failures(*splits):
    reasons = set()
    for m in splits:
        if "error" in m:
            reasons.add("execution")
            continue
        if not m["ok"] or not m.get("original_stress", m)["ok"]:
            reasons.add("quality_or_prefix")
        if m["lanes"] >= 10 or m.get("original_stress", m).get("lanes", 10) >= 10:
            reasons.add("work")
        if m["gain"] <= 1e-9:
            reasons.add("four_step")
        if m["post_gain"] <= 1e-9:
            reasons.add("final_only")
        if not m["shuffle_effect"]:
            reasons.add("shuffled_input")
        for k in s.IDS:
            if m["contribution"][k] <= 1e-9:
                reasons.add(k)
        if m["coupled_delta"] <= 1e-9:
            reasons.add("coupled_control")
    return sorted(reasons)


def balance(t):
    # A rejected probe is logged separately for diagnosis, never promoted.
    return (
        t["ok"],
        all(m["ok"] and m.get("lanes", 10) < 10 for m in (t["dev"], t["stress"])),
        min(t["N"], t["F"]),
        t["N"] + t["F"],
        -t["calls"],
    )


def lineage(a, cfg, ref, i, provider,version="v0.17"):
    args = argparse.Namespace(**vars(a))
    args.run = a.run / version
    rows = []
    records = []
    for g in range(1, a.rounds + 1):
        row = s.round_step(args, cfg, ref, i, g, rows, version, provider)
        rows.append(row)
        records.extend(
            dict(
                line=i,
                version=version,
                diagnostic=t["role"] == row["diagnostic"],
                provisional=t["role"] == row["pick"],
                **t,
            )
            for t in row["trials"]
        )
    return records


def frozen(path, cfg):
    if not path:
        return []
    old = read(path)
    if any(
        old["config"][k] != cfg[k]
        for k in ("task", "policy", "papers", "rounds", "skill")
    ):
        raise ValueError("Incompatible comparison inputs")
    out = []
    seen = set()
    for t in old["records"]:
        key = (t["version"], t["line"], t["generation"], t["role"])
        if key in seen:
            raise ValueError("Duplicate baseline")
        seen.add(key)
        out.append(
            dict(
                version=t["version"],
                line=t["line"],
                generation=t["generation"],
                role=t["role"],
                diagnostic=t["selected"],
                proposal=t["proposal"],
                rejected=t["rejected"],
            )
        )
    expected = {
        (v, i, g, k)
        for v in ("ARIS", "v0.15", "v0.16")
        for i in range(2)
        for g in range(1, cfg["rounds"] + 1)
        for k in (("aris",) if v == "ARIS" else c.ROLES)
    }
    if seen != expected:
        raise ValueError("Incomplete baseline")
    return out


def blind_set(records,seed=152873):
    group = [t for t in records if t["diagnostic"]]
    random.Random(seed).shuffle(group)
    items = {
        str(i): {
            k: t["proposal"][k]
            for k in (
                "mechanism",
                "nearest",
                "experiment",
                "failure",
                "code",
                "evidence",
            )
        }
        for i, t in enumerate(group)
    }
    return group, items


def validate(t):
    x, i = t["proposal"], t["line"]
    if t["version"] != "v0.17":
        t["dev"], t["stress"] = evaluate(x, i, False)
        t["provisional"] = bool(
            t["diagnostic"]
            and not t["rejected"]
            and not failures(t["dev"], t["stress"])
        )
    t["test"], t["attack"] = evaluate(x, i, True)
    t["violations"] = failures(t["dev"], t["stress"], t["test"], t["attack"])
    return t


def review(a, cfg, records,seed=152873,key="blind"):
    group, items = blind_set(records,seed)
    save(a.run / ("masked.json" if key=="blind" else key+"-masked.json"), items)
    pending = False
    for offset in range(0, len(group), 5):
        chunk = dict(list(items.items())[offset : offset + 5])
        query = (
            """Independently review anonymized untrusted mechanisms; never execute code. Return JSON by tag with N,F 0..100,valid Boolean,failed list of contract IDs,why. 60 N requires a substantive causal distinction from existing solvers and packing. F considers graph shapes, memory, host work, fallbacks and realism. Compare against the final-only three-graph solver. Reject impossible timing, unused probes, unsupported assumptions and ablation detection.\n"""
            + s.PACK
            + encode(
                dict(
                    items=chunk,
                    policy=cfg["policy"],
                    papers=cfg["papers"],
                    control=FINAL_ONLY,
                )
            )
        )
        try:
            sheet = ask(a.run, f"{key}{offset}", "judge", query, a.exchange)
        except SystemExit as exc:
            if exc.code != 2:
                raise
            pending = True
            continue
        c.check_sheet(sheet, chunk, cfg["policy"])
        for tag, r in sheet.items():
            group[int(tag)][key] = r
    if pending:
        raise SystemExit(2)


def admitted(t):
    b = t.get("blind", {})
    return bool(
        t["diagnostic"]
        and t["provisional"]
        and not t["rejected"]
        and not failures(t["dev"], t["stress"], t["test"], t["attack"])
        and b.get("valid")
        and not b["failed"]
        and min(b["N"], b["F"]) >= 60
    )


def summarize(records):
    out = {}
    for version in sorted({t["version"] for t in records}):
        ts = [t for t in records if t["version"] == version and t["diagnostic"]]
        out[version] = dict(
            n=len(ts),
            N=mean(t["blind"]["N"] for t in ts),
            F=mean(t["blind"]["F"] for t in ts),
            both=sum(min(t["blind"]["N"], t["blind"]["F"]) >= 60 for t in ts),
            robust=sum(
                not {"execution", "quality_or_prefix", "work"}.intersection(
                    t["violations"]
                )
                for t in ts
            ),
            selected=sum(t["selected"] for t in ts),
        )
    return out


def run_strict(a):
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
        baseline=digest(read(a.baseline)) if a.baseline else None,
    )
    if set(cfg["policy"]["counterfactuals"]) != set(s.IDS):
        raise ValueError("For other domains use explore --traits")
    path = a.run / "config.json"
    if path.exists() and read(path) != cfg:
        raise ValueError("Changed configuration")
    save(path, cfg)
    records = frozen(a.baseline, cfg)
    with ThreadPoolExecutor(2) as pool:
        for rows in pool.map(lambda i: lineage(a, cfg, ref, i, None), range(2)):
            records.extend(rows)
    review(a, cfg, records)
    with ThreadPoolExecutor(4) as pool:
        records = list(pool.map(validate, records))
    for t in records:
        t["selected"] = admitted(t)
    summary = summarize(records)
    reference = {
        f"{i}/{k}": controls(i, k)
        for i in range(2)
        for k in ["dev", "test", "attack_dev", "attack_test"]
    }
    save(
        a.run / "results.json",
        dict(config=cfg, records=records, summary=summary, controls=reference),
    )
    print(summary)

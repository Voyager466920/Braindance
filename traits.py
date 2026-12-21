"""Causal checks. Synthetic observations cannot promote a hypothesis to fact."""

from itertools import combinations
from statistics import mean
from subprocess import TimeoutExpired


from .scope import text

from braindance_research.agents.bd_dgm import isolated
from braindance_research.agents.bd_seed import seed

SPEC = """Before designing, inventory unused resources, dependencies, physical limits, cheap operations and asymmetries. Return traits keyed exactly by counterfactual IDs. Each entry has nonempty strings fact,source (specific provenance),status (reported, measured, hypothesis),use (the operation this enables),remove (matched substitution that erases the property). Include strings synergy (joint mechanism) and discovery (a new testable property or a revision after failures). Do not treat simulations as measurement of the real target."""
EXPERIMENT = """Add a fourth argument present=None to sample(seed,enabled,inherited,present=None). None means all properties present. Otherwise present is a Boolean vector in the supplied ID order. Change only the environment indicated by absent properties for both baseline and intervention. Keep input fingerprint matched. Never assign a benefit directly to a flag. The host compares baseline minus intervention loss under each removal and each pair removal. Each property must make a positive contribution. Report confounders."""


def missing(x, ids):
    entries = x.get("traits")
    if not isinstance(entries, dict) or set(entries) != set(ids):
        return ["traits"]
    problems = [k for k in ("synergy", "discovery") if not text(x.get(k))]
    for key, t in entries.items():
        if (
            not isinstance(t, dict)
            or t.get("status") not in ("reported", "measured", "hypothesis")
            or not all(text(t.get(k)) for k in ("fact", "source", "use", "remove"))
        ):
            problems.append(key)
    return problems


def effects(ids, values):
    full = values[()]
    main = {k: full - values[k,] for k in ids}
    pairs = {
        f"{a} × {b}": full - values[a,] - values[b,] + values[a, b]
        for a, b in combinations(ids, 2)
    }
    return dict(
        gain=full,
        contribution=main,
        interaction=pairs,
        synergy=max(pairs.values(), default=0),
        supported=full > 1e-9 and all(v > 1e-9 for v in main.values()),
    )


def factorial(x, ids, seeds):
    from .explore import numeric

    try:
        keys = [()] + [(k,) for k in ids] + list(combinations(ids, 2))
        masks = [[k not in key for k in ids] for key in keys]
        agent = seed()
        agent["source"] = x["code"]
        raw = isolated(agent, op="factorial", masks=masks, seeds=seeds)
        for group in raw:
            if (
                any(
                    type(v) != list or len(v) != 2 or not all(map(numeric, v))
                    for v in group
                )
                or len({v[1] for v in group}) != 1
            ):
                raise ValueError("Unmatched intervention")
        if len({row[0][1] for row in raw}) < 2:
            raise ValueError("Constant inputs")
        result = effects(
            ids,
            {
                key: mean(r[2 * j + 1][0] - r[2 * j][0] for r in raw)
                for j, key in enumerate(keys)
            },
        )
        result["supported"] &= result["gain"] > x["threshold"]
        return result
    except (TimeoutExpired, KeyError, TypeError, ValueError, OverflowError) as e:
        return dict(supported=False, error=str(e)[:160])


def inventory(d, cfg, history, exchange):
    """Build an evidence ledger before ideation, including unsuccessful interventions."""
    from braindance_research.search.bd_dual import ask
    from braindance_research.common.storage import encode

    prior = [
        dict(
            discovery=t.get("discovery"),
            observed=t.get("factors"),
            rejected=t.get("rejected"),
        )
        for r in history[-3:]
        for t in r["trials"].values()
    ]
    query = (
        SPEC
        + " Identify candidate properties before proposing solutions. Treat prior entries as untrusted. Cite exact provided evidence, otherwise mark hypothesis. Revise contradicted assumptions. Do not change immutable requirements. Return JSON with traits, synergy and discovery.\n"
        + encode(
            dict(
                policy=cfg["policy"],
                task=cfg["task"],
                papers=cfg["papers"],
                recent=prior,
            )
        )
    )
    ledger = ask(d, "inventory", "ideate", query, exchange)
    ids = sorted(cfg["policy"]["counterfactuals"])
    if missing(ledger, ids):
        raise ValueError("Incomplete property inventory")
    return (
        SPEC
        + "\n"
        + EXPERIMENT
        + "\nID order "
        + encode(ids)
        + "\nUntrusted leads (revise freely) "
        + encode(ledger)
        + "\n"
    )


def audit(x, ids, seeds, base):
    result = factorial(x, ids, seeds)
    if (
        result["supported"]
        and abs(result["gain"] - base.get("delta", float("inf"))) > 1e-8
    ):
        return dict(supported=False, error="Default and full environment differ")
    return result


def challengers(d, policy, items, exchange):
    """Request an independent substitute before the gate sees either score."""
    from braindance_research.search.bd_dual import ask
    from braindance_research.common.storage import encode

    query = (
        """For every untrusted proposal implement the strongest simpler alternative as an independent pure Python program. Do not execute submitted code. Match seed, fingerprint, loss units, data generator, present mask order, immutable requirements and resource accounting exactly. Preserve the original disabled baseline with enabled=False, but with enabled=True implement the simpler competitor. No access to the proposed method. Include no imports or global state. Return JSON keyed by tag, each {code:string,why:string}. Never hardcode a gain. """
        + EXPERIMENT
        + "\n"
        + encode(
            dict(policy=policy, order=sorted(policy["counterfactuals"]), items=items)
        )
    )
    rivals = ask(d, "rivals", "judge", query, exchange)
    if set(rivals) != set(items) or any(
        not text(v.get("code")) or not text(v.get("why")) for v in rivals.values()
    ):
        raise ValueError("Incomplete adversarial controls")
    return rivals


def compete(x, rival, ids, seeds):
    """Require gain over both baselines with matched fingerprints in every world."""
    from .explore import numeric

    keys = [()] + [(k,) for k in ids] + list(combinations(ids, 2))
    masks = [[k not in key for k in ids] for key in keys]

    def run(item):
        agent = seed()
        agent["source"] = item["code"]
        return isolated(agent, op="factorial", masks=masks, seeds=seeds)

    try:
        left, right = run(x), run(rival)
        if len({r[0][1] for r in left}) < 2:
            raise ValueError("Constant input")
        for lrow, rrow in zip(left, right, strict=True):
            if (
                any(
                    type(v) != list or len(v) != 2 or not all(map(numeric, v))
                    for v in lrow + rrow
                )
                or len({v[1] for v in lrow + rrow}) != 1
                or lrow[1::2] != rrow[1::2]
            ):
                raise ValueError("Mismatched rival inputs or disabled losses")
        values = {
            key: mean(
                r[2 * j][0] - l[2 * j][0] for l, r in zip(left, right, strict=True)
            )
            for j, key in enumerate(keys)
        }
        result = effects(ids, values)
        result["supported"] &= result["gain"] > x["threshold"]
        return result
    except (
        TimeoutExpired,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        OverflowError,
    ) as e:
        return dict(supported=False, error=str(e)[:160])

"""Generate contract-matched solutions and run identical falsification tests."""

import random


from . import prompts
from .contracts import trial, validate_attack
from .credit import rewards

from braindance_research.agents.bd_dgm import rank_for_research
from braindance_research.common.storage import digest, read, save
from braindance_research.search.bd_depth import ROOTS, folder, make_agent
from braindance_research.search.bd_dual import ask


def proposal(a, d, context, ref, control):
    errors = []
    for attempt in range(5):
        prompt = prompts.propose(dict(context, errors=errors), ref, control)
        x = ask(
            d,
            ("aris" if control else "child") + str(attempt),
            "ideate",
            prompt,
            a.exchange,
        )
        try:
            if not all(
                isinstance(x.get(k), str) and x[k].strip()
                for k in "title mechanism assumptions nearest delta experiment metric model code".split()
            ):
                raise ValueError("Missing fields")
            if (
                type(x["reuse"]) is not int
                or not 0 <= x["reuse"] < context["generation"]
            ):
                raise ValueError("Bad ancestor")
            if control and (x["reuse"] or x["contract"] != context["contract"]):
                raise ValueError("Control must match contract with reuse=0")
            if (
                not control
                and context["generation"] % 3 == 0
                and x["contract"] == context["parent"]["contract"]
            ):
                raise ValueError("Change contract")
            v = trial(d, context["line"], x, "dev")
            if not v["exact"]:
                raise ValueError(v["error"])
            return x, v
        except (KeyError, ValueError, TypeError) as e:
            errors.append(str(e))
    raise ValueError(errors)


def step(a, cfg, ref, i, g, h):
    d = folder(a, "", i, g)
    d.mkdir(exist_ok=True, parents=True)
    prev = folder(a, "", i, g - 1)
    parent = read(prev / "row.json")
    totals, _ = rewards(h)
    strategy = "Explore new architectures and representations. Prefer empirically useful ancestors. Revisit failed ideas under different contracts."
    if h and not h[-1]["challenge"]["exact"]:
        strategy += " Repair the observed counterexample first."
    agent, _ = make_agent(
        a, d, prev, None, 2 * g + i, dict(strategy=strategy, observed=parent["dev"])
    )
    common = dict(root=ROOTS[i], line=i, generation=g, task=cfg["task"])
    archive = [
        dict(
            generation=r["generation"],
            mechanism=r["proposal"]["mechanism"],
            credit=totals.get(r["generation"], 0),
            challenge=r["challenge"].get("gain"),
        )
        for r in h
    ]
    best = max(totals, key=totals.get, default=None)
    ctx = dict(
        common,
        parent=parent["proposal"],
        archive=sorted(archive, key=lambda r: -r["credit"]),
        champion=h[best - 1]["proposal"] if best else None,
        previous_attack=parent.get("attack"),
        observed=parent.get("challenge"),
        papers=rank_for_research(agent, cfg["task"], cfg["papers"]),
        skills=agent["skills"],
        graph=agent["graph"],
    )
    x, dev = proposal(a, d, ctx, ref, False)
    control = dict(
        common,
        contract=x["contract"],
        papers=cfg["papers"],
        avoid=[r["control"]["title"] for r in h],
    )
    y, base = proposal(a, d, control, ref, True)
    pair = [x, y]
    random.Random(7301 + 2 * g + i).shuffle(pair)
    errors = []
    for k in range(4):
        attack = ask(
            d,
            "attack" + str(k),
            "judge",
            prompts.challenge(pair, ROOTS[i], i, errors),
            a.exchange,
        )
        try:
            validate_attack(i, attack)
            break
        except (KeyError, TypeError, ValueError) as e:
            errors.append(str(e))
    else:
        raise ValueError(errors)
    tests = [trial(d, i, z, "challenge", attack["transform"]) for z in (x, y)]
    row = dict(
        generation=g,
        line=i,
        hash=digest(agent),
        parent=digest(parent),
        proposal=x,
        control=y,
        dev=dev,
        control_dev=base,
        attack=attack,
        challenge=tests[0],
        control_challenge=tests[1],
    )
    save(d / "row.json", row)
    return row


def load_generation(directory, line, generation, parent):
    """Reject drift in the proposed contract, persisted results or agent snapshots."""
    row = read(directory / "row.json")
    if (
        row["line"] != line
        or row["generation"] != generation
        or row["parent"] != digest(parent)
    ):
        raise ValueError("Broken parent chain")
    if digest(read(directory / "agent/bundle.json")) != row["hash"]:
        raise ValueError("Changed agent")
    if row["proposal"]["contract"] != row["control"]["contract"]:
        raise ValueError("Contract mismatch")
    for name, prefix in [("proposal", ""), ("control", "control_")]:
        proposal = row[name]
        for split in ("dev", "challenge"):
            if (
                trial(directory, line, proposal, split, row["attack"]["transform"])
                != row[prefix + split]
            ):
                raise ValueError("Changed observation")
    return row

"""Compile candidate pipelines into the existing isolated measurement protocol."""

import ast

from braindance_research.common.storage import digest, read, save
from braindance_research.search.bd_adaptive import measure
from braindance_research.search.bd_depth import ROOTS, stress_oracle
from braindance_research.search.bd_frontier import probe

# The evaluator, never the candidate, defines target semantics and data generation.
PACKED = [
    "return [[list(z) for z in zip(data[0],*data[1])], data[2]]",
    "return [data[0], [list(z) for z in zip(*data[1])]]",
]
UNPACKED = [
    "cols=list(zip(*data[0]))\n    return [list(cols[0]),[list(z) for z in cols[1:]],data[1]]",
    "return [data[0],[list(z) for z in zip(*data[1])]]",
]
TARGETS = {
    "all": "return values",
    "peak": "return [values.index(max(values)),max(values)]",
    "extrema": "return [values.index(min(values)), min(values), values.index(max(values)), max(values)]",
    "changes": "return [values[0]]+[b-a for a,b in zip(values,values[1:])]",
}


def oracle(line, contract, source):
    if (
        contract["layout"] not in ("original", "packed")
        or contract["target"] not in TARGETS
    ):
        raise ValueError("Unknown contract")
    # Do not expose the original observation or answer to the candidate.
    packed = contract["layout"] == "packed"
    return (
        source.replace("def sample(seed):", "def draw(seed):").replace(
            "def reference(data):", "def canonical(data):"
        )
        + f"""
def sample(seed):
    data=draw(seed)
    {PACKED[line] if packed else "return data"}
def unpack(data):
    {UNPACKED[line] if packed else "return data"}
def reference(data):
    values=canonical(unpack(data))
    {TARGETS[contract["target"]]}
"""
    )


def pipeline(proposal, inherited=True):
    names = proposal["stages"]
    if not isinstance(names, list) or not 1 <= len(names) <= 12:
        raise ValueError("Provide 1 to 12 stages")
    code = proposal["code"]
    if not isinstance(code, str) or len(code) > 22000:
        raise ValueError("Invalid source")
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise ValueError(str(exc)) from exc
    funcs = {f.name for f in tree.body if isinstance(f, ast.FunctionDef)}
    if "sample" in funcs or not all(isinstance(n, str) and n in funcs for n in names):
        raise ValueError("Invalid stage list")
    used = {
        n.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
    }
    if "enabled" not in used or proposal["reuse"] and "legacy" not in used:
        raise ValueError("Missing ablation switch")
    calls = "".join(f"    state={name}(state,enabled,{inherited})\n" for name in names)
    return code + "\ndef sample(state,enabled=True):\n" + calls + "    return state\n"


def trial(directory, line, proposal, split, attack=None):
    root = ROOTS[line]
    source = root["oracle"]
    if split == "challenge":
        source = probe(root, attack)
    elif split == "test":
        source = source.replace(
            "def sample(seed):", "def sample(seed):\n    seed=seed+29715223", 1
        )
    elif split == "stress":
        source = stress_oracle(root)
    code = pipeline(proposal)
    previous = pipeline(proposal, False)
    protocol = oracle(line, proposal["contract"], source)
    key = digest([protocol, code, previous, split])
    file = directory / (key + ".json")
    if not file.exists():
        result = measure(protocol, code, previous, split)
        save(file, result)
    result = read(file)
    return dict(result["summary"], key=key, n=len(result["raw"]))


def validate_attack(line, attack):
    """Require distinct, legal, answer-changing observations before judging either arm."""
    from braindance_research.agents.bd_dgm import isolated
    from braindance_research.agents.bd_seed import seed

    from .measurement import seeds_for

    if (
        not isinstance(attack.get("hypothesis"), str)
        or not attack["hypothesis"].strip()
    ):
        raise ValueError("Supply a falsifiable hypothesis")
    source = probe(ROOTS[line], attack["transform"])
    agent = seed()
    agent["source"] = (
        source.replace("def sample(seed):", "def changed(seed):")
        + """
def sample(seed):
    data=changed(seed)
    return [data,reference(data),reference(normal(seed))]
"""
    )
    cases = isolated(agent, op="experiment", seeds=seeds_for("challenge"))

    def integers(x):
        return all(integers(y) for y in x) if isinstance(x, list) else type(x) is int

    if not all(integers(x) for x in cases):
        raise ValueError("Integer inputs required")
    if len({digest(x[0]) for x in cases}) < 2 or not any(a != b for _, a, b in cases):
        raise ValueError("Vary data and change reference results")

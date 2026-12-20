"""Linux-only, fail-closed child process. This module never imports a candidate."""

import ast
import ctypes as C
import json
import math
import resource
import sys
import time

BUILTINS = dict(
    abs=abs,
    all=all,
    any=any,
    bool=bool,
    dict=dict,
    enumerate=enumerate,
    float=float,
    int=int,
    len=len,
    list=list,
    max=max,
    min=min,
    range=range,
    round=round,
    set=set,
    sorted=sorted,
    str=str,
    sum=sum,
    tuple=tuple,
    zip=zip,
)
METHODS = set(
    "get items keys values append insert extend index count remove pop copy join lower split startswith endswith replace strip".split()
)
BAD = (
    ast.Import,
    ast.ImportFrom,
    ast.ClassDef,
    ast.Global,
    ast.Nonlocal,
    ast.AsyncFunctionDef,
    ast.With,
    ast.Try,
    ast.Lambda,
    ast.Yield,
    ast.YieldFrom,
    ast.Delete,
)


def restrict():
    for item, n in [
        (resource.RLIMIT_CPU, 4),
        (resource.RLIMIT_AS, 192 << 20),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_FSIZE, 0),
    ]:
        resource.setrlimit(item, (n, n))
    lib = C.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = C.c_void_p
    ctx = C.c_void_p(lib.seccomp_init(0x80000000))
    if not ctx:
        raise RuntimeError("No seccomp")
    for name in "write exit exit_group brk mmap munmap mremap mprotect madvise futex clock_gettime rt_sigreturn rt_sigaction rt_sigprocmask getpid gettid sigaltstack".split():
        nr = lib.seccomp_syscall_resolve_name(name.encode())
        if nr >= 0 and lib.seccomp_rule_add(ctx, 0x7FFF0000, nr, 0) != 0:
            raise RuntimeError(name)
    if lib.seccomp_load(ctx) != 0:
        raise RuntimeError("Filter failed")


def program(source, experiment=False):
    tree = ast.parse(source)
    funcs = {x.name for x in tree.body if isinstance(x, ast.FunctionDef)}
    if experiment:
        if "sample" not in funcs or any(
            not isinstance(x, ast.FunctionDef) or x.decorator_list for x in tree.body
        ):
            raise ValueError("Only functions including sample(seed) allowed")
        for name in "exp sqrt sin cos log tanh floor ceil".split():
            BUILTINS[name] = getattr(math, name)
    elif not {"compute", "mutate"} <= funcs:
        raise ValueError("Missing entry point")
    for x in ast.walk(tree):
        if isinstance(x, BAD):
            raise ValueError("Forbidden " + type(x).__name__)
        if isinstance(x, ast.Attribute) and x.attr not in METHODS:
            raise ValueError("Forbidden method")
        if isinstance(x, ast.Name) and x.id.startswith("_"):
            raise ValueError("Private name")
        if isinstance(x, ast.Call) and not (
            isinstance(x.func, ast.Attribute)
            or isinstance(x.func, ast.Name)
            and (x.func.id in funcs or x.func.id in BUILTINS)
        ):
            raise ValueError("Forbidden call")
    env = {"__builtins__": BUILTINS.copy()}
    exec(compile(tree, "candidate.py", "exec"), env)
    return env


def run(data):
    agent = data["agent"]
    if data["op"] in ("paired", "ablate"):
        # Separate namespaces, fresh inputs. The host owns reference, timer and order.
        baseline = program(data["oracle"], experiment=True)
        candidate = program(agent["source"], experiment=True)["sample"]
        quad = data["op"] == "ablate"
        if quad:
            previous = program(data["previous"], experiment=True)["sample"]
        cases = []
        for i, n in enumerate(data["seeds"]):
            pair = [baseline["reference"], candidate]
            expected = baseline["reference"](baseline["sample"](n))
            if quad:
                pair.extend([candidate, previous])
            times = [[] for _ in pair]
            for r in range(9 if quad else 7):
                order = [(j + r + i) % len(pair) for j in range(len(pair))]
                for j in order:
                    arg = baseline["sample"](n)
                    args = (arg, j == 1) if quad and j in (1, 2) else (arg,)
                    start = time.perf_counter_ns()
                    result = pair[j](*args)
                    elapsed = time.perf_counter_ns() - start
                    if (
                        type(result) != list
                        or len(result) != len(expected)
                        or any(type(x) != int for x in result)
                        or result != expected
                    ):
                        raise ValueError("Incorrect output on case " + str(i))
                    if r:
                        times[j].append(elapsed)
            cases.append([expected, *times])
        return cases
    if data["op"] == "intervention":
        sample = program(agent["source"], experiment=True)["sample"]
        return [
            [sample(n, True, True), sample(n, False, True), sample(n, True, False)]
            for n in data["seeds"]
        ]
    if data["op"] == "experiment":
        sample = program(agent["source"], experiment=True)["sample"]
        return [sample(n) for n in data["seeds"]]
    env = program(agent["source"])
    if data["op"] == "mutate":
        return env["mutate"](agent, data["feedback"], data["nonce"])
    outputs = []
    for case in data["cases"]:
        messages = {}
        query, papers = case["query"], case["papers"]
        for node in agent["graph"]:
            role = node["role"]
            args = {name: messages[name][:] for name in node["inputs"]}
            scores = env["compute"](role, query, papers, args, agent["skills"][role])
            if (
                type(scores) != list
                or len(scores) != len(papers)
                or not all(
                    type(x) in (float, int) and math.isfinite(x) and abs(x) < 1e9
                    for x in scores
                )
            ):
                raise ValueError("Bad scores")
            messages[role] = scores
        outputs.append(messages)
    return outputs


if __name__ == "__main__":
    payload = json.load(sys.stdin)
    restrict()
    try:
        value = json.dumps({"ok": run(payload)}, allow_nan=False)
        if len(value) > 1000000:
            raise ValueError("Too much output")
    except BaseException as exc:
        value = json.dumps({"error": type(exc).__name__ + " " + str(exc)[:150]})
    sys.stdout.write(value)
    sys.stdout.flush()

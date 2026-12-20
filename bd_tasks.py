"""Small public retrieval exercise. Short editorial descriptions, not quoted abstracts.
Each topic has development records then two locked evaluation records.
"""

import random
import re

DATA = {
    "vla": [
        (
            "2611.03103",
            "VLALagBench latency benchmark",
            "measure delay sensitivity of moving objects and task success rate across policies",
            "VLA benchmark comparing moving target success as inference gets slower",
        ),
        (
            "2607.12659",
            "EagleVLA asynchronous inference",
            "correct future representations to align vision and actions on board",
            "future correction for onboard VLA with observation mismatch",
        ),
        (
            "2512.24673",
            "VLA-RAIL real time asynchronous linker",
            "smooth action queues to avoid pauses between successive chunks",
            "VLA smooth robot control by linking successive action queues",
        ),
        (
            "2507.22424",
            "Spec VLA speculative decoding",
            "accept drafted actions with relaxed criteria",
            "relax acceptance tests on action drafts for robot inference",
        ),
        (
            "2611.11098",
            "retrieval speculation for VLA",
            "retrieve earlier examples for hardware accelerated action proposal",
            "VLA hardware using retrieval to speculate possible actions",
        ),
        (
            "2611.22356",
            "stall reduced VLA execution",
            "predict inputs then selectively repair KV cache",
            "KV repair for predicted observations during VLA inference",
        ),
        (
            "2608.27384",
            "FlashVLA streaming action decoding",
            "asynchronous VLA action generation via streaming",
            "stream actions while decoding instead of waiting for a chunk",
        ),
        (
            "2506.07339",
            "real time action chunking",
            "inpaint queued actions to account for inference delay in flow policies",
            "flow policy that uses inpainting to account for delay when chunking actions",
        ),
        (
            "2612.04387",
            "SmolVLA on XDNA 2",
            "reuse projected cross attention keys and values per observation on AMD",
            "robot inference reusing projected keys and values on AMD",
        ),
        (
            "2602.18397",
            "VLA Perf performance modeling",
            "analytical model for combinations of architectures and inference systems",
            "predict serving costs of VLA architectures using an analytical model",
        ),
    ],
    "systems": [
        (
            "2205.14135",
            "FlashAttention exact attention",
            "tile computation to reduce IO between GPU memory levels",
            "IO aware GPU attention reducing transfers through tiling",
        ),
        (
            "2309.06180",
            "PagedAttention LLM serving",
            "manage memory with noncontiguous KV blocks and reduce fragmentation",
            "KV cache fragmentation from dynamic serving allocations",
        ),
        (
            "2404.00242",
            "DeFT tree attention",
            "share KV loading between branches of tree structured decoding",
            "LLM inference optimizing branches with shared KV loading",
        ),
        (
            "2403.00579",
            "NeuPIMs heterogeneous inference",
            "batch LLM workloads using NPU and processing in memory",
            "NPU plus processing in memory for batched language models",
        ),
        (
            "2407.05858",
            "fast on device LLM inference",
            "mobile NPUs accelerate language model prefill",
            "accelerate prompt prefill on mobile neural processors",
        ),
        (
            "2312.12456",
            "PowerInfer consumer GPU inference",
            "exploit activation locality with hot and cold neurons across CPU and GPU",
            "language model serving on consumer GPU using frequent neurons",
        ),
        (
            "2406.06282",
            "PowerInfer 2 smartphone inference",
            "run large language models on a smartphone with limited memory",
            "smartphone memory constraints in running a large model",
        ),
        (
            "2505.22954",
            "Darwin Godel Machine",
            "archive self modifying coding agents with evolutionary search",
            "evolutionary search with a persistent archive of coding programs",
        ),
    ],
    "research": [
        (
            "2605.03042",
            "ARIS autonomous research",
            "executor and reviewer across model families critique experimental evidence",
            "independent cross model reviewer of research evidence",
        ),
        (
            "2603.08127",
            "EvoScientist evolving scientists",
            "multi agent scientific discovery with evolving research experience",
            "scientific discovery using evolving collaboration between agents",
        ),
        (
            "2610.22146",
            "FastVLA compression",
            "adapt visual tokens over time according to the task",
            "task conditioned temporal compression of robot visual tokens",
        ),
        (
            "2611.08827",
            "ActPrune visual pruning",
            "ground visual token removal in actions",
            "pruning with action grounding for vision language action models",
        ),
        (
            "2610.05273",
            "stage aware visual pruning",
            "decide when and what to prune in VLA stages",
            "stage specific decisions for pruning VLA vision tokens",
        ),
        (
            "2512.05964",
            "training time action conditioning",
            "condition on actions at training time for efficient real time chunking",
            "training a policy to condition on prior actions for chunking",
        ),
        (
            "2509.23224",
            "leave no observation behind",
            "correct VLA action chunks in real time as new observations arrive",
            "adjust a chunk using fresh observations in real time",
        ),
        (
            "2604.02965",
            "open loop planning closed loop verification",
            "verify speculative actions using closed loop feedback",
            "robotic speculative verification with closed loop feedback",
        ),
    ],
}


def clean(text):
    return " ".join(re.findall("[a-z0-9]+", text.lower()))


def make(data=DATA):
    corpus = []
    for rows in data.values():
        for ref, title, abstract, q in rows:
            corpus.append((ref, dict(title=clean(title), abstract=clean(abstract))))
    if len({r for r, _ in corpus}) != len(corpus):
        raise ValueError("Duplicate keys")
    parts = {"dev": [], "test": []}
    for topic, rows in data.items():
        if len(rows) < 3:
            raise ValueError("Need 3 or more cases per topic")
        for i, (ref, _, __, q) in enumerate(rows):
            batch = corpus[:]
            random.Random(73 + len(parts["dev"]) + len(parts["test"])).shuffle(batch)
            parts["dev" if i < len(rows) - 2 else "test"].append(
                dict(
                    topic=topic,
                    query=clean(q),
                    papers=[p for _, p in batch],
                    gold=next(j for j, (r, p) in enumerate(batch) if r == ref),
                    reference=ref,
                )
            )
    return parts

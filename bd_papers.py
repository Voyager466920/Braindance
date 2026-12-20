"""Public retrieval only. No model-provided URL is opened."""

import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


def fetch(url, timeout, headers=None):
    req = urllib.request.Request(
        url, headers={"User-Agent": "Braindance/0.1", **(headers or {})}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(3000000)


def arxiv(q, timeout):
    terms = re.findall(r"[A-Za-z0-9]+", q)[:6]
    if not terms:
        raise ValueError("Need English keywords")
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
        {"search_query": " AND ".join("all:" + t for t in terms), "max_results": 5}
    )
    root = ET.fromstring(fetch(url, timeout))
    for e in root.findall("{*}entry"):

        def v(name, entry=e):
            return " ".join((entry.findtext("{*}" + name) or "").split())

        if "arxiv.org/abs/" in v("id"):
            yield dict(
                title=v("title"),
                abstract=v("summary"),
                url=v("id"),
                date=v("published")[:10],
            )


def scholar(q, timeout):
    url = (
        "https://api.semanticscholar.org/graph/v1/paper/search?"
        + urllib.parse.urlencode(
            {"query": q, "fields": "title,abstract,url,year", "limit": 5}
        )
    )
    key = os.getenv("S2_API_KEY")
    data = json.loads(fetch(url, timeout, {"x-api-key": key} if key else {}))
    for p in data["data"]:
        if p.get("url") and p.get("abstract"):
            yield dict(
                title=p["title"],
                abstract=p["abstract"],
                url=p["url"],
                date=str(p.get("year")),
            )


def collect(queries, state, checkpoint, remaining):
    cache = state["cache"]
    found = {}
    for q in dict.fromkeys(queries):
        for provider in (arxiv, scholar):
            key = provider.__name__ + " " + q
            if key not in cache and state.get("cooldown", {}).get(key, 0) > time.time():
                continue
            if key not in cache:
                for attempt in range(2):
                    if provider == arxiv:
                        time.sleep(max(0, state.get("arxiv_at", 0) + 3.1 - time.time()))
                        state["arxiv_at"] = time.time()
                    timeout = min(18, remaining())
                    try:
                        rows = list(provider(q, timeout))
                        cache[key] = rows
                        break
                    except (OSError, ValueError, ET.ParseError, KeyError) as e:
                        state["errors"].append([key, str(e)[:180]])
                        state.setdefault("cooldown", {})[key] = time.time() + 300
                        if getattr(e, "code", None) == 429:
                            break
                        if not attempt:
                            time.sleep(2)
                checkpoint()
            for p in cache.get(key, []):
                norm = re.sub(r"\W", "", p["title"].lower())
                if norm and p["abstract"]:
                    found.setdefault(norm, dict(p, abstract=p["abstract"][:2200]))
    return [dict(p, id=f"P{i}") for i, p in enumerate(found.values(), 1)]

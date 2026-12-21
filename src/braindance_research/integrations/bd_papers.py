"""Public retrieval only. No model-provided URL is opened."""

import email.utils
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


ARXIV_ID = re.compile(r"\d{4}\.\d{4,5}(?:v\d+)?", re.ASCII)


def arxiv(q, timeout):
    terms = re.findall(r"[A-Za-z0-9]+", q)[:6]
    if not terms:
        raise ValueError("Need English keywords")
    if ARXIV_ID.fullmatch(q):
        params = {"id_list": q}
    else:
        params = {
            "search_query": " AND ".join("all:" + t for t in terms),
            "max_results": 5,
        }
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(params)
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


def retry_delay(error):
    value = (getattr(error, "headers", None) or {}).get("Retry-After", "")
    try:
        seconds = int(value)
    except ValueError:
        try:
            seconds = email.utils.parsedate_to_datetime(value).timestamp() - time.time()
        except (TypeError, ValueError, OverflowError):
            return 300
    return max(3, seconds)


def retrieve(provider, q, state, checkpoint, remaining):
    name = provider.__name__
    key = name + " " + q
    cache = state["cache"]
    if key in cache:
        return cache[key]
    cooldown = state.setdefault("cooldown", {})
    if max(cooldown.get(key, 0), cooldown.get(name, 0)) > time.time():
        return []
    for attempt in range(2):
        interval = 3.1 if provider is arxiv else 1.1
        wait = max(0, state.get(name + "_at", 0) + interval - time.time())
        if wait:
            time.sleep(min(wait, remaining()))
        timeout = min(18, remaining())
        state[name + "_at"] = time.time()
        try:
            rows = list(provider(q, timeout))
        except (OSError, ValueError, ET.ParseError, KeyError) as error:
            state["errors"].append([key, str(error)[:180]])
            if getattr(error, "code", None) == 429:
                cooldown[name] = time.time() + retry_delay(error)
                checkpoint()
                return []
            if not attempt:
                time.sleep(min(2, remaining()))
                continue
            cooldown[key] = time.time() + 300
            checkpoint()
            return []
        cache[key] = rows
        cooldown.pop(key, None)
        checkpoint()
        return rows


def collect(queries, state, checkpoint, remaining):
    found = {}
    sources = set()
    failed = []
    for q in dict.fromkeys(queries):
        direct = ARXIV_ID.fullmatch(q)
        providers = (arxiv,) if direct else (arxiv, scholar)
        for provider in providers:
            rows = retrieve(provider, q, state, checkpoint, remaining)
            key = provider.__name__ + " " + q
            if key not in state["cache"]:
                failed.append(key)
                continue
            if provider is arxiv and not direct and not rows:
                # A six-term conjunction can exclude a relevant title.
                terms = re.findall(r"[A-Za-z0-9]+", q)
                if len(terms) > 3:
                    relaxed = " ".join(terms[:3])
                    rows = retrieve(arxiv, relaxed, state, checkpoint, remaining)
                    if "arxiv " + relaxed not in state["cache"]:
                        failed.append("arxiv " + relaxed)
            for p in rows:
                norm = re.sub(r"\W", "", p["title"].lower())
                if norm and p["abstract"]:
                    if not direct:
                        sources.add(provider.__name__)
                    found.setdefault(norm, dict(p, abstract=p["abstract"][:2200]))
    state["retrieval"] = dict(
        sources=sorted(sources), failed=failed, unique=len(found)
    )
    checkpoint()
    return [dict(p, id=f"P{i}") for i, p in enumerate(found.values(), 1)]

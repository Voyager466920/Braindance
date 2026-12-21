"""Canonical JSON encoding for prompt data, checkpoints and experiment hashes."""

import hashlib
import json


def read(p):
    return json.loads(p.read_text())


def encode(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True)


def digest(x):
    return hashlib.sha256(encode(x).encode()).hexdigest()


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2))
    tmp.replace(path)

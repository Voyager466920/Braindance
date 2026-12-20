"""Install the complete upstream tree, including helpers and both plugin manifests."""

import argparse
import hashlib
import os
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path

REV = "cc50a8d9471dc39dbda1c6487ffcb65deeda3e96"
SHA = "a208115aa66aff74833e380001e347bc49969dda37d785d4c77df53171ebaeaa"
URL = (
    "https://codeload.github.com/wanshuiyin/Auto-claude-code-research-in-sleep/tar.gz/"
    + REV
)


def home():
    return (
        Path(
            os.getenv(
                "BRAINDANCE_ARIS", Path.home() / ".cache" / "braindance" / "aris" / REV
            )
        )
        .expanduser()
        .resolve()
    )


def catalog(root, backend):
    folder = root / "skills"
    if backend == "codex":
        folder /= "skills-codex"
    return {p.parent.name: p for p in sorted(folder.glob("*/SKILL.md"))}


def verify(root):
    for backend in ("claude", "codex"):
        files = catalog(root, backend)
        if (
            len(files) != 88
            or not (root / f".{backend}-plugin" / "plugin.json").is_file()
            or not all(p.is_file() for p in files.values())
        ):
            raise ValueError(
                f"Incomplete {backend} tree at {root}. Run braindance aris install"
            )
    return root


def install(archive=None):
    root = home()
    if root.exists():
        return verify(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        blob = Path(tmp) / "aris.tar.gz"
        with (
            (
                Path(archive).open("rb")
                if archive
                else urllib.request.urlopen(URL, timeout=90)
            ) as src,
            blob.open("wb") as dst,
        ):
            shutil.copyfileobj(src, dst)
        if hashlib.sha256(blob.read_bytes()).hexdigest() != SHA:
            raise ValueError("Upstream archive checksum mismatch. Refusing to unpack.")
        with tarfile.open(blob, "r:gz") as tf:
            if not hasattr(tarfile, "data_filter"):
                raise RuntimeError("Install a patched Python with tarfile.data_filter")
            tf.extractall(Path(tmp) / "tree", filter="data")
        (tree,) = (Path(tmp) / "tree").iterdir()
        verify(tree).rename(root)
    return root


def launch(root, backend, skill, topic):
    files = catalog(root, backend)
    if skill not in files:
        raise ValueError("Unknown skill. See braindance aris list")
    if backend == "claude":
        return ["claude", "--plugin-dir", str(root), f"/aris:{skill} {topic}"]
    return [
        "codex",
        f"Use the original ARIS skill at {files[skill]} and its referenced helpers. Follow its workflow in this project. User request: {topic}",
    ]


def main():
    p = argparse.ArgumentParser(prog="braindance aris")
    p.add_argument("action", choices=["install", "path", "list", "run", "doctor"])
    p.add_argument("skill", nargs="?")
    p.add_argument("topic", nargs="?", default="")
    p.add_argument("--archive", type=Path)
    p.add_argument("--backend", choices=["claude", "codex"], default="claude")
    a = p.parse_args()
    root = install(a.archive) if a.action == "install" else verify(home())
    if a.action == "run":
        raise SystemExit(subprocess.call(launch(root, a.backend, a.skill, a.topic)))
    if a.action == "list":
        print(*catalog(root, a.backend), sep="\n")
    elif a.action == "doctor":
        for b in ("claude", "codex"):
            print(b, len(catalog(root, b)), shutil.which(b) or "CLI missing")
    else:
        print(root)

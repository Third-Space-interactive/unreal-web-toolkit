"""Which packages your web build reads before READY (the boot set), and which it doesn't (candidates for a late chunk).

Input: the container listing and cold loads recorded by Epic's webrun.py (each load folder has result.json and
serve.jsonl, the server's request log). Every range read of a .ucas container is mapped to the packages whose chunks
it overlaps. A package read before READY + margin is boot; every other package in those containers is late.

Measure on a build whose candidate packages already sit in a late container. Epic's service worker answers the
engine's reads from its own whole-file download when it can, and those reads never reach the server, so a build
fetched whole at start-up hides part of its boot set.

Make the listing with UnrealPak (Engine/Binaries/Win64/UnrealPak.exe), from the staged build:
  UnrealPak IoStore "-List=<stage>\\Wasm\\<Project>\\Content\\Paks\\*.utoc" "-csv=utoc.csv"

Usage: python boot_set.py --utoc utoc.csv --runs <load dir> [<load dir> ...] --out <dir> [--margin-s 5]
                          [--container pakchunk0]
Writes boot.txt and late.txt (one long package name per line) and prints the totals.
"""
import argparse
import bisect
import csv
import json
import re
from pathlib import Path

EXT = r"(uasset|umap|ubulk|uexp|uptnl|m\.ubulk|o\.ubulk)"


def package_of(filename):
    """Staged file path -> long package name: /Game for project content, /Engine, /<Plugin> for plugin content."""
    f = filename.replace("\\", "/")
    m = re.search(r"^(.*)/Content/(.+?)\." + EXT + "$", f)
    if not m:
        return None
    root, rel = m.group(1).rstrip("/"), m.group(2)
    if "/Plugins/" in root + "/":
        return "/%s/%s" % (root.split("/")[-1], rel)
    if root == "Engine" or root.endswith("/Engine"):
        return "/Engine/" + rel
    return "/Game/" + rel


class Container:
    def __init__(self, chunks):
        self.chunks = sorted(chunks)
        self.starts = [c[0] for c in self.chunks]
        self.maxend, m = [], 0
        for c in self.chunks:
            m = max(m, c[1])
            self.maxend.append(m)

    def packages(self, lo, hi):
        """Packages whose chunks overlap bytes lo..hi (inclusive)."""
        i = bisect.bisect_right(self.maxend, lo)
        stop = bisect.bisect_right(self.starts, hi)
        return {self.chunks[k][2] for k in range(i, stop) if self.chunks[k][1] > lo}

    def all_packages(self):
        seen = []
        for c in self.chunks:
            if c[2] not in seen:
                seen.append(c[2])
        return seen


def load_containers(utoc_csv, name_filter=None):
    """{container name: Container}, packages only, chunk = (start, end, package, compressed size)."""
    by = {}
    with open(utoc_csv, newline="", encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f, skipinitialspace=True):
            name = r.get("ContainerName", "")
            if name_filter and name_filter not in name:
                continue
            pkg = package_of(r.get("Filename") or "")
            if pkg:
                start, size = int(r["OffsetOnDisk"]), int(r["CompressedSize"])
                by.setdefault(name, []).append((start, start + size, pkg, size))
    return {k: Container(v) for k, v in by.items()}


def range_reads(load_dir, containers):
    """(seconds after READY, container name, lo, hi) for every range read of a listed container."""
    load_dir = Path(load_dir)
    res = json.loads((load_dir / "result.json").read_text(encoding="utf-8"))
    ready = res["markers_s"]["loadtime_ms"]["origin"] / 1000.0 + res["bytes"]["ready_ms"] / 1000.0
    out = []
    for line in (load_dir / "serve.jsonl").read_text(encoding="utf-8").splitlines():
        q = json.loads(line)
        rng, path = q.get("range"), q.get("path", "")
        if not rng or not path.endswith(".ucas"):
            continue
        name = path.rsplit("/", 1)[-1][: -len(".ucas")]
        if name not in containers:
            continue
        lo, hi = rng.split("=", 1)[1].split("-")
        lo = int(lo)
        hi = int(hi) if hi else lo + int(q.get("bytes") or 1) - 1
        out.append((q["t0"] - ready, name, lo, hi))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--utoc", required=True, help="CSV written by UnrealPak IoStore -List ... -csv=")
    ap.add_argument("--runs", nargs="+", required=True, help="cold load folders (result.json + serve.jsonl)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--margin-s", type=float, default=5.0, help="reads up to this long after READY count as boot")
    ap.add_argument("--container", help="only containers whose name contains this text")
    a = ap.parse_args(argv)

    containers = load_containers(a.utoc, a.container)
    boot = set()
    for run in a.runs:
        for t, name, lo, hi in range_reads(run, containers):
            if t <= a.margin_s:
                boot |= containers[name].packages(lo, hi)

    size = {}
    for c in containers.values():
        for _, _, p, s in c.chunks:
            size[p] = size.get(p, 0) + s
    late = sorted(set(size) - boot)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "boot.txt").write_text("".join(p + "\n" for p in sorted(boot)), encoding="utf-8")
    (out / "late.txt").write_text("".join(p + "\n" for p in late), encoding="utf-8")
    mb = lambda ps: sum(size[p] for p in ps) / 1e6
    print(f"boot {len(boot)} packages {mb(boot):.1f} MB, late {len(late)} packages {mb(late):.1f} MB, "
          f"runs {len(a.runs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

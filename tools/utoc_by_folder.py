"""What is in your Unreal web download: compressed bytes per container, per folder and the largest chunks.

Make the listing with UnrealPak (Engine/Binaries/Win64/UnrealPak.exe), from the staged build:
  UnrealPak IoStore "-List=<stage>\\Wasm\\<Project>\\Content\\Paks\\*.utoc" "-csv=utoc.csv"

Usage: python utoc_by_folder.py utoc.csv [--top 15] [--container pakchunk0]
  --container keeps only containers whose name contains the text (pakchunk0 is usually the boot download).
Sizes are compressed bytes, in MB (10^6 bytes), which is what the browser downloads.
"""
import argparse
import csv
import re
from collections import Counter


def rel_path(filename):
    """Staged file path -> Content/... or Plugins/... (the part that tells you where an asset came from)."""
    f = filename.replace("\\", "/")
    m = re.search(r"/(Content|Plugins)/(.*)", f)
    return (m.group(1) + "/" + m.group(2)) if m else f


def summarize(rows, container=None):
    by_container, by2, by3, big = Counter(), Counter(), Counter(), []
    for r in rows:
        name = r.get("ContainerName", "")
        if container and container not in name:
            continue
        size = int(r["CompressedSize"])
        rel = rel_path(r["Filename"])
        parts = rel.split("/")
        by_container[name] += size
        by2["/".join(parts[:3])] += size
        by3["/".join(parts[:4])] += size
        big.append((size, rel, r.get("ChunkType", "")))
    return by_container, by2, by3, sorted(big, reverse=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="CSV written by UnrealPak IoStore -List ... -csv=")
    ap.add_argument("--top", type=int, default=15, help="rows per section (default 15)")
    ap.add_argument("--container", help="only containers whose name contains this text")
    a = ap.parse_args(argv)
    with open(a.csv, newline="", encoding="utf-8", errors="replace") as f:
        rows = list(csv.DictReader(f, skipinitialspace=True))
    by_container, by2, by3, big = summarize(rows, a.container)
    mb = lambda v: f"{v / 1e6:9.1f} MB"
    print("by container:")
    for k, v in by_container.most_common():
        print(f"  {k:60} {mb(v)}")
    print(f"  {'total':60} {mb(sum(by_container.values()))}")
    print("\nby folder (2 levels):")
    for k, v in by2.most_common(a.top):
        print(f"  {k:60} {mb(v)}")
    print("\nby folder (3 levels):")
    for k, v in by3.most_common(a.top):
        print(f"  {k:70} {mb(v)}")
    print("\nlargest chunks:")
    for s, n, t in big[:a.top]:
        print(f"  {mb(s)} {t:18} {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

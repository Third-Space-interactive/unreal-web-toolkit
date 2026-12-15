"""Write a GameOpenOrder.log that puts the packages your first interaction reads at the front of a late container.

At READY, Epic's service worker downloads each late container whole, from its first byte. A read the engine makes
before that download gets there goes to the network as a range request and is not stored, so those bytes come down
twice. IoStore places the packages of the game open order file first, so ordering them by first read fixes that.

Input: the container listing and one or more cold loads recorded by Epic's webrun.py, in which the interaction
(an Import button, a level change) happened. Each range read of the container after READY + --from-s is mapped to
the packages it overlaps; a package's place is its earliest read in any load.

Make the listing with UnrealPak, from the staged build:
  UnrealPak IoStore "-List=<stage>\\Wasm\\<Project>\\Content\\Paks\\*.utoc" "-csv=utoc.csv"

Usage: python open_order.py --utoc utoc.csv --runs <load dir> [<load dir> ...] --container pakchunk1-Wasm
                            --out GameOpenOrder.log [--from-s 0] [--prefix /Game/Your/Folder/]
  --prefix  keep only packages under this path; the ones never read follow, in their current container order.
Put the file in <Project>/Build/Wasm/FileOpenOrder/ (and Build/Wasm_ASTC/FileOpenOrder/ for an ASTC texture set),
package again, and check the new listing.
"""
import argparse
from pathlib import Path

from boot_set import load_containers, range_reads


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--utoc", required=True, help="CSV written by UnrealPak IoStore -List ... -csv=")
    ap.add_argument("--runs", nargs="+", required=True, help="cold load folders (result.json + serve.jsonl)")
    ap.add_argument("--container", required=True, help="the late container's name, e.g. pakchunk1-Wasm")
    ap.add_argument("--out", required=True)
    ap.add_argument("--from-s", type=float, default=0.0, help="count reads from this long after READY")
    ap.add_argument("--prefix", default="", help="only packages whose name starts with this")
    a = ap.parse_args(argv)

    containers = {k: v for k, v in load_containers(a.utoc).items() if k == a.container}
    if not containers:
        print(f"FAILED: no container named {a.container} in {a.utoc}")
        return 1
    c = containers[a.container]
    first = {}
    for run in a.runs:
        for t, _, lo, hi in range_reads(run, containers):
            if t < a.from_s:
                continue
            for p in c.packages(lo, hi):
                if p.startswith(a.prefix) and (p not in first or t < first[p]):
                    first[p] = t
    if not first:
        print("FAILED: no reads of that container after the start time")
        return 1
    disk = {p: i for i, p in enumerate(c.all_packages())}
    read = sorted(first, key=lambda p: (first[p], disk[p]))
    rest = [p for p in disk if a.prefix and p.startswith(a.prefix) and p not in first]
    Path(a.out).write_text("".join(f'"{p}" {i}\n' for i, p in enumerate(read + rest)), encoding="utf-8")
    print(f"{len(read)} packages read (first {first[read[0]]:.2f} s, last {first[read[-1]]:.2f} s after READY), "
          f"{len(rest)} under the prefix not read")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

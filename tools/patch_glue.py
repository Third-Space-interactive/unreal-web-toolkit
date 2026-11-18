"""Patch the 2 GB glue bug in a staged Unreal Engine 5.9 web (Wasm) build.

The JavaScript glue that the 5.9 web build generates indexes the heap with signed shifts (`ptr>>2`). Once the game's
heap passes 2 GB, an address turns negative and the read returns undefined. Typical symptoms: out of memory, or
`createRenderPipeline ... Failed to read the 'vertex' property` / `createBindGroup ... Required member`.

Index shifts are `>>1`, `>>2`, `>>3`; they become `>>>` (unsigned). The UTF-8 encoder's `>>6/10/12/18` stay signed.

Usage: python patch_glue.py <stage Wasm dir>
  <stage Wasm dir> is the staged web folder holding index.html and wasm-cache.json.
Keeps the original glue in <stage>/../_orig-glue/, updates size, sha1 and br in <stage>/wasm-cache.json (the service
worker checks them) and regenerates the .br sibling (needs `pip install brotli`; without it the .br is removed).
Exit 0 patched, 1 nothing to patch or already patched. Run it again after every repackage.
"""
import hashlib, json, re, shutil, sys
from pathlib import Path

SHIFT = re.compile(r"(?<!>)>>(?=\s*[123](?!\d))")  # Shipping glue is minified (p>>2), Development is not (p >> 2)


def main(argv):
    if not argv:
        print(__doc__); return 2
    stage = Path(argv[0]); force = "--force" in argv
    # The glue is the .js next to the game's .wasm in <Project>/Binaries/Wasm (Shipping: <Game>-Wasm-Shipping.js, Development: <Game>.js)
    glues = [w.with_suffix(".js") for w in stage.rglob("*.wasm")
             if w.parent.name == "Wasm" and w.parent.parent.name == "Binaries" and w.with_suffix(".js").exists()]
    if len(glues) != 1:
        print(f"FAILED: expected one glue .js under Binaries/Wasm, found {len(glues)}"); return 1
    js = glues[0]
    s = js.read_text(encoding="utf-8", newline="")  # keep CRLF as is
    n = len(SHIFT.findall(s))
    if n == 0:
        print(f"already patched or nothing to patch: 0 signed index shifts in {js.name}" if ">>>" in s else
              f"FAILED: 0 shifts in {js.name}"); return 1
    orig_dir = stage.parent / "_orig-glue"; orig_dir.mkdir(exist_ok=True)
    if not (orig_dir / js.name).exists():
        shutil.copy2(js, orig_dir / js.name)
    out = SHIFT.sub(">>>", s)
    js.write_text(out, encoding="utf-8", newline="")
    data = js.read_bytes()
    br_size = 0
    br = js.with_name(js.name + ".br")
    try:
        import brotli
        br.write_bytes(brotli.compress(data, quality=11)); br_size = br.stat().st_size
    except ImportError:
        br.unlink(missing_ok=True)
    rel = js.relative_to(stage).as_posix()
    cache_path = stage / "wasm-cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8"))
    hit = [e for e in cache if e.get("url") == rel]
    if len(hit) != 1:
        print(f"FAILED: {rel} not in wasm-cache.json"); return 1
    hit[0].update(size=len(data), sha1=hashlib.sha1(data).hexdigest(), br=br_size)
    text = "[\n" + ",\n".join("  " + json.dumps(e) for e in cache) + "\n]\n"
    cache_path.write_text(text, encoding="utf-8", newline="")
    print(f"PATCHED {n} shifts in {js.name} (size {len(data)}, br {br_size})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

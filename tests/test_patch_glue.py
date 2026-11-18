import hashlib
import json
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "patch_glue.py"

# A small stand-in for the generated glue: five heap index shifts (minified and spaced) that must become unsigned,
# and shifts that must stay as they are (UTF-8 encoder >>6/10/12/18, an existing >>>, a >>= assignment).
GLUE = (
    "HEAP32[p>>2]=v;HEAPU16[q>>1]=w;HEAPF64[r>>3]=x;"
    "(growMemViews(), HEAPU32)[((max) >> 2)] = 1; y = HEAPF64[((p) >> 3)];"
    "a=192|u>>6;b=224|u>>12;c=240|u>>18;d=u>>10;e=n>>>0;f>>=1;\n"
)


def make_stage(tmp, rel="Game/Binaries/Wasm/Game-Wasm-Shipping.js", text=GLUE):
    stage = tmp / "Wasm"
    js = stage / rel
    js.parent.mkdir(parents=True)
    js.write_text(text, encoding="utf-8", newline="")
    js.with_suffix(".wasm").write_bytes(b"\0asm")
    (stage / "wasm-cache.json").write_text(json.dumps([{"url": rel, "size": 1, "sha1": "x", "br": 0}]))
    return stage, js


def run(stage):
    return subprocess.run([sys.executable, str(TOOL), str(stage)], capture_output=True, text=True)


def test_patches_index_shifts_only(tmp_path):
    stage, js = make_stage(tmp_path)
    r = run(stage)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PATCHED 5 shifts" in r.stdout
    s = js.read_text(encoding="utf-8")
    for patched in ("p>>>2", "q>>>1", "r>>>3", "((max) >>> 2)", "((p) >>> 3)"):
        assert patched in s
    for kept in ("u>>6", "u>>12", "u>>18", "u>>10", "n>>>0", "f>>=1"):
        assert kept in s


def test_updates_cache_and_keeps_original(tmp_path):
    stage, js = make_stage(tmp_path)
    assert run(stage).returncode == 0
    entry = json.loads((stage / "wasm-cache.json").read_text())[0]
    data = js.read_bytes()
    assert entry["size"] == len(data)
    assert entry["sha1"] == hashlib.sha1(data).hexdigest()
    assert (tmp_path / "_orig-glue" / js.name).read_text(encoding="utf-8") == GLUE


def test_refuses_already_patched(tmp_path):
    stage, _ = make_stage(tmp_path)
    assert run(stage).returncode == 0
    r = run(stage)
    assert r.returncode == 1 and "already patched" in r.stdout


def test_development_glue_name(tmp_path):
    # Development names the glue <Game>.js, Shipping <Game>-Wasm-Shipping.js; both sit next to the .wasm.
    stage, _ = make_stage(tmp_path, rel="Game/Binaries/Wasm/Game.js")
    r = run(stage)
    assert r.returncode == 0 and "PATCHED 5 shifts" in r.stdout, r.stdout


def test_fails_without_cache_entry(tmp_path):
    stage, _ = make_stage(tmp_path)
    (stage / "wasm-cache.json").write_text("[]")
    r = run(stage)
    assert r.returncode == 1 and "not in wasm-cache.json" in r.stdout

import json

HEADER = ("OrderInContainer, ChunkId, PackageId, PackageName, Filename, ContainerName, Offset, OffsetOnDisk, Size, "
          "CompressedSize, ChunkType\n")
ROWS = [
    ("../../../Game/Content/ShaderArchive-Global.ushaderbytecode", "pakchunk0-Wasm", 0, 500),
    ("../../../Game/Content/A.uasset", "pakchunk0-Wasm", 500, 1000),
    ("../../../Game/Content/B.uasset", "pakchunk0-Wasm", 1500, 2000),
    ("../../../Game/Content/B.ubulk", "pakchunk0-Wasm", 3500, 1000),
    ("../../../Game/Plugins/Sky/Content/S.uasset", "pakchunk0-Wasm", 4500, 1000),
    ("../../../Engine/Content/E.uasset", "pakchunk0-Wasm", 5500, 1000),
    ("../../../Game/Content/C.uasset", "pakchunk1-Wasm", 0, 1000),
    ("../../../Game/Content/D.uasset", "pakchunk1-Wasm", 1000, 1000),
    ("../../../Game/Content/Park/F.uasset", "pakchunk1-Wasm", 2000, 1000),
    ("../../../Game/Content/Park/G.uasset", "pakchunk1-Wasm", 3000, 1000),
]
ORIGIN_MS, READY_MS = 1_000_000, 10_000
READY = (ORIGIN_MS + READY_MS) / 1000


def write_utoc(tmp):
    lines = [f"{i}, c{i}, 0x{i}, , {f}, {c}, {o}, {o}, {s}, {s}, ExportBundleData"
             for i, (f, c, o, s) in enumerate(ROWS)]
    p = tmp / "utoc.csv"
    p.write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")
    return p


def write_load(tmp, name, reads):
    """reads: (seconds after READY, container file, range or None)."""
    d = tmp / name
    d.mkdir()
    (d / "result.json").write_text(json.dumps(
        {"markers_s": {"loadtime_ms": {"origin": ORIGIN_MS}}, "bytes": {"ready_ms": READY_MS}}), encoding="utf-8")
    q = [{"t0": READY + t, "path": "/Game/Content/Paks/" + f, "range": r, "bytes": 1, "method": "GET"}
         for t, f, r in reads]
    (d / "serve.jsonl").write_text("".join(json.dumps(x) + "\n" for x in q), encoding="utf-8")
    return d

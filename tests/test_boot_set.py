import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import boot_set as b  # noqa: E402
from loads import write_load, write_utoc  # noqa: E402

READS = [
    (-7.0, "pakchunk1-Wasm.ucas", "bytes=0-10"),
    (-6.0, "pakchunk0-Wasm.ucas", "bytes=1600-1700"),
    (3.0, "pakchunk0-Wasm.ucas", "bytes=4600-4700"),
    (20.0, "pakchunk0-Wasm.ucas", "bytes=5000-5100"),
    (21.0, "pakchunk1-Wasm.ucas", "bytes=2000-"),
    (1.0, "pakchunk1-Wasm.ucas", None),
    (2.0, "pakchunk0-Wasm.pak", "bytes=0-100000"),
]


def run(tmp_path, *extra):
    load = write_load(tmp_path, "load1", READS)
    out = tmp_path / "out"
    assert b.main(["--utoc", str(write_utoc(tmp_path)), "--runs", str(load), "--out", str(out), *extra]) == 0
    read = lambda n: (out / n).read_text(encoding="utf-8").split()
    return read("boot.txt"), read("late.txt")


def test_boot_and_late(tmp_path, capsys):
    boot, late = run(tmp_path)
    assert boot == ["/Game/B", "/Game/C", "/Sky/S"]
    assert late == ["/Engine/E", "/Game/A", "/Game/D", "/Game/Park/F", "/Game/Park/G"]
    assert "boot 3 packages" in capsys.readouterr().out


def test_reads_map_to_their_own_container(tmp_path):
    boot, _ = run(tmp_path)
    assert "/Game/A" not in boot


def test_margin(tmp_path):
    boot, _ = run(tmp_path, "--margin-s", "0")
    assert boot == ["/Game/B", "/Game/C"]


def test_container_filter(tmp_path):
    boot, late = run(tmp_path, "--container", "pakchunk1")
    assert boot == ["/Game/C"]
    assert late == ["/Game/D", "/Game/Park/F", "/Game/Park/G"]


def test_package_of():
    assert b.package_of("../../../Proj/Content/Maps/L.umap") == "/Game/Maps/L"
    assert b.package_of(r"..\..\..\Proj\Content\T.m.ubulk") == "/Game/T"
    assert b.package_of("../../../Proj/Plugins/Sky/Content/S.uexp") == "/Sky/S"
    assert b.package_of("../../../Engine/Plugins/Fx/Content/N.uasset") == "/Fx/N"
    assert b.package_of("../../../Engine/Content/E.uasset") == "/Engine/E"
    assert b.package_of("../../../Proj/Content/ShaderArchive.ushaderbytecode") is None

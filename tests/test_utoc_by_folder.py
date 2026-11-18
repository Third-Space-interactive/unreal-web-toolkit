import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import utoc_by_folder as u  # noqa: E402

HEADER = "OrderInContainer, ChunkId, PackageName, Filename, ContainerName, CompressedSize, ChunkType\n"
ROWS = [
    "0, a, , ../../../Game/Content/City/Cells/C1.uasset, pakchunk0-Wasm, 3000000, ExportBundleData",
    "1, b, , ../../../Game/Content/City/Cells/C2.uasset, pakchunk0-Wasm, 1000000, ExportBundleData",
    "2, c, , ../../../Game/Content/Trees/T1.ubulk, pakchunk1-Wasm, 5000000, BulkData",
    "3, d, , ../../../Game/Plugins/Sky/Content/S.uasset, pakchunk0-Wasm, 500000, ExportBundleData",
]


def write_csv(tmp_path):
    p = tmp_path / "utoc.csv"
    p.write_text(HEADER + "\n".join(ROWS) + "\n", encoding="utf-8")
    return p


def test_totals_by_container_and_folder(tmp_path, capsys):
    assert u.main([str(write_csv(tmp_path))]) == 0
    out = capsys.readouterr().out
    assert "pakchunk0-Wasm" in out and "4.5 MB" in out
    assert "pakchunk1-Wasm" in out and "5.0 MB" in out
    assert "Content/City/Cells" in out and "4.0 MB" in out
    assert "total" in out and "9.5 MB" in out


def test_container_filter(tmp_path, capsys):
    assert u.main([str(write_csv(tmp_path)), "--container", "pakchunk1"]) == 0
    out = capsys.readouterr().out
    assert "Trees" in out and "City" not in out


def test_rel_path():
    assert u.rel_path(r"..\..\..\Game\Content\A\B.uasset") == "Content/A/B.uasset"
    assert u.rel_path("../../../Game/Plugins/Sky/Content/S.uasset") == "Plugins/Sky/Content/S.uasset"

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import open_order as o  # noqa: E402
from loads import write_load, write_utoc  # noqa: E402

LOAD1 = [
    (-7.0, "pakchunk1-Wasm.ucas", "bytes=0-10"),
    (21.0, "pakchunk1-Wasm.ucas", "bytes=2000-2100"),
    (22.0, "pakchunk1-Wasm.ucas", "bytes=1000-1100"),
    (23.0, "pakchunk0-Wasm.ucas", "bytes=500-600"),
]
LOAD2 = [(15.0, "pakchunk1-Wasm.ucas", "bytes=1500-1600")]


def order(tmp_path, loads, *extra):
    runs = [str(write_load(tmp_path, f"load{i}", r)) for i, r in enumerate(loads)]
    out = tmp_path / "GameOpenOrder.log"
    code = o.main(["--utoc", str(write_utoc(tmp_path)), "--runs", *runs, "--container", "pakchunk1-Wasm",
                   "--out", str(out), *extra])
    return code, (out.read_text(encoding="utf-8").splitlines() if out.exists() else None)


def test_first_read_after_ready_comes_first(tmp_path):
    assert order(tmp_path, [LOAD1]) == (0, ['"/Game/Park/F" 0', '"/Game/D" 1'])


def test_earliest_read_over_loads(tmp_path):
    assert order(tmp_path, [LOAD1, LOAD2])[1] == ['"/Game/D" 0', '"/Game/Park/F" 1']


def test_prefix_appends_unread_packages(tmp_path):
    assert order(tmp_path, [LOAD1], "--prefix", "/Game/Park/")[1] == ['"/Game/Park/F" 0', '"/Game/Park/G" 1']


def test_from_s(tmp_path):
    assert order(tmp_path, [LOAD1], "--from-s", "21.5")[1] == ['"/Game/D" 0']


def test_no_reads_after_start(tmp_path, capsys):
    assert order(tmp_path, [LOAD1], "--from-s", "100") == (1, None)
    assert "FAILED" in capsys.readouterr().out


def test_missing_container(tmp_path, capsys):
    runs = [str(write_load(tmp_path, "load0", LOAD1))]
    assert o.main(["--utoc", str(write_utoc(tmp_path)), "--runs", *runs, "--container", "pakchunk7-Wasm",
                   "--out", str(tmp_path / "x.log")]) == 1
    assert "FAILED" in capsys.readouterr().out

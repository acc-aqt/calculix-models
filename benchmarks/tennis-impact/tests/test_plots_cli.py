import os
import re

import pytest

from benchmark_parameters import COARSE, STRING_BED
from plots import main
from renders import find_cgx
from runner import find_ccx, run_level

CCX = find_ccx()
CGX = find_cgx()


@pytest.mark.skipif(
    CCX is None or CGX is None or not os.environ.get("DISPLAY"),
    reason="needs ccx, cgx ($CGX or PATH) and an X display ($DISPLAY)",
)
def test_coarse_work_dir_gives_every_render_and_the_figures_page(tmp_path):
    work_dir, output_dir = tmp_path / "work", tmp_path / "out"
    run_level(COARSE, STRING_BED, work_dir, CCX)

    code = main(["--work-dir", str(work_dir), "--output-dir", str(output_dir)])

    assert code == 0
    pngs = sorted(p.name for p in (output_dir / "figures").glob("*.png"))
    assert pngs == [
        "fig1-model.png",
        "fig2-reactions.png",
        "fig3-displacement.png",
        "fig4-initial-velocity.png",
        "fig5-peak.png",
        "fig6-hold.png",
    ]
    page = (output_dir / "FIGURES.md").read_text()
    assert "![Figure 1: String bed](figures/fig1-model.png)" in page
    assert "all 70 clamped ends carry 250.0 N" in page
    assert "largest |U| is 0 mm" in page
    assert "the reference fundamental mode (f = 776.13 Hz)" in page
    assert "the centre node swings furthest, w = 0.1000 mm" in page
    assert "under the centre load F = 2.5 N" in page
    assert re.search(r"the centre node deflects by w = 0\.09\d\d mm", page)


def test_missing_solver_output_writes_no_figures(tmp_path, capsys):
    code = main(["--work-dir", str(tmp_path / "work"), "--output-dir", str(tmp_path / "out")])

    assert code == 1
    assert not (tmp_path / "out").exists()
    assert "Run benchmark.py first" in capsys.readouterr().err


def test_missing_cgx_writes_no_figures(tmp_path, capsys, monkeypatch):
    work_dir = tmp_path / "work"
    for run in ("rest", "quasi-static", "free"):
        for suffix in (".frd", ".dat"):
            path = work_dir / "coarse" / run / f"{run}{suffix}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
    monkeypatch.delenv("CGX", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))

    code = main(["--work-dir", str(work_dir), "--output-dir", str(tmp_path / "out")])

    assert code == 2
    assert not (tmp_path / "out").exists()
    assert "cgx not found" in capsys.readouterr().err

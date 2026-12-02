import os
import re
import shutil

import pytest

from ball_runner import run_ball_level
from benchmark_parameters import BALL, BALL_COARSE, COARSE, STRING_BED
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

    code = main(
        ["--levels", "coarse", "--work-dir", str(work_dir), "--output-dir", str(output_dir)]
    )

    assert code == 0
    pngs = sorted(p.name for p in (output_dir / "figures").glob("*.png"))
    assert pngs == [
        "fig1-model-coarse.png",
        "fig2-reactions-coarse.png",
        "fig3-displacement-coarse.png",
        "fig4-initial-velocity-coarse.png",
        "fig5-peak-coarse.png",
        "fig6-hold-coarse.png",
    ]
    page = (output_dir / "FIGURES.md").read_text()
    assert "## Stage 1: string bed" in page
    assert "## Stage 2" not in page
    assert "| coarse 1/bay |" in page
    assert "![Figure 1, coarse 1/bay: String bed](figures/fig1-model-coarse.png)" in page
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
    err = capsys.readouterr().err
    assert "Run benchmark.py first" in err
    assert "fine" in err


def test_missing_cgx_writes_no_figures(tmp_path, capsys, monkeypatch):
    work_dir = tmp_path / "work"
    for run in ("rest", "quasi-static", "free"):
        for suffix in (".frd", ".dat"):
            path = work_dir / "coarse" / run / f"{run}{suffix}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
    monkeypatch.delenv("CGX", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))

    code = main(
        ["--levels", "coarse", "--work-dir", str(work_dir), "--output-dir", str(tmp_path / "out")]
    )

    assert code == 2
    assert not (tmp_path / "out").exists()
    assert "cgx not found" in capsys.readouterr().err


STAGE_1_SECTION = "## Stage 1: string bed\n\n### Figure 1. String bed\n\nkept as it was\n"


@pytest.mark.skipif(
    CCX is None or CGX is None or not os.environ.get("DISPLAY"),
    reason="needs ccx, cgx ($CGX or PATH) and an X display ($DISPLAY)",
)
def test_stage_2_renders_the_ball_squeeze_and_drop_next_to_stage_1s_figures(tmp_path):
    work_dir, output_dir = tmp_path / "work", tmp_path / "out"
    run_ball_level(BALL_COARSE, BALL, work_dir, CCX)
    output_dir.mkdir()
    (output_dir / "FIGURES.md").write_text(f"# Old title\n\n{STAGE_1_SECTION}")

    code = main(
        ["--stage", "2", "--levels", "coarse", "--work-dir", str(work_dir),
         "--output-dir", str(output_dir)]
    )  # fmt: skip

    assert code == 0
    pngs = sorted(p.name for p in (output_dir / "figures").glob("*.png"))
    assert pngs == ["fig7-ball-coarse.png", "fig8-squeeze-coarse.png", "fig9-drop-coarse.png"]
    page = (output_dir / "FIGURES.md").read_text()
    assert STAGE_1_SECTION in page
    assert page.index(STAGE_1_SECTION) < page.index("## Stage 2: ball")
    assert "| coarse 4/edge |" in page
    assert (
        "![Figure 7, coarse 4/edge: Ball between the plates](figures/fig7-ball-coarse.png)" in page
    )
    assert "256 C3D8 elements and 321 nodes" in page
    # Prototype: the reaction first passes 80 N at 80.7 N, t = 81.385 ms.
    squeeze = re.search(r"reaches 80 N: F = (\d+\.\d) N", page)
    assert squeeze is not None
    assert 80 <= float(squeeze.group(1)) < 82
    # Prototype: 469 N at t = 2.013 ms.
    drop = re.search(r"the largest contact force, F = (\d+) N", page)
    assert drop is not None
    assert 400 < float(drop.group(1)) < 560
    # Prototype: the surface's von Mises stress peaks at 0.257 MPa in the drop run's contact
    # patch, at the pole's neighbours.
    peaks = re.findall(r"von Mises stress peaks at (\d\.\d+) MPa", page)
    assert len(peaks) == 2
    assert 0.2 < float(peaks[1]) < 0.3


def test_stage_2_missing_drop_output_writes_no_figures(tmp_path, capsys):
    work_dir = tmp_path / "work"
    for name in ("squeeze.inp", "squeeze.frd", "squeeze.dat"):
        path = work_dir / "coarse" / "squeeze" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()

    code = main(
        ["--stage", "2", "--levels", "coarse", "--work-dir", str(work_dir),
         "--output-dir", str(tmp_path / "out")]
    )  # fmt: skip

    assert code == 1
    assert not (tmp_path / "out").exists()
    err = capsys.readouterr().err
    assert "drop.frd" in err
    assert "squeeze.frd" not in err
    assert "benchmark.py --stage 2" in err


@pytest.mark.skipif(
    CCX is None or CGX is None or not os.environ.get("DISPLAY"),
    reason="needs ccx, cgx ($CGX or PATH) and an X display ($DISPLAY)",
)
def test_stage_3_renders_the_centre_impact_and_plots_the_contact_forces(tmp_path, centre_impact):
    # The centre impact's output stands in for the edge impact's: a second real run would
    # take minutes more.
    work_dir, output_dir = tmp_path / "work", tmp_path / "out"
    solved = centre_impact.work_dir / "medium" / "impact"
    for job in ("impact", "impact-260"):
        (work_dir / "medium" / job).mkdir(parents=True)
        for suffix in (".frd", ".dat"):
            shutil.copy(solved / f"impact{suffix}", work_dir / "medium" / job)

    code = main(["--stage", "3", "--work-dir", str(work_dir), "--output-dir", str(output_dir)])

    assert code == 0
    pngs = sorted(p.name for p in (output_dir / "figures").glob("*.png"))
    assert pngs == [
        "fig10-impact-first-touch.png",
        "fig10-impact-lift-off.png",
        "fig10-impact-peak.png",
        "fig11-contact-force.png",
    ]
    page = (output_dir / "FIGURES.md").read_text()
    assert "## Stage 3: ball on the string bed" in page
    assert "| first touch | peak | lift-off |" in page
    # Prototype: 2001 N at t = 1.906 ms, the centre crossing 26.6 mm down.
    peak = re.search(
        r"the largest contact force, F = (\d+) N\. The centre crossing is (\S+) mm", page
    )
    assert peak is not None
    assert 1700 < float(peak.group(1)) < 2200
    assert 24 < float(peak.group(2)) < 29
    assert "at the edge crossing (99, −7.29) mm" in page


def test_stage_3_missing_edge_impact_output_writes_no_figures(tmp_path, capsys):
    work_dir = tmp_path / "work"
    for name in ("impact.frd", "impact.dat"):
        path = work_dir / "medium" / "impact" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()

    code = main(
        ["--stage", "3", "--work-dir", str(work_dir), "--output-dir", str(tmp_path / "out")]
    )

    assert code == 1
    assert not (tmp_path / "out").exists()
    err = capsys.readouterr().err
    assert str(work_dir / "medium" / "impact-260" / "impact.dat") in err
    assert str(work_dir / "medium" / "impact" / "impact.dat") not in err
    assert "benchmark.py --stage 3" in err

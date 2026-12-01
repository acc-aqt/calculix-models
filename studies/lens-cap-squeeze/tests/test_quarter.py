from pathlib import Path

import pytest

from ccx_run import find_ccx, solve
from force_curve import HALF_A_FINGER, OUT_73_PAD, WHOLE_CAP_PLUS_PAD, read_curve

STUDY = Path(__file__).resolve().parent.parent
QUARTER = STUDY / "quarter"
OUT_73_DAT = STUDY / "reference" / "out-73-squeeze.dat"
WHOLE_CAP_DAT = STUDY / "results" / "squeeze.dat"
PAD = "Nfing"
"""Node set of the half pad's reference node in the quarter decks."""
CURVED_RUN = "size 1 curved"
RUNS = {"size 2": "squeeze-s2", "size 1": "squeeze-s1", CURVED_RUN: "squeeze-s1-curved"}
"""The quarter's runs by deck stem: straight-sided at sizes 2 and 1, and curved at size 1."""
CURVED_MESH = QUARTER / "cap-s1-curved.inp"
"""Not committed (about 5 MB): made again from its call in cad_mesh.json."""
README_GAPS = [
    ("size 2", "out-73", "quarter at size 2 is {} from `out-73`"),
    ("whole cap", "size 2", "whole cap is {} from the quarter"),
    ("size 1", "size 2", "size 1 is {} from size 2"),
    ("size 1", "out-73", "quarter at size 1 is {} from `out-73`"),
    (CURVED_RUN, "size 1", "curved size 1 is {} from straight"),
    (CURVED_RUN, "out-73", "curved quarter at size 1 is {} from `out-73`"),
]
"""Each end-force gap the README states: run, the run it is measured against, and the phrase.
The whole cap against the quarter at the same size shows whether symmetry holds through the
stick-slip; size 2 against size 1 and curved against straight are the mesh check."""


def percent(gap: float) -> str:
    """A gap as the README writes it, with a true minus sign."""
    return f"{100 * gap:+.1f} %".replace("-", "−")


def readme() -> str:
    return (STUDY / "README.md").read_text()


@pytest.fixture(scope="module")
def quarter_dats(tmp_path_factory) -> dict[str, Path]:
    """Each quarter run's .dat: solved now when ccx is there (size 2 in about two minutes, each
    size 1 in about twenty), else the committed one. The curved run is solved only when its mesh
    has been made again."""
    ccx = find_ccx()
    dats = {}
    for run, stem in RUNS.items():
        mesh_missing = run == CURVED_RUN and not CURVED_MESH.exists()
        if ccx is None or mesh_missing:
            dats[run] = QUARTER / "results" / f"{stem}.dat"
        else:
            dats[run] = solve(QUARTER / f"{stem}.inp", tmp_path_factory.mktemp(stem), ccx)
    return dats


@pytest.fixture(scope="module")
def end_forces(quarter_dats) -> dict[str, float]:
    forces = {
        run: read_curve(dat, PAD, finger_share=HALF_A_FINGER)[-1][1]
        for run, dat in quarter_dats.items()
    }
    forces["out-73"] = read_curve(OUT_73_DAT, OUT_73_PAD, finger_share=HALF_A_FINGER)[-1][1]
    forces["whole cap"] = read_curve(WHOLE_CAP_DAT, WHOLE_CAP_PLUS_PAD)[-1][1]
    print("\nForce per finger at 10 mm: " + ", ".join(f"{k} {v:.4f} N" for k, v in forces.items()))
    return forces


@pytest.mark.parametrize("run", RUNS)
def test_the_quarter_squeezes_the_cap_the_full_10_mm(quarter_dats, run):
    curve = read_curve(quarter_dats[run], PAD, finger_share=HALF_A_FINGER)

    assert curve[-1][0] == pytest.approx(10.0)


@pytest.mark.parametrize("run", RUNS)
def test_the_readme_states_each_quarter_end_force(end_forces, run):
    assert f"{end_forces[run]:.4f} N" in readme()


@pytest.mark.parametrize(("run", "against", "phrase"), README_GAPS, ids=lambda v: str(v))
def test_the_readme_states_each_end_force_gap(end_forces, run, against, phrase):
    gap = end_forces[run] / end_forces[against] - 1
    print(f"{run} vs {against} {percent(gap)}")

    assert phrase.format(percent(gap)) in readme()


def test_the_readme_explains_the_quarter_gaps():
    assert "**Why the quarter" in readme()

from pathlib import Path

import pytest

from ccx_run import find_ccx, solve
from force_curve import read_curve

STUDY = Path(__file__).resolve().parent.parent
QUARTER = STUDY / "quarter"
CURVED_MESH = QUARTER / "cap-s1-curved.inp"
OUT_73_DAT = STUDY / "reference" / "out-73-squeeze.dat"
WHOLE_CAP_DAT = STUDY / "results" / "squeeze.dat"
PAD = "Nfing"
"""Node set of the half pad's reference node in the quarter decks."""
HALF_A_FINGER = 0.5
"""The quarter's pad is half a finger, as in out-73, so its reaction is doubled."""
RUNS = {"size 2": "squeeze-s2", "size 1": "squeeze-s1", "size 1 curved": "squeeze-s1-curved"}
"""The quarter's runs by deck stem: straight-sided at sizes 2 and 1, and curved at size 1."""


def percent(gap: float) -> str:
    """A gap as the README writes it, with a true minus sign."""
    return f"{100 * gap:+.1f} %".replace("-", "\u2212")


@pytest.fixture(scope="module")
def quarter_dats(tmp_path_factory) -> dict[str, Path]:
    """Each quarter run's .dat: solved now when ccx is there (size 2 in about two minutes, each
    size 1 in about twenty), else the committed one. The curved mesh is not committed, so its run
    is solved only after it is made again from the call in cad_mesh.json."""
    ccx = find_ccx()
    dats = {}
    for run, stem in RUNS.items():
        deck = QUARTER / f"{stem}.inp"
        if ccx is None or (stem == "squeeze-s1-curved" and not CURVED_MESH.exists()):
            dats[run] = QUARTER / "results" / f"{stem}.dat"
        else:
            dats[run] = solve(deck, tmp_path_factory.mktemp(stem), ccx)
    return dats


@pytest.fixture(scope="module")
def end_forces(quarter_dats) -> dict[str, float]:
    forces = {
        run: read_curve(dat, PAD, finger_share=HALF_A_FINGER)[-1][1]
        for run, dat in quarter_dats.items()
    }
    forces["out-73"] = read_curve(OUT_73_DAT, "NREF", finger_share=HALF_A_FINGER)[-1][1]
    forces["whole cap"] = read_curve(WHOLE_CAP_DAT, "Nfingp")[-1][1]
    print("\nForce per finger at 10 mm: " + ", ".join(f"{k} {v:.4f} N" for k, v in forces.items()))
    return forces


@pytest.mark.parametrize("run", RUNS)
def test_the_quarter_squeezes_the_cap_the_full_10_mm(quarter_dats, run):
    curve = read_curve(quarter_dats[run], PAD, finger_share=HALF_A_FINGER)

    assert curve[-1][0] == pytest.approx(10.0)


def test_the_readme_states_the_quarter_gaps_to_out_73_and_the_whole_cap(end_forces):
    # The whole cap to the quarter on the same mesh size shows whether symmetry holds through
    # the stick-slip; the quarter to out-73 is the STEP route's gap without the whole cap.
    readme = (STUDY / "README.md").read_text()
    quarter = end_forces["size 2"]
    to_out_73 = quarter / end_forces["out-73"] - 1
    whole_to_quarter = end_forces["whole cap"] / quarter - 1
    print(f"quarter vs out-73 {percent(to_out_73)}, whole vs quarter {percent(whole_to_quarter)}")

    assert f"{quarter:.4f} N" in readme
    assert f"quarter at size 2 is {percent(to_out_73)} from `out-73`" in readme
    assert f"whole cap is {percent(whole_to_quarter)} from the quarter" in readme
    assert "**Why the quarter" in readme


def test_the_readme_states_how_far_the_force_moves_from_size_2_to_size_1(end_forces):
    readme = (STUDY / "README.md").read_text()
    refined = end_forces["size 1"]
    change = refined / end_forces["size 2"] - 1
    to_out_73 = refined / end_forces["out-73"] - 1
    print(f"size 1 vs size 2 {percent(change)}, size 1 vs out-73 {percent(to_out_73)}")

    assert f"{refined:.4f} N" in readme
    assert f"size 1 is {percent(change)} from size 2" in readme
    assert f"quarter at size 1 is {percent(to_out_73)} from `out-73`" in readme


def test_the_readme_states_how_far_curved_elements_move_the_size_1_force(end_forces):
    readme = (STUDY / "README.md").read_text()
    curved = end_forces["size 1 curved"]
    change = curved / end_forces["size 1"] - 1
    to_out_73 = curved / end_forces["out-73"] - 1
    print(f"size 1 curved vs straight {percent(change)}, vs out-73 {percent(to_out_73)}")

    assert f"{curved:.4f} N" in readme
    assert f"curved size 1 is {percent(change)} from straight" in readme
    assert f"curved quarter at size 1 is {percent(to_out_73)} from `out-73`" in readme

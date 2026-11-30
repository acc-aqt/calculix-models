import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from force_curve import read_curve

STUDY = Path(__file__).resolve().parent.parent
DECK = STUDY / "squeeze.inp"
COMMITTED_DAT = STUDY / "results" / "squeeze.dat"
OUT_73_DAT = STUDY / "reference" / "out-73-squeeze.dat"
OUT_73_END_FORCE = 4.8440
"""N per finger at 10 mm squeeze, the last row of out-73/force_deflection.csv."""
THRESHOLD = 0.05
PLUS_PAD = "Nfingp"
"""Node set of the +x pad's reference node in squeeze.inp."""
MINUS_PAD = "Nfingm"
"""Node set of the -x pad's reference node in squeeze.inp."""


def find_ccx() -> Path | None:
    """$CCX if set, else ccx on PATH; None when there is no such executable."""
    found = shutil.which(os.environ.get("CCX") or "ccx")
    return Path(found) if found else None


def solve(work: Path, ccx: Path) -> Path:
    """Solve a copy of the committed deck and its includes in `work`; return its .dat."""
    includes = re.findall(r"^\*INCLUDE, INPUT=(\S+)", DECK.read_text(), re.MULTILINE)
    for name in [DECK.name, *includes]:
        shutil.copy(STUDY / name, work / name)
    env = {**os.environ, "OMP_NUM_THREADS": "4"}
    completed = subprocess.run(
        [str(ccx), "-i", DECK.stem], cwd=work, env=env, capture_output=True, text=True
    )
    assert completed.returncode == 0, completed.stdout[-2000:]
    return work / f"{DECK.stem}.dat"


@pytest.fixture(scope="module")
def step_route_dat(tmp_path_factory) -> Path:
    """The STEP route's .dat: solved now when ccx is there (about ten minutes), else the
    committed one."""
    ccx = find_ccx()
    if ccx is None:
        return COMMITTED_DAT
    return solve(tmp_path_factory.mktemp("squeeze"), ccx)


@pytest.fixture(scope="module")
def end_force_gap(step_route_dat) -> float:
    squeeze, force = read_curve(step_route_dat, PLUS_PAD)[-1]
    gap = force / OUT_73_END_FORCE - 1
    print(
        f"\nSTEP route {force:.4f} N at {squeeze:.4f} mm, out-73 {OUT_73_END_FORCE} N: "
        f"gap {100 * gap:+.1f} % (threshold ±{100 * THRESHOLD:.0f} %)"
    )
    return gap


def test_the_out_73_reference_reads_as_its_published_curve():
    # The last rows of lens-cap-design/fea/out-73/force_deflection.csv.
    curve = read_curve(OUT_73_DAT, "NREF", finger_share=0.5)

    assert len(curve) == 22
    assert curve[-2] == pytest.approx((9.6465, 4.6837), abs=5e-5)
    assert curve[-1] == pytest.approx((10.0, OUT_73_END_FORCE), abs=5e-5)


def test_the_step_route_squeezes_the_cap_the_full_10_mm(step_route_dat):
    curve = read_curve(step_route_dat, PLUS_PAD)

    assert curve[-1][0] == pytest.approx(10.0)


def test_both_fingers_push_with_the_same_force(step_route_dat):
    plus = read_curve(step_route_dat, PLUS_PAD)
    minus = read_curve(step_route_dat, MINUS_PAD, pad_at="-x")

    assert [s for s, _ in minus] == pytest.approx([s for s, _ in plus])
    assert minus[-1][1] == pytest.approx(plus[-1][1], rel=0.01)


def test_the_readme_states_the_end_force_gap_and_whether_it_is_within_5_percent(end_force_gap):
    # A gap above 5 % is reported and explained, not a failure (spec #52); the README's
    # verdict has to match the gap, and its comparison section has to explain it.
    readme = (STUDY / "README.md").read_text()
    verdict = "inside" if abs(end_force_gap) <= THRESHOLD else "outside"

    assert f"{100 * end_force_gap:+.1f} %" in readme
    assert f"{verdict} the 5 % threshold" in readme
    assert "**Why the gap" in readme

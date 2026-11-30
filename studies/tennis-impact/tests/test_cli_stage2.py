import functools
import re

import pytest
from test_cli import fake_ccx

from ball import POLE
from ball_deck import generate_drop_deck
from benchmark import main
from benchmark_parameters import BALL, BALL_MESH_LEVELS
from runner import find_ccx

CCX = find_ccx()
needs_ccx = pytest.mark.skipif(
    CCX is None,
    reason="ccx not found: set CCX or run inside the calculix-bench environment",
)


def run_stage2(tmp_path, *levels, ccx=None):
    report = tmp_path / "REPORT-stage2.md"
    argv = ["--stage", "2", "--report", str(report), "--work-dir", str(tmp_path / "work")]
    argv += ["--levels", *levels] if levels else []
    argv += ["--ccx", str(ccx)] if ccx else []
    return main(argv), report


@needs_ccx
def test_coarse_squeeze_and_drop_write_a_report_with_the_deformation_and_the_rebound(
    tmp_path, capsys
):
    code, report = run_stage2(tmp_path, "coarse")

    assert code == 0
    text = report.read_text()
    assert "Version 2.24" in text
    assert "| Ball | d = 67 mm, m = 57.7 g |" in text
    assert re.search(r"\| Rubber \| compressible Neo-Hooke, E = 1\.411 MPa", text)
    # Prototype: Δt_crit = 33.55 µs from the coarse ball's elements, 34.53 µs from the contact.
    row = re.search(
        r"^\| coarse \| 4 \| 321 \| 256 \| 1\.678e-05 \| 3\.355e-05 \| 0\.5 \| 3\.355e-05 "
        r"\| 3\.453e-05 \| 6621 \|$",
        text,
        re.MULTILINE,
    )
    assert row is not None
    squeeze = re.search(r"^\| coarse \| (\S+) \| 5\.6–7\.4 \| yes \|$", text, re.MULTILINE)
    assert squeeze is not None
    assert 5.6 <= float(squeeze.group(1)) <= 7.4

    # Prototype: 6.78 m/s, a COR of 0.961, 3.49 ms on the plate, 479 N, a drift of 0.37 % and
    # 0.65 mm into the plate against a tolerance of 1.81 mm.
    drop = re.search(
        r"^\| coarse \| (\S+) \| (\S+) \| (\S+) \| (\S+) \| (\S+) \| (\S+) \| 1\.81 \|$",
        text,
        re.MULTILINE,
    )
    assert drop is not None
    rebound, cor, contact_time, peak, drift, penetration = map(float, drop.groups())
    assert rebound == pytest.approx(cor * 7.05, abs=0.01)
    assert 0.9 < cor <= 1.0
    assert 3.0 < contact_time < 4.0
    assert 400 < peak < 560
    assert 0 < drift < 1.0
    assert 0 < penetration < 1.81
    assert re.search(r"^\| coarse \| squeeze \| 6621 \| \d+\.\d \|$", text, re.MULTILINE)
    assert re.search(r"^\| coarse \| drop \| 470 \| \d+\.\d \|$", text, re.MULTILINE)
    assert "135–147 cm from 254 cm, a COR of 0.73–0.76" in text
    assert "4–4.5 ms" in text
    assert "**not evaluated (needs the coarse, medium and fine levels)**" in text
    out = capsys.readouterr().out
    assert str(report) in out
    assert "drop run" in out


def squeeze_dat(deformation_at_80_n, peak_force=120.0):
    """A .dat as ccx prints it for the squeeze run: the fixed plate's force rises linearly to
    `peak_force` while the poles close by `deformation_at_80_n` per 80 N."""
    tables = []
    for i in range(21):
        time, force = i * 1e-3, peak_force * i / 20
        closing = force / 80.0 * deformation_at_80_n
        tables += [
            f" forces (fx,fy,fz) for set FIXED and time  {time:.7E}",
            "",
            f"       900  0.000000E+00  0.000000E+00  {force / 2:.6E}",
            f"       901  0.000000E+00  0.000000E+00  {force / 2:.6E}",
            "",
            f" displacements (vx,vy,vz) for set POLE and time  {time:.7E}",
            "",
            "       295  0.000000E+00  0.000000E+00  0.000000E+00",
            "",
            f" displacements (vx,vy,vz) for set TOPPOLE and time  {time:.7E}",
            "",
            f"       313  0.000000E+00  0.000000E+00  {-closing:.6E}",
            "",
        ]
    return "\n".join(tables) + "\n"


DROP_FRAMES = (
    # time, ball speed in z (mm/s), contact force (N), depth of the pole into the plate (mm)
    (0.0, -7050.0, 0.0, 0.0),
    (1.0e-3, -3000.0, 300.0, 0.4),
    (2.0e-3, 0.0, 450.0, 0.6),
    (3.0e-3, 4000.0, 250.0, 0.3),
    (4.0e-3, 6900.0, 0.0, 0.0),
    (5.0e-3, 6900.0, 0.0, 0.0),
)


@functools.cache
def drop_dat(level, energy_lost=0.0):
    """A .dat as ccx prints it for the drop run: the ball moves as a rigid body with its pole in
    contact, and the energy it lacks sits in its internal energy apart from `energy_lost`."""
    deck = generate_drop_deck(BALL, level)
    nodes = deck.model.ball.nodes
    (pole,) = deck.model.ball.node_sets[POLE]
    pole_area = deck.model.ball.surface_areas()[pole]
    initial = 0.5 * BALL.mass * BALL.drop_speed**2
    tables = []
    for time, speed, force, depth in DROP_FRAMES:
        spring = 0.5 * deck.model.penalty * pole_area * depth**2
        internal = initial - 0.5 * BALL.mass * speed**2 - spring - energy_lost * initial
        tables += [
            f" total force (fx,fy,fz) for set FIXED and time  {time:.7E}",
            "",
            f"        0.000000E+00  0.000000E+00  {force:.6E}",
            "",
            f" total internal energy for set BALL and time  {time:.7E}",
            "",
            f"        {internal:.6E}",
            "",
            " relative contact displacement (slave node,normal,tang1,tang2) for all contact "
            f"elements and time {time:.7E}",
            "",
            *([f"{pole:>10} {-depth:.6E}  0.000000E+00  0.000000E+00"] if depth else []),
            "",
            f" velocities (vx,vy,vz) for set BALLN and time  {time:.7E}",
            "",
            *(f"{n:>10}  0.000000E+00  0.000000E+00  {speed:.6E}" for n in nodes),
            "",
        ]
    return "\n".join(tables) + "\n"


DROP_FORCE_INCREMENT = 0.1e-3
"""The fake drop run's time increment in s; it prints every 10th increment."""


def drop_force_dat():
    """A .dat as ccx prints it for the drop run's force job: the fixed plate's total force at
    every increment, nonzero from 0.9 ms to 3.1 ms, between the drop run's printed times, and
    450 N at its peak."""
    tables = []
    for i in range(51):
        time = i * DROP_FORCE_INCREMENT
        force = 450.0 - 400.0 * abs(i - 20) / 11 if 9 <= i <= 31 else 0.0
        tables += [
            f" total force (fx,fy,fz) for set FIXED and time  {time:.7E}",
            "",
            f"        0.000000E+00  0.000000E+00  {force:.6E}",
            "",
        ]
    return "\n".join(tables) + "\n"


FAKE_INCREMENTS = {"squeeze": 6000, "drop": 400, "dropforce": 400}
"""The increments the fake ccx claims to have run, in the .frd it writes for each job."""


def increments_frd(increments):
    """A .frd as ccx writes it, its last frame written at increment `increments`."""
    return (
        "    1C\n"
        f"    1PSTEP                         1  {increments:>10}           1\n"
        "  100CL  101 1.00000E-03           0                     1    1           1\n"
        " 9999\n"
    )


def fake_stage2_ccx(tmp_path, deformation_at_80_n=6.5, peak_force=120.0, energy_lost=0.0):
    """A ccx that copies each level's squeeze or drop .dat into the job directory, picking it by
    the level's directory name and the job name."""
    source = tmp_path / "dats"
    source.mkdir()
    for level in BALL_MESH_LEVELS:
        (source / f"{level.name}-squeeze.dat").write_text(
            squeeze_dat(deformation_at_80_n, peak_force)
        )
        (source / f"{level.name}-drop.dat").write_text(drop_dat(level, energy_lost))
        (source / f"{level.name}-dropforce.dat").write_text(drop_force_dat())
        for job, increments in FAKE_INCREMENTS.items():
            (source / f"{level.name}-{job}.frd").write_text(increments_frd(increments))
    level = '$(basename "$(dirname "$PWD")")'
    return fake_ccx(
        tmp_path,
        f"cp {source}/{level}-$2.dat $2.dat; cp {source}/{level}-$2.frd $2.frd; "
        "echo ' Job finished'",
    )


def test_all_three_levels_inside_the_band_pass_with_exit_code_0(tmp_path, capsys):
    code, report = run_stage2(tmp_path, ccx=fake_stage2_ccx(tmp_path, deformation_at_80_n=6.5))

    assert code == 0
    text = report.read_text()
    for name in ("coarse", "medium", "fine"):
        assert re.search(rf"^\| {name} \| 6\.50 \| 5\.6–7\.4 \| yes \|$", text, re.MULTILINE)
        # The rigid ball leaves at 6.9 m/s after 2.2 ms on the plate, at most 450 N and 0.6 mm
        # in: the contact time is counted in the force job's increments.
        assert re.search(
            rf"^\| {name} \| 6\.90 \| 0\.979 \| 2\.20 \| 450 \| 0\.00 \| 0\.60 \| \S+ \|$",
            text,
            re.MULTILINE,
        )
    assert "| Verdict | **PASS** |" in text
    # The increments are the ones ccx ran, from its .frd, not the planned step time over Δt.
    assert re.search(r"^\| fine \| squeeze \| 6000 \| \d+\.\d \|$", text, re.MULTILINE)
    assert re.search(r"^\| fine \| drop \| 400 \| \d+\.\d \|$", text, re.MULTILINE)
    assert re.search(r"^\| fine \| 12 \| .* \| 6000 \|$", text, re.MULTILINE)
    assert "Verdict: PASS" in capsys.readouterr().out


def test_a_level_outside_the_band_writes_the_report_and_exits_with_1(tmp_path, capsys):
    code, report = run_stage2(tmp_path, ccx=fake_stage2_ccx(tmp_path, deformation_at_80_n=8.0))

    assert code == 1
    text = report.read_text()
    assert re.search(r"^\| coarse \| 8\.00 \| 5\.6–7\.4 \| no \|$", text, re.MULTILINE)
    assert "| Verdict | **FAIL** |" in text
    assert "Verdict: FAIL" in capsys.readouterr().out


def test_the_rebound_and_contact_time_stay_out_of_the_verdict(tmp_path):
    # Every level's lossless ball rebounds far above the ITF band, and the verdict still passes.
    code, report = run_stage2(tmp_path, ccx=fake_stage2_ccx(tmp_path))

    assert code == 0
    assert "| Verdict | **PASS** |" in report.read_text()


def test_a_drop_run_that_trips_a_guard_stops_stage_2_without_writing_a_report(tmp_path, capsys):
    code, report = run_stage2(tmp_path, "coarse", ccx=fake_stage2_ccx(tmp_path, energy_lost=0.05))

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "energy-drift guard" in err
    assert "no report written" in err


def test_ccx_failure_stops_stage_2_without_writing_a_report(tmp_path, capsys):
    ccx = fake_ccx(tmp_path, "echo ' *ERROR in calinput: something broke'; exit 201")

    code, report = run_stage2(tmp_path, "coarse", ccx=ccx)

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "*ERROR in calinput: something broke" in err
    assert "no report written" in err


def test_a_squeeze_that_never_reaches_80_n_stops_without_writing_a_report(tmp_path, capsys):
    code, report = run_stage2(tmp_path, "coarse", ccx=fake_stage2_ccx(tmp_path, peak_force=79.0))

    assert code == 2
    assert not report.exists()
    assert "never reached 80 N" in capsys.readouterr().err


def test_missing_ccx_stops_stage_2_without_writing_a_report(tmp_path, capsys):
    code, report = run_stage2(tmp_path, ccx=tmp_path / "no-such-ccx")

    assert code == 2
    assert not report.exists()
    assert "ccx" in capsys.readouterr().err

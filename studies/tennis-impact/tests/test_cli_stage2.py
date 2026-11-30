import re

import pytest
from test_cli import fake_ccx

from benchmark import main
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
def test_coarse_squeeze_writes_a_report_with_the_deformation_at_80_n_inside_the_itf_band(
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
    assert "**not evaluated (needs the coarse, medium and fine levels)**" in text
    assert str(report) in capsys.readouterr().out


def squeeze_dat(path, deformation_at_80_n, peak_force=120.0):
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
    path.write_text("\n".join(tables) + "\n")
    return path


def test_all_three_levels_inside_the_band_pass_with_exit_code_0(tmp_path, capsys):
    dat = squeeze_dat(tmp_path / "squeeze.dat", deformation_at_80_n=6.5)
    ccx = fake_ccx(tmp_path, f"cp {dat} .; echo ' Job finished'")

    code, report = run_stage2(tmp_path, ccx=ccx)

    assert code == 0
    text = report.read_text()
    for name in ("coarse", "medium", "fine"):
        assert re.search(rf"^\| {name} \| 6\.50 \| 5\.6–7\.4 \| yes \|$", text, re.MULTILINE)
    assert "| Verdict | **PASS** |" in text
    assert "Verdict: PASS" in capsys.readouterr().out


def test_a_level_outside_the_band_writes_the_report_and_exits_with_1(tmp_path, capsys):
    dat = squeeze_dat(tmp_path / "squeeze.dat", deformation_at_80_n=8.0)
    ccx = fake_ccx(tmp_path, f"cp {dat} .; echo ' Job finished'")

    code, report = run_stage2(tmp_path, ccx=ccx)

    assert code == 1
    text = report.read_text()
    assert re.search(r"^\| coarse \| 8\.00 \| 5\.6–7\.4 \| no \|$", text, re.MULTILINE)
    assert "| Verdict | **FAIL** |" in text
    assert "Verdict: FAIL" in capsys.readouterr().out


def test_ccx_failure_stops_stage_2_without_writing_a_report(tmp_path, capsys):
    ccx = fake_ccx(tmp_path, "echo ' *ERROR in calinput: something broke'; exit 201")

    code, report = run_stage2(tmp_path, "coarse", ccx=ccx)

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "*ERROR in calinput: something broke" in err
    assert "no report written" in err


def test_a_squeeze_that_never_reaches_80_n_stops_without_writing_a_report(tmp_path, capsys):
    dat = squeeze_dat(tmp_path / "squeeze.dat", deformation_at_80_n=6.5, peak_force=79.0)
    ccx = fake_ccx(tmp_path, f"cp {dat} .; echo ' Job finished'")

    code, report = run_stage2(tmp_path, "coarse", ccx=ccx)

    assert code == 2
    assert not report.exists()
    assert "never reached 80 N" in capsys.readouterr().err


def test_missing_ccx_stops_stage_2_without_writing_a_report(tmp_path, capsys):
    code, report = run_stage2(tmp_path, ccx=tmp_path / "no-such-ccx")

    assert code == 2
    assert not report.exists()
    assert "ccx" in capsys.readouterr().err

import re

import pytest
from broken_variants import offset_tension_variant, over_critical_variant

from benchmark import main
from benchmark_parameters import COARSE, STRING_BED
from deck import QUASI_STATIC, generate_deck
from runner import find_ccx, run_ccx, run_quasi_static, run_rest

CCX = find_ccx()
needs_ccx = pytest.mark.skipif(
    CCX is None,
    reason="ccx not found: set CCX or run inside the calculix-bench environment",
)


@needs_ccx
def test_coarse_run_writes_a_report_with_version_parameters_coarse_row_and_no_verdict(
    tmp_path, capsys
):
    report = tmp_path / "REPORT.md"
    code = main(
        ["--levels", "coarse", "--report", str(report), "--work-dir", str(tmp_path / "work")]
    )

    assert code == 0
    text = report.read_text()
    assert "Version 2.24" in text
    assert "[FIGURES.md](FIGURES.md)" in text
    assert "| Pre-tension | T₀ = 250 N in every string |" in text
    assert "| Strings | 16 main × 19 cross, d = 1.3 mm |" in text
    # Prototype: 330 nodes, 555 SPRINGA + 330 MASS elements, Δt_crit = 3.740 µs, a reference
    # centre stiffness of 26.54 N/mm, a reference fundamental of 776.13 Hz and a fine reference
    # of 777.08 Hz.
    row = re.search(
        r"^\| coarse \| 1 \| 330 \| 885 \| 1\.870e-06 \| 3\.740e-06 \| (\S+) "
        r"\| (\S+) \| 26\.54 \| (\S+) "
        r"\| (\S+) \| 776\.13 \| (\S+) \| 777\.08 \| (\S+) \|$",
        text,
        re.MULTILINE,
    )
    assert row is not None
    tension, stiffness, stiffness_error, measured, error, drift = map(float, row.groups())
    assert tension < 0.001
    assert stiffness == pytest.approx(26.54, rel=2e-2)
    assert abs(stiffness_error) < 2.0
    assert measured == pytest.approx(776.13, rel=1e-2)
    assert abs(error) < 1.0
    assert 0 < drift < 0.1
    assert "roughly 500–600 Hz" in text
    assert "**not evaluated (needs the coarse, medium and fine levels)**" in text
    assert str(report) in capsys.readouterr().out


def fake_ccx(tmp_path, solve):
    """A ccx script that prints a version for -v and runs the shell lines `solve` for -i."""
    ccx = tmp_path / "ccx"
    ccx.write_text(
        f'#!/bin/sh\nif [ "$1" = "-v" ]; then echo "This is Version 2.24"; exit 0; fi\n{solve}\n'
    )
    ccx.chmod(0o755)
    return ccx


def run_coarse(tmp_path, ccx):
    report = tmp_path / "REPORT.md"
    code = main(
        [
            "--levels", "coarse",
            "--report", str(report),
            "--work-dir", str(tmp_path / "work"),
            "--ccx", str(ccx),
        ]
    )  # fmt: skip
    return code, report


def test_ccx_failure_stops_without_writing_a_report(tmp_path, capsys):
    ccx = fake_ccx(tmp_path, "echo ' *ERROR in calinput: something broke'; exit 201")

    code, report = run_coarse(tmp_path, ccx)

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "*ERROR in calinput: something broke" in err
    assert "no report written" in err


def test_finished_job_without_reactions_stops_without_writing_a_report(tmp_path, capsys):
    ccx = fake_ccx(tmp_path, ": > \"$2.dat\"; echo ' Job finished'")

    code, report = run_coarse(tmp_path, ccx)

    assert code == 2
    assert not report.exists()
    assert "clamped-end reactions" in capsys.readouterr().err


def test_missing_ccx_stops_without_writing_a_report(tmp_path, capsys):
    report = tmp_path / "REPORT.md"
    code = main(["--report", str(report), "--ccx", str(tmp_path / "no-such-ccx")])

    assert code == 2
    assert not report.exists()
    assert "ccx" in capsys.readouterr().err


@needs_ccx
def test_tripped_tension_guard_stops_without_writing_a_report(tmp_path, capsys):
    # A ccx stand-in that hands back the results of the offset-tension deck variant, whose
    # springs sit at T₀ + 2.5 N, 1 % above the pre-tension.
    offset = tmp_path / "offset"
    run_ccx(offset_tension_variant(generate_deck(STRING_BED, COARSE), shift=2.5), offset, CCX)
    ccx = fake_ccx(tmp_path, f"cp {offset / 'rest.dat'} .; echo ' Job finished'")

    code, report = run_coarse(tmp_path, ccx)

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "tension guard" in err
    assert "no report written" in err


@needs_ccx
def test_tripped_energy_drift_guard_stops_without_writing_a_report(tmp_path, capsys):
    # A ccx stand-in that hands back good rest and quasi-static runs and the free-vibration
    # results of the over-critical deck variant, whose Δt is 1.6 × Δt_crit.
    solved = tmp_path / "solved"
    run_rest(COARSE, STRING_BED, solved, CCX)
    run_quasi_static(COARSE, STRING_BED, solved, CCX)
    run_ccx(over_critical_variant(STRING_BED, COARSE, factor=1.6), solved / "free", CCX)
    good = solved / "coarse"
    ccx = fake_ccx(
        tmp_path,
        f"cp {good / 'rest' / 'rest.dat'} {good / 'quasi-static' / 'quasi-static.dat'} "
        f"{solved / 'free' / 'free.dat'} .; echo ' Job finished'",
    )

    code, report = run_coarse(tmp_path, ccx)

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "energy-drift guard" in err
    assert "no report written" in err


def replaying_ccx(tmp_path, solved, overrides=None):
    """A ccx stand-in that hands back the .dat a real run left in `solved` for the same mesh
    level and run, or the one in `overrides` for that level and run when there is one."""
    lookup = f'"{overrides}/$level/$2/$2.dat"' if overrides else '""'
    return fake_ccx(
        tmp_path,
        'level=$(basename "$(dirname "$PWD")")\n'
        f"override={lookup}\n"
        'if [ -f "$override" ]; then cp "$override" .; '
        f'else cp "{solved}/$level/$2/$2.dat" .; fi\n'
        "echo ' Job finished'",
    )


def run_all_levels(tmp_path, ccx):
    report = tmp_path / "REPORT.md"
    code = main(["--report", str(report), "--work-dir", str(tmp_path / "work"), "--ccx", str(ccx)])
    return code, report


@needs_ccx
def test_all_three_levels_within_tolerance_pass_with_exit_code_0(tmp_path, capsys, all_levels):
    code, report = run_all_levels(tmp_path, replaying_ccx(tmp_path, all_levels.work_dir))

    assert code == 0
    text = report.read_text()
    for name, segments in (("coarse", 1), ("medium", 2), ("fine", 4)):
        assert re.search(rf"^\| {name} \| {segments} \| ", text, re.MULTILINE)
    assert "| Verdict | **PASS** |" in text
    assert "Verdict: PASS" in capsys.readouterr().out


@needs_ccx
def test_a_failing_level_still_writes_the_report_and_exits_with_1(tmp_path, capsys, all_levels):
    # The coarse quasi-static run of the offset-tension variant: its strings sit at T₀ + 10 N,
    # 4 % above the pre-tension, so the bed is about 4 % stiffer than the reference.
    overrides = tmp_path / "overrides"
    deck = offset_tension_variant(generate_deck(STRING_BED, COARSE, QUASI_STATIC), shift=10.0)
    run_ccx(deck, overrides / "coarse" / QUASI_STATIC, CCX)
    ccx = replaying_ccx(tmp_path, all_levels.work_dir, overrides)

    code, report = run_all_levels(tmp_path, ccx)

    assert code == 1
    text = report.read_text()
    row = re.search(r"^\| coarse \| 1 \| (?:\S+ \| ){7}(\S+) \|", text, re.MULTILINE)
    assert row is not None
    assert float(row.group(1)) == pytest.approx(4.0, abs=0.5)
    assert "| Verdict | **FAIL** |" in text
    assert "Verdict: FAIL" in capsys.readouterr().out

import re

import pytest
from broken_variants import offset_tension_variant

from benchmark import main
from benchmark_parameters import COARSE, STRING_BED
from deck import generate_deck
from runner import find_ccx, run_ccx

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
    # Prototype: 330 nodes, 555 SPRINGA + 330 MASS elements, Δt_crit = 2.763 µs.
    row = re.search(
        r"^\| coarse 1/bay \| 330 \| 885 \| 1\.381e-06 \| 2\.763e-06 \| (\S+) \|$",
        text,
        re.MULTILINE,
    )
    assert row is not None
    assert float(row.group(1)) < 0.001
    assert "not evaluated" in text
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
    ccx = fake_ccx(tmp_path, ": > rest.dat; echo ' Job finished'")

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
    run_ccx(offset_tension_variant(generate_deck(STRING_BED, COARSE), shift=2.5).text, offset, CCX)
    ccx = fake_ccx(tmp_path, f"cp {offset / 'rest.dat'} .; echo ' Job finished'")

    code, report = run_coarse(tmp_path, ccx)

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "tension guard" in err
    assert "no report written" in err

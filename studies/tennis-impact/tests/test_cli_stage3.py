import re

import pytest
from broken_variants import over_critical_impact_variant
from test_ball_deck import deck_nodes
from test_cli import fake_ccx

from benchmark import main
from benchmark_parameters import BALL_COARSE, MEDIUM
from runner import find_ccx, run_ccx

CCX = find_ccx()
needs_ccx = pytest.mark.skipif(
    CCX is None,
    reason="ccx not found: set CCX or run inside the calculix-bench environment",
)


def run_stage3(tmp_path, *args, ccx=None):
    report = tmp_path / "REPORT-stage3.md"
    argv = ["--stage", "3", "--report", str(report), "--work-dir", str(tmp_path / "work")]
    argv += [*args, "--ccx", str(ccx)] if ccx else list(args)
    return main(argv), report


def replaying_ccx(tmp_path, solved):
    """A ccx stand-in that hands back the .dat and .frd a real job of the same name left in
    `solved`."""
    return fake_ccx(
        tmp_path,
        f'cp "{solved}/$2.dat" .; if [ -f "{solved}/$2.frd" ]; then cp "{solved}/$2.frd" .; fi\n'
        "echo ' Job finished'",
    )


def recording_ccx(tmp_path):
    """A ccx stand-in that notes the job directory it was started in, then fails."""
    log = tmp_path / "jobs.log"
    return fake_ccx(tmp_path, f'echo "$PWD" >> "{log}"; exit 201'), log


@needs_ccx
def test_medium_centre_impact_writes_report_stage3_and_exits_0(tmp_path, capsys, centre_impact):
    solved = centre_impact.work_dir / "medium" / "impact"
    ccx = replaying_ccx(tmp_path, solved)

    code, report = run_stage3(tmp_path, "--levels", "medium", ccx=ccx)

    assert code == 0
    assert report.name == "REPORT-stage3.md"
    text = report.read_text()
    result = centre_impact.result
    assert "Version 2.24" in text
    assert "| Verdict | **not evaluated** |" in text
    assert "at 30 m/s normal to it" in text
    assert "e_ball = 0.75" in text
    assert re.search(
        r"^\| medium \| coarse \| 5\.042e-07 \| 3\.355e-05 \| 3\.890e-06 \| 5\.042e-07 "
        r"\| 2\.521e-07 \|$",
        text,
        re.MULTILINE,
    )
    assert re.search(
        rf"^\| medium \| coarse \| \(0\.0, -7\.3\) \| 1 \| {result.cor:.3f} "
        rf"\| {result.loss_corrected_cor:.3f} \| {result.contact_time * 1e3:.2f} \| ",
        text,
        re.MULTILINE,
    )
    assert re.search(rf"^\| medium \| coarse \| {result.increments} \| \d+\.\d \|$", text, re.M)
    assert not re.search(r"^\| fine \|", text, re.MULTILINE)
    assert "![Ball on the string bed, centre impact](figures/anim4-centre-impact.gif)" in text
    out = capsys.readouterr().out
    assert str(report) in out
    assert "Verdict: not evaluated" in out


@needs_ccx
def test_stage_3_also_runs_the_edge_impact_of_the_figures_on_the_medium_bed(
    tmp_path, centre_impact
):
    # A ccx stand-in that replays the centre impact for every job and notes where it ran.
    solved = centre_impact.work_dir / "medium" / "impact"
    log = tmp_path / "jobs.log"
    ccx = fake_ccx(
        tmp_path,
        f'echo "$PWD" >> "{log}"; cp "{solved}/$2.dat" .; '
        f'if [ -f "{solved}/$2.frd" ]; then cp "{solved}/$2.frd" .; fi\n'
        "echo ' Job finished'",
    )

    code, report = run_stage3(tmp_path, "--levels", "medium", ccx=ccx)

    assert code == 0
    work = tmp_path / "work" / "medium"
    assert sorted(set(log.read_text().splitlines())) == [
        str(work / "impact"),
        str(work / "impact-260"),
    ]
    assert re.search(r"^\| medium \| coarse \| \(99\.0, -7\.3\) \|", report.read_text(), re.M)


@needs_ccx
def test_a_tripped_guard_stops_stage_3_without_writing_a_report(tmp_path, capsys):
    # A ccx stand-in that hands back the run of the over-critical variant, whose Δt is
    # 2 × Δt_crit.
    solved = tmp_path / "solved"
    run_ccx(over_critical_impact_variant(MEDIUM, BALL_COARSE, factor=2.0), solved, CCX)

    code, report = run_stage3(tmp_path, "--levels", "medium", ccx=replaying_ccx(tmp_path, solved))

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "energy-drift guard" in err
    assert "no report written" in err


def test_ccx_failure_stops_stage_3_without_writing_a_report(tmp_path, capsys):
    ccx = fake_ccx(tmp_path, "echo ' *ERROR in calinput: something broke'; exit 201")

    code, report = run_stage3(tmp_path, "--levels", "medium", ccx=ccx)

    assert code == 2
    assert not report.exists()
    err = capsys.readouterr().err
    assert "*ERROR in calinput: something broke" in err
    assert "no report written" in err


def test_missing_ccx_stops_stage_3_without_writing_a_report(tmp_path, capsys):
    code, report = run_stage3(tmp_path, ccx=tmp_path / "no-such-ccx")

    assert code == 2
    assert not report.exists()
    assert "ccx" in capsys.readouterr().err


def test_stage_3_starts_on_the_medium_bed_with_the_coarse_ball_by_default(tmp_path):
    ccx, log = recording_ccx(tmp_path)

    run_stage3(tmp_path, ccx=ccx)

    (job,) = log.read_text().splitlines()
    assert job == str(tmp_path / "work" / "medium" / "impact")
    deck = (tmp_path / "work" / "medium" / "impact" / "impact.inp").read_text()
    # 885 bed nodes and the coarse ball's 321.
    assert len(deck_nodes(deck)) == 885 + 321


def test_ball_level_flag_picks_the_ball(tmp_path):
    ccx, log = recording_ccx(tmp_path)

    run_stage3(tmp_path, "--levels", "fine", "--ball-level", "medium", ccx=ccx)

    (job,) = log.read_text().splitlines()
    assert job == str(tmp_path / "work" / "fine" / "impact")
    deck = (tmp_path / "work" / "fine" / "impact" / "impact.inp").read_text()
    # 1995 bed nodes and the medium ball's 2273.
    assert len(deck_nodes(deck)) == 1995 + 2273

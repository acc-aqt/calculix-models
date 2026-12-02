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
    # Without the grid switch, no grid.
    assert "## Grid" not in text
    assert not (tmp_path / "work" / "grid").exists()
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


REPLAY = 'cp "{solved}/$2.dat" .; if [ -f "{solved}/$2.frd" ]; then cp "{solved}/$2.frd" .; fi'
"""Shell lines that hand back the .dat and .frd a real job of the same name left in `solved`."""


def grid_ccx(tmp_path, solved, grid_job):
    """A ccx stand-in that replays the real centre run in `solved` for the centre study and
    runs the shell lines `grid_job` for every grid job."""
    return fake_ccx(
        tmp_path,
        'case "$PWD" in */grid/*)\n'
        f"{grid_job}\n"
        ";;\nesac\n"
        f'{REPLAY.format(solved=solved)}\necho " Job finished"',
    )


@needs_ccx
def test_the_grid_runs_its_points_as_single_threaded_jobs_after_the_centre_study(
    tmp_path, capsys, monkeypatch, centre_impact
):
    monkeypatch.setattr("os.cpu_count", lambda: 10)
    log = tmp_path / "jobs.log"
    ccx = grid_ccx(
        tmp_path,
        centre_impact.work_dir / "medium" / "impact",
        f'echo "$PWD $OMP_NUM_THREADS" >> "{log}"; exit 201',
    )

    code, report = run_stage3(
        tmp_path, "--levels", "medium", "--grid", "--grid-spacing", "5", ccx=ccx
    )

    assert code == 2
    assert not report.exists()
    jobs = sorted(log.read_text().splitlines())
    # Spacing 5 leaves three crossings of the medium bed, all started at once.
    assert len(jobs) == 3
    assert all(job.startswith(str(tmp_path / "work" / "grid" / "medium")) for job in jobs)
    assert all(job.endswith(" 1") for job in jobs)
    assert "no report written" in capsys.readouterr().err


@needs_ccx
def test_the_grid_runs_at_most_cores_minus_2_jobs_at_once(tmp_path, monkeypatch, centre_impact):
    monkeypatch.setattr("os.cpu_count", lambda: 4)
    log = tmp_path / "jobs.log"
    ccx = grid_ccx(
        tmp_path,
        centre_impact.work_dir / "medium" / "impact",
        f'echo start >> "{log}"; sleep 0.5; echo end >> "{log}"; exit 201',
    )

    run_stage3(tmp_path, "--levels", "medium", "--grid", "--grid-spacing", "4", ccx=ccx)

    running, most = 0, 0
    for event in log.read_text().split():
        running += 1 if event == "start" else -1
        most = max(most, running)
    assert most == 2


@needs_ccx
def test_the_grid_adds_its_table_best_bounce_spot_expectations_and_map_to_the_report(
    tmp_path, capsys, centre_impact
):
    solved = centre_impact.work_dir / "medium" / "impact"
    # Every grid point replays the centre run, so every point bounces alike.
    ccx = grid_ccx(
        tmp_path, solved, f'{REPLAY.format(solved=solved)}; echo " Job finished"; exit 0'
    )

    code, report = run_stage3(
        tmp_path, "--levels", "medium", "--grid", "--grid-spacing", "5", ccx=ccx
    )

    assert code == 0
    text = report.read_text()
    result = centre_impact.result
    lossless, corrected = f"{result.cor:.3f}", f"{result.loss_corrected_cor:.3f}"
    assert "## Grid" in text
    assert "spacing 5" in text
    for x, y in [("0.0", "-7.3"), ("82.5", "-7.3"), ("0.0", "-80.2")]:
        assert re.search(rf"^\| \({x}, {y}\) \| {lossless} \| {corrected} \| ", text, re.MULTILINE)
    assert re.search(r"total wall time of \d+ s", text)
    assert "## Best-bounce spot" in text
    assert f"(0.0, ±7.3) mm, loss-corrected apparent COR {corrected}" in text
    assert "e_ball = 0.73" in text and "e_ball = 0.76" in text
    assert "## Expectations" in text
    # Every point bounces alike, so the best-bounce spot is the centre and nothing rises.
    assert text.split("## Expectations")[1].count("| **held** |") == 2
    assert "![Loss-corrected apparent COR map](figures/map-loss-corrected-cor.png)" in text
    assert (tmp_path / "figures" / "map-loss-corrected-cor.png").stat().st_size > 0
    assert "3 grid points" in capsys.readouterr().out


def test_ball_level_flag_picks_the_ball(tmp_path):
    ccx, log = recording_ccx(tmp_path)

    run_stage3(tmp_path, "--levels", "fine", "--ball-level", "medium", ccx=ccx)

    (job,) = log.read_text().splitlines()
    assert job == str(tmp_path / "work" / "fine" / "impact")
    deck = (tmp_path / "work" / "fine" / "impact" / "impact.inp").read_text()
    # 1995 bed nodes and the medium ball's 2273.
    assert len(deck_nodes(deck)) == 1995 + 2273

import animations
from animations import (
    ANIMATIONS,
    MAX_FRAMES,
    animation_section,
    ball_script,
    bed_script,
    frame_numbers,
    impact_animation_script,
)
from ball_renders import VON_MISES
from benchmark_parameters import BALL_COARSE, MEDIUM
from impact_deck import generate_impact_deck
from renders import OUT_OF_PLANE


def frames_of(script: str) -> list[int]:
    return [int(line.split()[1]) for line in script.splitlines() if line.startswith("ds ")][1:]


def test_frames_are_the_named_datasets_up_to_the_end_time():
    names = ["DISP", "VELO"] * 4
    times = [0.1, 0.1, 0.2, 0.2, 0.3, 0.3, 0.4, 0.4]

    assert frame_numbers(names, times, "DISP", 0.3) == [1, 3, 5]
    assert frame_numbers(names, times, "VELO", float("inf")) == [2, 4, 6, 8]


def test_long_runs_are_thinned_to_at_most_max_frames_evenly_spread():
    count = 3 * MAX_FRAMES + 1
    frames = frame_numbers(["STRESS"] * count, [0.0] * count, "STRESS", 1.0)

    assert len(frames) <= MAX_FRAMES
    assert frames[0] == 1
    assert len({b - a for a, b in zip(frames, frames[1:], strict=False)}) == 1


def test_each_frame_resets_the_colour_scale_and_writes_one_image():
    # cgx resets min and max with every ds, so a fixed scale has to be set per frame.
    script = ball_script("drop.frd", [2, 5, 8], 0.26)
    lines = script.splitlines()

    assert frames_of(script) == [2, 5, 8]
    assert lines.count("hcpy png") == 3
    assert lines.count("min 0") == 3 and lines.count("max 0.26") == 3
    assert f"ds 2 e {VON_MISES}" in lines
    assert lines[0] == "read drop.frd" and lines[-1] == "quit"


def test_bed_frames_show_the_out_of_plane_displacement_on_a_symmetric_scale():
    lines = bed_script("free.frd", [1, 3], 0.1).splitlines()

    assert f"ds 3 e {OUT_OF_PLANE}" in lines
    assert lines.count("min -0.1") == 2 and lines.count("max 0.1") == 2


def test_impact_frames_show_the_strings_deflection_on_a_fixed_scale_under_the_plain_ball():
    deck = generate_impact_deck(MEDIUM, BALL_COARSE)

    script = impact_animation_script("impact.frd", deck, [1, 3, 5])
    lines = script.splitlines()

    assert frames_of(script) == [1, 3, 5]
    assert f"ds 5 e {OUT_OF_PLANE}" in lines
    assert lines.count("hcpy png") == 3
    assert lines.count("min -30") == 3 and lines.count("max 0") == 3
    assert "plus e BALLHALF k" in lines
    assert lines[0] == "read impact.frd" and lines[-1] == "quit"


def test_report_sections_embed_each_stage_gif_with_its_caption():
    for stage, stage_animations in ANIMATIONS.items():
        section = "\n".join(animation_section(stage))
        assert section.startswith("## Animations")
        for animation in stage_animations:
            assert f"(figures/{animation.name})" in section
            assert animation.caption in section
    assert "--stage 2" in "\n".join(animation_section(2))
    assert "--stage 3" in "\n".join(animation_section(3))


def test_missing_solver_output_writes_nothing_and_exits_1(tmp_path, capsys):
    code = animations.main(["--work-dir", str(tmp_path), "--output-dir", str(tmp_path)])

    assert code == 1
    assert "Missing solver output" in capsys.readouterr().err
    assert not (tmp_path / "figures").exists()


def test_stage_3_missing_centre_impact_output_writes_nothing_and_exits_1(tmp_path, capsys):
    code = animations.main(
        ["--stage", "3", "--work-dir", str(tmp_path), "--output-dir", str(tmp_path)]
    )

    assert code == 1
    assert str(tmp_path / "medium" / "impact" / "impact.frd") in capsys.readouterr().err
    assert not (tmp_path / "figures").exists()

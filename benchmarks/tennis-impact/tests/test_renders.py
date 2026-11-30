import pytest

from benchmark_parameters import COARSE, STRING_BED
from deck import CENTRE_NODE, CLAMPED_ENDS, generate_deck
from renders import (
    displacement_script,
    hold_script,
    model_script,
    peak_script,
    reaction_script,
    set_commands,
    velocity_script,
)

REST_DATASETS = {"displacement": 121, "reaction": 122}
FREE_VIBRATION_DATASETS = {"velocity": 2, "peak": 267}
QUASI_STATIC_DATASETS = {"hold": 383}


def set_members(script: str, name: str) -> list[int]:
    return [
        int(n)
        for line in script.splitlines()
        if line.startswith(f"seta {name} n ")
        for n in line.split()[3:]
    ]


def test_long_node_sets_are_built_in_chunks_cgx_reads_whole():
    lines = set_commands("CLAMPED", tuple(range(1, 71)))

    # cgx silently cuts a long seta line; at most 10 ids per line keep all 70.
    assert len(lines) == 7
    assert all(len(line.split()) - 3 <= 10 for line in lines)
    assert set_members("\n".join(lines), "CLAMPED") == list(range(1, 71))


@pytest.mark.parametrize(
    ("script", "datasets"),
    [
        (model_script, REST_DATASETS),
        (reaction_script, REST_DATASETS),
        (displacement_script, REST_DATASETS),
        (velocity_script, FREE_VIBRATION_DATASETS),
        (peak_script, FREE_VIBRATION_DATASETS),
        (hold_script, QUASI_STATIC_DATASETS),
    ],
)
def test_every_script_reads_the_frd_and_rebuilds_the_clamped_ends_and_centre_node(script, datasets):
    deck = generate_deck(STRING_BED, COARSE)

    text = script("job.frd", deck.node_sets, **datasets)

    assert text.splitlines()[0] == "read job.frd"
    assert set_members(text, "CLAMPED") == list(deck.node_sets[CLAMPED_ENDS])
    assert set_members(text, "CENTRE") == list(deck.node_sets[CENTRE_NODE])
    assert "hcpy png" in text


def test_result_scripts_show_the_chosen_datasets_magnitude():
    deck = generate_deck(STRING_BED, COARSE)
    sets = deck.node_sets

    assert "ds 121 e 4" in displacement_script("rest.frd", sets, displacement=121, reaction=122)
    assert "ds 122 e 4" in reaction_script("rest.frd", sets, displacement=121, reaction=122)


def test_free_vibration_scripts_show_the_out_of_plane_component_of_their_dataset():
    sets = generate_deck(STRING_BED, COARSE).node_sets

    assert "ds 2 e 3" in velocity_script("free.frd", sets, **FREE_VIBRATION_DATASETS)
    peak = peak_script("free.frd", sets, **FREE_VIBRATION_DATASETS)
    assert "ds 267 e 3" in peak
    assert "view disp" in peak


def test_hold_script_shows_the_deflected_bed_and_marks_the_load_point():
    sets = generate_deck(STRING_BED, COARSE).node_sets

    hold = hold_script("quasi-static.frd", sets, **QUASI_STATIC_DATASETS)

    assert "ds 383 e 3" in hold
    assert "view disp" in hold
    assert any(line.startswith("plus n CENTRE") for line in hold.splitlines())


def test_model_script_marks_every_node_so_the_segments_per_bay_show():
    sets = generate_deck(STRING_BED, COARSE).node_sets

    model = model_script("rest.frd", sets, **REST_DATASETS)

    assert "plus n all k" in model.splitlines()

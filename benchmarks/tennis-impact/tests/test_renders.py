import pytest

from benchmark_parameters import COARSE, STRING_BED
from deck import CENTRE_NODE, CLAMPED_ENDS, generate_deck
from renders import displacement_script, model_script, reaction_script, set_commands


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


@pytest.mark.parametrize("script", [model_script, reaction_script, displacement_script])
def test_every_script_reads_the_frd_and_rebuilds_the_clamped_ends_and_centre_node(script):
    deck = generate_deck(STRING_BED, COARSE)

    text = script("rest.frd", deck.node_sets, displacement=121, reaction=122)

    assert text.splitlines()[0] == "read rest.frd"
    assert set_members(text, "CLAMPED") == list(deck.node_sets[CLAMPED_ENDS])
    assert set_members(text, "CENTRE") == list(deck.node_sets[CENTRE_NODE])
    assert "hcpy png" in text


def test_result_scripts_show_the_chosen_datasets_magnitude():
    deck = generate_deck(STRING_BED, COARSE)
    sets = deck.node_sets

    assert "ds 121 e 4" in displacement_script("rest.frd", sets, displacement=121, reaction=122)
    assert "ds 122 e 4" in reaction_script("rest.frd", sets, displacement=121, reaction=122)

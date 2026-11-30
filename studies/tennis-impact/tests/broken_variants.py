"""Quietly wrong variants of the string-bed and ball decks, each one meant to trip one sanity
guard."""

from dataclasses import replace

from ball_deck import DropDeck, generate_drop_deck
from benchmark_parameters import BallMeshLevel, BallParameters, BenchmarkParameters, MeshLevel
from deck import FREE_VIBRATION, Deck, generate_deck


def offset_tension_variant(deck: Deck, shift: float) -> Deck:
    """The deck with every spring curve shifted up by `shift` N, so the curves pass through
    (T₀ + shift, 0) and the strings sit at T₀ + shift instead of T₀."""
    lines = []
    in_curve = False
    for line in deck.text.splitlines():
        if line.startswith("*"):
            in_curve = line.startswith("*SPRING,")
        elif in_curve:
            force, elongation = (float(v) for v in line.split(","))
            line = f"{force + shift:.12e}, {elongation:.12e}"
        lines.append(line)
    return replace(deck, text="\n".join(lines) + "\n")


def over_critical_drop_variant(
    params: BallParameters, level: BallMeshLevel, factor: float
) -> DropDeck:
    """The drop deck with Δt = `factor` × Δt_crit, past the ball's stability limit."""
    return generate_drop_deck(replace(params, safety_factor=factor), level)


def soft_penalty_drop_variant(
    params: BallParameters, level: BallMeshLevel, factor: float
) -> DropDeck:
    """The drop deck with the contact penalty scaled by `factor`."""
    return generate_drop_deck(replace(params, penalty_factor=factor * params.penalty_factor), level)


def over_critical_variant(params: BenchmarkParameters, level: MeshLevel, factor: float) -> Deck:
    """The free-vibration deck with Δt = `factor` × Δt_crit. Δt_crit is within 1.5× of the exact
    stability limit on coarse, so a factor of 1.6 steps past it and the run blows up."""
    return generate_deck(replace(params, safety_factor=factor), level, FREE_VIBRATION)

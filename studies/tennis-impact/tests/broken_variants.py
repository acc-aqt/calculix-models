"""Quietly wrong variants of the string-bed and ball decks, each one meant to trip one sanity
guard."""

from dataclasses import replace

from ball_deck import DropDeck, generate_drop_deck
from benchmark_parameters import (
    BALL,
    IMPACT,
    BallMeshLevel,
    BallParameters,
    BenchmarkParameters,
    MeshLevel,
)
from deck import FREE_VIBRATION, Deck, generate_deck
from impact_deck import ImpactDeck, generate_impact_deck

SHORT_TAIL = 1e-3
"""The tail in s of a broken bed impact run: a short run is cheap, and the ball is well into
the bed by then, so a guard trips before the run ends."""


def over_critical_impact_variant(
    bed_level: MeshLevel, ball_level: BallMeshLevel, factor: float
) -> ImpactDeck:
    """The centre bed impact run, cut short, with Δt = `factor` × Δt_crit."""
    params = replace(IMPACT, safety_factor=factor, tail=SHORT_TAIL)
    return generate_impact_deck(bed_level, ball_level, params=params)


def soft_penalty_impact_variant(
    bed_level: MeshLevel, ball_level: BallMeshLevel, factor: float
) -> ImpactDeck:
    """The centre bed impact run, cut short, with the contact penalty scaled by `factor`."""
    ball = replace(BALL, penalty_factor=factor * BALL.penalty_factor)
    return generate_impact_deck(
        bed_level, ball_level, params=replace(IMPACT, tail=SHORT_TAIL), ball_params=ball
    )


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

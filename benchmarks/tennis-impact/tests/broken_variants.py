"""Quietly wrong variants of the string-bed deck, each one meant to trip one sanity guard."""

from dataclasses import replace

from deck import Deck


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

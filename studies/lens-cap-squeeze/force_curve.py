"""The finger force against squeeze, read from a squeeze run's .dat file.

The same extraction as `force_deflection.py` in lens-cap-design: the squeeze is twice the
pad travel towards the axis after the initial gap has closed, and the finger force is the
pad reference node's reaction, scaled up when the pad stands for only part of a finger (the
quarter model's pad is half a finger).
"""

import re
from pathlib import Path

GAP = 0.05
ROW = re.compile(r"^\s*\d+\s+(\S+)\s+\S+\s+\S+\s*$")


def read_curve(
    dat: Path,
    node_set: str,
    finger_share: float = 1.0,
    direction: float = -1.0,
    gap: float = GAP,
) -> list[tuple[float, float]]:
    """(squeeze in mm, finger force in N) per increment, from the NODE PRINT of U and RF
    for `node_set`, the reference node of a pad pushed along x in `direction` (-1 for the
    pad at +x)."""
    marker = f"for set {node_set.upper()} and time"
    rows: dict[tuple[int, int], dict[str, float]] = {}
    step = increment = 0
    target = ""
    for line in dat.read_text().splitlines():
        header = line.lstrip()
        if header.startswith("S T E P"):
            step = int(header.replace(" ", "").removeprefix("STEP"))
        elif header.startswith("INCREMENT"):
            increment = int(header.split()[1])
        elif header.startswith(("displacements", "forces")):
            target = header.split()[0] if marker in line else ""
        elif target and (match := ROW.match(line)):
            rows.setdefault((step, increment), {})[target] = float(match.group(1))
            target = ""
    curve = []
    for key, row in rows.items():
        if "displacements" not in row or "forces" not in row:
            raise ValueError(f"{dat}: step/increment {key} lacks U or RF of set {node_set}")
        squeeze = 2 * max(direction * row["displacements"] - gap, 0.0)
        curve.append((squeeze, direction * row["forces"] / finger_share))
    return curve

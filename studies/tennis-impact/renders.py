"""cgx renders of the string bed: batch scripts generated here, run headlessly by cgx -b.

cgx does not draw SPRINGA elements from the .inp, so every script reads the .frd, where ccx
writes them as 2-node lines. The .frd has no node sets, so each script rebuilds the clamped ends
and the centre node with `seta`. The views are top views, x to the right and y up, except the
deformed beds, which are tilted to show the out-of-plane displacement.
"""

import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from deck import CENTRE_NODE, CLAMPED_ENDS

SET_CHUNK = 10
"""Node ids per `seta` line: cgx silently cuts a longer line, and only about 26 of 70 clamped
ends showed with all of them on one line."""
MAGNITUDE = 4
"""cgx entity number of the ALL (magnitude) component of a DISP or FORC dataset."""
OUT_OF_PLANE = 3
"""cgx entity number of the z component of a DISP or VELO dataset."""
DEFORMATION_SCALE = 300
"""How many times enlarged the deformed bed is drawn; a 0.1 mm swing then shows as 30 mm."""
TILT = 60
"""Degrees the deformed bed's view is tilted from the top view."""
CGX_TIMEOUT = 60
"""Seconds before an unfinished cgx is killed; cgx -b does not always exit on `quit`."""
HCPY = "hcpy_1.png"
"""The file `hcpy png` writes into cgx's working directory."""
DEFAULT_DISPLAY = ":0"
"""The X display used when DISPLAY is not set, e.g. XQuartz on macOS."""

NodeSets = dict[str, tuple[int, ...]]


class CgxError(RuntimeError):
    """cgx is missing or did not write the image."""


@dataclass(frozen=True)
class Panel:
    """One mesh level's image of a figure."""

    label: str
    """The mesh level's label, the column header."""
    name: str
    """The PNG's file name."""
    script: str
    source: Path
    """The file the script reads; cgx runs in its folder."""
    caption: str
    draw: Callable[[Path], None] | None = None
    """Draws the PNG instead of the script, for a plot that is not a cgx render."""


@dataclass(frozen=True)
class Figure:
    number: int
    title: str
    panels: list[Panel]


def set_commands(name: str, ids: tuple[int, ...], kind: str = "n") -> list[str]:
    """`seta` lines that put the node ("n") or element ("e") ids into set `name`."""
    return [
        f"seta {name} {kind} " + " ".join(map(str, ids[n : n + SET_CHUNK]))
        for n in range(0, len(ids), SET_CHUNK)
    ]


def model_script(frd_name: str, node_sets: NodeSets, displacement: int, reaction: int) -> str:
    """The strings, every node in black so the segments per bay show, the clamped ends in red
    and the centre node in blue."""
    return _script(
        frd_name,
        node_sets,
        ["plot e all", "plus n all k", "plus n CLAMPED r", "plus n CENTRE b"],
    )


def reaction_script(frd_name: str, node_sets: NodeSets, displacement: int, reaction: int) -> str:
    """|RF| of dataset `reaction`, coloured on the clamped ends over the plain strings."""
    return _script(
        frd_name, node_sets, [f"ds {reaction} e {MAGNITUDE}", "plot e all", "plus nv CLAMPED"]
    )


def displacement_script(
    frd_name: str, node_sets: NodeSets, displacement: int, reaction: int
) -> str:
    """|U| of dataset `displacement` as a fringe plot on the strings."""
    return _script(frd_name, node_sets, [f"ds {displacement} e {MAGNITUDE}"])


def velocity_script(frd_name: str, node_sets: NodeSets, velocity: int, peak: int) -> str:
    """The z-velocity of dataset `velocity` as a fringe plot on the strings."""
    return _script(frd_name, node_sets, [f"ds {velocity} e {OUT_OF_PLANE}"])


def peak_script(frd_name: str, node_sets: NodeSets, velocity: int, peak: int) -> str:
    """The bed deformed by dataset `peak`, enlarged and tilted, coloured by its z-displacement."""
    return _script(
        frd_name,
        node_sets,
        [f"ds {peak} e {OUT_OF_PLANE}", "view disp", f"scal d {DEFORMATION_SCALE}", "frame"],
        tilt=TILT,
    )


def hold_script(frd_name: str, node_sets: NodeSets, hold: int) -> str:
    """The bed deformed by dataset `hold` of the quasi-static run, enlarged and tilted, coloured
    by its z-displacement, with the loaded centre node marked."""
    return _script(
        frd_name,
        node_sets,
        [
            f"ds {hold} e {OUT_OF_PLANE}",
            "view disp",
            f"scal d {DEFORMATION_SCALE}",
            "frame",
            "plus n CENTRE r 8",
        ],
        tilt=TILT,
    )


def _script(frd_name: str, node_sets: NodeSets, view: list[str], tilt: int = 0) -> str:
    lines = [
        f"read {frd_name}",
        *set_commands("CLAMPED", node_sets[CLAMPED_ENDS]),
        *set_commands("CENTRE", node_sets[CENTRE_NODE]),
        "rot z",
        *([f"rot u {tilt}"] if tilt else []),
        "frame",
        *view,
        "hcpy png",
        "quit",
    ]
    return "\n".join(lines) + "\n"


def find_cgx() -> Path | None:
    """The cgx executable: $CGX if set, else cgx on PATH. None when it doesn't exist."""
    if override := os.environ.get("CGX"):
        candidate = Path(override)
    elif on_path := shutil.which("cgx"):
        candidate = Path(on_path)
    else:
        return None
    return candidate if candidate.is_file() else None


def render(script: str, frd: Path, png: Path, cgx: Path) -> None:
    """Run `script` with cgx -b next to the .frd and move its image to `png`. Raises CgxError."""
    job_dir = frd.parent
    script_path = job_dir / f"{png.stem}.fbd"
    script_path.write_text(script)
    image = job_dir / HCPY
    image.unlink(missing_ok=True)
    env = {**os.environ, "DISPLAY": os.environ.get("DISPLAY") or DEFAULT_DISPLAY}
    command = [str(cgx), "-b", script_path.name]
    try:
        completed = subprocess.run(
            command, cwd=job_dir, env=env, capture_output=True, text=True,
            timeout=CGX_TIMEOUT, check=False,
        )  # fmt: skip
        output = completed.stdout + completed.stderr
    except subprocess.TimeoutExpired as error:
        output = str(error.stdout or "")
    except OSError as error:
        raise CgxError(f"could not run {cgx}: {error}") from error
    if not image.is_file():
        tail = "\n".join(output.splitlines()[-10:])
        raise CgxError(
            f"cgx wrote no image for {script_path} (is an X display at {env['DISPLAY']} "
            f"running?):\n{tail}"
        )
    png.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(image, png)

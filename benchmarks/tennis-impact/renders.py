"""cgx renders of the string bed: batch scripts generated here, run headlessly by cgx -b.

cgx does not draw SPRINGA elements from the .inp, so every script reads the .frd, where ccx
writes them as 2-node lines. The .frd has no node sets, so each script rebuilds the clamped ends
and the centre node with `seta`. All views are top views, x to the right and y up.
"""

import os
import shutil
import subprocess
from pathlib import Path

from deck import CENTRE_NODE, CLAMPED_ENDS

SET_CHUNK = 10
"""Node ids per `seta` line: cgx silently cuts a longer line, and only about 26 of 70 clamped
ends showed with all of them on one line."""
MAGNITUDE = 4
"""cgx entity number of the ALL (magnitude) component of a DISP or FORC dataset."""
CGX_TIMEOUT = 60
"""Seconds before an unfinished cgx is killed; cgx -b does not always exit on `quit`."""
HCPY = "hcpy_1.png"
"""The file `hcpy png` writes into cgx's working directory."""
DEFAULT_DISPLAY = ":0"
"""The X display used when DISPLAY is not set, e.g. XQuartz on macOS."""

NodeSets = dict[str, tuple[int, ...]]


class CgxError(RuntimeError):
    """cgx is missing or did not write the image."""


def set_commands(name: str, ids: tuple[int, ...]) -> list[str]:
    return [
        f"seta {name} n " + " ".join(map(str, ids[n : n + SET_CHUNK]))
        for n in range(0, len(ids), SET_CHUNK)
    ]


def model_script(frd_name: str, node_sets: NodeSets, displacement: int, reaction: int) -> str:
    """The strings, the clamped ends in red and the centre node in blue."""
    return _script(frd_name, node_sets, ["plot e all", "plus n CLAMPED r", "plus n CENTRE b"])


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


def _script(frd_name: str, node_sets: NodeSets, view: list[str]) -> str:
    lines = [
        f"read {frd_name}",
        *set_commands("CLAMPED", node_sets[CLAMPED_ENDS]),
        *set_commands("CENTRE", node_sets[CENTRE_NODE]),
        "rot z",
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

"""Render the study's animated GIFs with cgx from the solver output benchmark.py left.

Stage 1, the default, animates the string bed's free vibration; stage 2 animates the ball's
squeeze and drop runs; stage 3 the centre impact of the ball on the medium bed. Each GIF comes
from one cgx batch script that sets the view once and then writes one PNG per .frd dataset
with `hcpy png`; ImageMagick joins the PNGs. The reports embed the GIFs under "Animations",
with the captions given here. Exit codes: 0 GIFs written, 1 the results of a run are missing,
2 cgx or ImageMagick missing or failed.
"""

import argparse
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from ball_deck import DROP, SQUEEZE, generate_drop_deck
from ball_figures import DROP_STRESS_TOP, SQUEEZE_STRESS_TOP
from ball_renders import VON_MISES
from benchmark_parameters import (
    BALL,
    BALL_MESH_LEVELS,
    IMPACT,
    IMPACT_BALL_LEVEL,
    IMPACT_BED_LEVELS,
    MESH_LEVELS,
    STRING_BED,
)
from deck import FREE_VIBRATION
from frd import read_frd_datasets
from impact_deck import ImpactDeck, generate_impact_deck
from impact_renders import DEFLECTION_BOTTOM, IMPACT_TILT, impact_view
from impact_runner import impact_job_dir
from renders import (
    CGX_TIMEOUT,
    DEFAULT_DISPLAY,
    DEFORMATION_SCALE,
    OUT_OF_PLANE,
    TILT,
    CgxError,
    find_cgx,
)
from runner import result_files

HERE = Path(__file__).resolve().parent
MAX_FRAMES = 60
"""The most frames a GIF gets; longer runs show every n-th dataset."""
FRAME_DELAY = 8
"""Hundredths of a second each frame shows."""
BED_WINDOW = 2.6e-3
"""Seconds of the free-vibration run the string bed GIF shows: two periods of its 777 Hz
fundamental."""
BALL_TILT = 10
"""Degrees the ball GIFs look down from the side, so the plate's top face shows."""
BALL_ZOOM = 0.75
"""How far the ball GIFs zoom out from the first frame, so the rebounding ball stays in view."""
IMPACT_WINDOW = 4.5e-3
"""Seconds of the centre impact run its GIF shows: the 3.8 ms contact and the ball's first
20 mm of flight back."""
SECONDS_PER_FRAME = 2
"""Seconds cgx gets per frame on top of CGX_TIMEOUT before it is killed."""


@dataclass(frozen=True)
class Animation:
    name: str
    """The GIF's file name in figures/."""
    title: str
    caption: str


BED = Animation(
    "anim1-string-bed-free-vibration.gif",
    "String bed, free vibration",
    "The medium 2/bay string bed in the free-vibration run over its first two periods "
    f"({BED_WINDOW * 1e3:g} ms), seen tilted {TILT}° from the top view. The bed starts flat "
    "with a z-velocity shaped like its fundamental mode and swings out to "
    f"{STRING_BED.vibration_amplitude:g} mm; the deflection is drawn {DEFORMATION_SCALE}× "
    "enlarged and coloured by the z-displacement in mm on a fixed scale from "
    f"−{STRING_BED.vibration_amplitude:g} to +{STRING_BED.vibration_amplitude:g} mm. The "
    "clamped ends at the head ellipse stay put.",
)
SQUEEZE_ANIMATION = Animation(
    "anim2-ball-squeeze.gif",
    "Ball, squeeze run",
    "The coarse ball in the squeeze run: the pushing plate above it moves down at a constant "
    "speed and squashes it against the fixed plate below. The ball is drawn at true scale "
    "and coloured by its von Mises stress in MPa on a fixed scale from 0 to "
    f"{SQUEEZE_STRESS_TOP:g} MPa, seen from −y and {BALL_TILT}° from above.",
)
DROP_ANIMATION = Animation(
    "anim3-ball-drop.gif",
    "Ball, drop run",
    "The coarse ball in the drop run: it starts "
    f"{generate_drop_deck(BALL, BALL_MESH_LEVELS[0]).gap:g} mm above the fixed plate at "
    f"{BALL.drop_speed / 1e3:g} m/s, hits it, squashes and bounces back off. The ball is "
    "drawn at true scale and coloured by its von Mises stress in MPa on a fixed scale from 0 "
    f"to {DROP_STRESS_TOP:g} MPa, seen from −y and {BALL_TILT}° from above.",
)
IMPACT_ANIMATION = Animation(
    "anim4-centre-impact.gif",
    "Ball on the string bed, centre impact",
    f"The {IMPACT_BALL_LEVEL.label} ball hitting the {IMPACT_BED_LEVELS[0].label} string bed "
    f"at its centre crossing at {IMPACT.speed / 1e3:g} m/s, the frame clamped, over the first "
    f"{IMPACT_WINDOW * 1e3:g} ms: the bed gives and the ball squashes, then both spring back "
    "and the ball leaves. Seen from −y and "
    f"{IMPACT_TILT}° from above: the half of the bed and of the ball behind the plane through "
    "the crossing, at true scale. The strings are coloured by their z-displacement in mm on "
    f"a fixed scale from −{-DEFLECTION_BOTTOM:g} to 0 mm; the ball is drawn plain.",
)
ANIMATIONS = {1: (BED,), 2: (SQUEEZE_ANIMATION, DROP_ANIMATION), 3: (IMPACT_ANIMATION,)}


def animation_section(stage: int) -> list[str]:
    """The reports' "Animations" section for `stage`, embedding its GIFs."""
    lines = ["## Animations", "", "Generated with cgx by `python animations.py"]
    lines[-1] += "`." if stage == 1 else f" --stage {stage}`."
    lines.append("")
    for animation in ANIMATIONS[stage]:
        lines += [
            f"![{animation.title}](figures/{animation.name})",
            "",
            f"**{animation.title}.** {animation.caption}",
            "",
        ]
    return lines


def frame_numbers(names: list[str], times: list[float], name: str, end: float) -> list[int]:
    """The cgx `ds` numbers of the datasets called `name` up to time `end`, at most MAX_FRAMES
    of them, evenly spread."""
    numbers = [
        n
        for n, (d, t) in enumerate(zip(names, times, strict=True), start=1)
        if d == name and t <= end
    ]
    step = -(-len(numbers) // MAX_FRAMES)
    return numbers[::step]


def bed_script(frd_name: str, frames: list[int], amplitude: float) -> str:
    view = [
        "rot z",
        f"rot u {TILT}",
        f"ds {frames[0]} e {OUT_OF_PLANE}",
        "view disp",
        f"scal d {DEFORMATION_SCALE}",
        "frame",
    ]
    return _script(f"read {frd_name}", view, frames, OUT_OF_PLANE, -amplitude, amplitude)


def ball_script(frd_name: str, frames: list[int], top: float) -> str:
    """Unlike the figures, the plates stay in view, so the ball is seen against them."""
    view = [
        "rot y",
        f"rot u {BALL_TILT}",
        f"ds {frames[0]} e {VON_MISES}",
        "view disp",
        "scal d 1",
        "frame",
        f"zoom {BALL_ZOOM:g}",
    ]
    return _script(f"read {frd_name}", view, frames, VON_MISES, 0.0, top)


def impact_animation_script(frd_name: str, deck: ImpactDeck, frames: list[int]) -> str:
    view = impact_view(deck, frames[0])
    return _script(f"read {frd_name}", view, frames, OUT_OF_PLANE, DEFLECTION_BOTTOM, 0.0)


def _script(
    read: str, view: list[str], frames: list[int], entity: int, low: float, high: float
) -> str:
    """cgx resets the colour scale with every `ds`, so each frame sets it again."""
    lines = [read, *view]
    for number in frames:
        lines += [f"ds {number} e {entity}", f"min {low:g}", f"max {high:g}", "hcpy png"]
    lines.append("quit")
    return "\n".join(lines) + "\n"


def render_gif(script: str, frd: Path, count: int, gif: Path, cgx: Path, magick: Path) -> None:
    """Run `script`, which writes `count` PNGs, with cgx -b next to the .frd and join them into
    `gif`. Raises CgxError."""
    job_dir = frd.parent
    script_path = job_dir / f"{gif.stem}.fbd"
    script_path.write_text(script)
    pngs = [job_dir / f"hcpy_{n}.png" for n in range(1, count + 1)]
    for png in pngs:
        png.unlink(missing_ok=True)
    env = {**os.environ, "DISPLAY": os.environ.get("DISPLAY") or DEFAULT_DISPLAY}
    try:
        subprocess.run(
            [str(cgx), "-b", script_path.name], cwd=job_dir, env=env, capture_output=True,
            timeout=CGX_TIMEOUT + SECONDS_PER_FRAME * count, check=False,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        pass
    except OSError as error:
        raise CgxError(f"could not run {cgx}: {error}") from error
    missing = [png.name for png in pngs if not png.is_file()]
    if missing:
        raise CgxError(
            f"cgx wrote {count - len(missing)} of {count} frames for {script_path} (is an X "
            f"display at {env['DISPLAY']} running?)"
        )
    gif.parent.mkdir(parents=True, exist_ok=True)
    command = [str(magick), "-delay", str(FRAME_DELAY), "-loop", "0", *map(str, pngs)]
    command += ["-layers", "Optimize", str(gif)]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise CgxError(f"ImageMagick could not write {gif}:\n{completed.stderr}")
    for png in pngs:
        png.unlink()


def _datasets(frd: Path) -> tuple[list[str], list[float]]:
    datasets = read_frd_datasets(frd)
    return [d.name for d in datasets], [d.time for d in datasets]


def _jobs(stage: int, work_dir: Path) -> list[tuple[Animation, Path, str, int]]:
    """Each GIF of `stage` with the .frd it reads, its cgx script and its frame count."""
    if stage == 3:
        frd = _impact_frd(work_dir)
        frames = frame_numbers(*_datasets(frd), "DISP", IMPACT_WINDOW)
        deck = generate_impact_deck(IMPACT_BED_LEVELS[0], IMPACT_BALL_LEVEL)
        return [(IMPACT_ANIMATION, frd, impact_animation_script(frd.name, deck, frames),
                 len(frames))]  # fmt: skip
    if stage == 1:
        frd, _ = result_files(MESH_LEVELS[1], work_dir, FREE_VIBRATION)
        frames = frame_numbers(*_datasets(frd), "DISP", BED_WINDOW)
        amplitude = STRING_BED.vibration_amplitude
        return [(BED, frd, bed_script(frd.name, frames, amplitude), len(frames))]
    level = BALL_MESH_LEVELS[0]
    jobs = []
    for animation, run, top in (
        (SQUEEZE_ANIMATION, SQUEEZE, SQUEEZE_STRESS_TOP),
        (DROP_ANIMATION, DROP, DROP_STRESS_TOP),
    ):
        frd, _ = result_files(level, work_dir, run)
        frames = frame_numbers(*_datasets(frd), "STRESS", float("inf"))
        jobs.append((animation, frd, ball_script(frd.name, frames, top), len(frames)))
    return jobs


def _impact_frd(work_dir: Path) -> Path:
    return impact_job_dir(work_dir, IMPACT_BED_LEVELS[0]) / "impact.frd"


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    frds = [result_files(MESH_LEVELS[1], args.work_dir, FREE_VIBRATION)[0]]
    if args.stage == 2:
        frds = [result_files(BALL_MESH_LEVELS[0], args.work_dir, r)[0] for r in (SQUEEZE, DROP)]
    if args.stage == 3:
        frds = [_impact_frd(args.work_dir)]
    missing = [frd for frd in frds if not frd.is_file()]
    if missing:
        listed = "\n".join(f"  {frd}" for frd in missing)
        print(f"Missing solver output:\n{listed}\nRun benchmark.py first.", file=sys.stderr)
        return 1
    cgx = find_cgx()
    magick = shutil.which("magick")
    if cgx is None or magick is None:
        print("cgx or ImageMagick's magick not found; no GIFs written", file=sys.stderr)
        return 2
    try:
        for animation, frd, script, count in _jobs(args.stage, args.work_dir):
            print(f"Rendering {animation.name} ({count} frames) ...", flush=True)
            gif = args.output_dir / "figures" / animation.name
            render_gif(script, frd, count, gif, cgx, Path(magick))
    except CgxError as error:
        print(f"{error}\nStopped.", file=sys.stderr)
        return 2
    print(f"GIFs written to {args.output_dir / 'figures'}")
    return 0


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", type=int, choices=sorted(ANIMATIONS), default=1)
    parser.add_argument("--work-dir", type=Path, default=HERE / "work")
    parser.add_argument("--output-dir", type=Path, default=HERE)
    return parser.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())

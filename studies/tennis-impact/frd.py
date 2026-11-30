"""Minimal reader for the nodal result datasets of an ASCII CalculiX .frd file, in file order.

An explicit step writes one DISP and one FORC dataset per output frame. cgx numbers the datasets
from 1 in file order, so a dataset's position here is its cgx `ds` number.

The format is fixed-width: a data record is ' -1', a 10-character node id, then 12-character
values. Negative values run into their neighbours, so the lines can't be split on whitespace.
"""

from dataclasses import dataclass
from pathlib import Path

_ID = slice(3, 13)
_FIELD_START = 13
_FIELD_WIDTH = 12
_TIME_HEADER = "  100C"
_STEP_HEADER = "    1PSTEP"


@dataclass(frozen=True)
class Dataset:
    name: str
    """The block name, e.g. "DISP" or "FORC"."""
    time: float
    values: dict[int, tuple[float, ...]]
    """Node id to the dataset's components, e.g. (u_x, u_y, u_z)."""


def read_frd_datasets(path: Path) -> list[Dataset]:
    datasets: list[Dataset] = []
    time = 0.0
    values: dict[int, tuple[float, ...]] | None = None
    with path.open() as f:
        for line in f:
            if line.startswith(_TIME_HEADER):
                time = float(line.split()[2])
            elif line.startswith(" -4"):
                values = {}
                datasets.append(Dataset(line.split()[1], time, values))
            elif line.startswith(" -1") and values is not None:
                values[int(line[_ID])] = _values(line)
            elif line.startswith(" -3"):
                values = None
    return datasets


def last_increment(path: Path) -> int | None:
    """The increment at which ccx wrote the .frd's last frame, from the frame's 1PSTEP record;
    None when it has no frame. ccx writes a frame at the step's last increment whatever the
    output frequency, so this is how many increments a one-step run took."""
    increment = None
    with path.open() as f:
        for line in f:
            if line.startswith(_STEP_HEADER):
                increment = int(line.split()[2])
    return increment


def first_dataset(datasets: list[Dataset], name: str) -> int:
    """The cgx `ds` number (1-based, in file order) of the first dataset called `name`."""
    return _numbers(datasets, name)[0]


def last_dataset(datasets: list[Dataset], name: str) -> int:
    """The cgx `ds` number (1-based, in file order) of the last dataset called `name`."""
    return _numbers(datasets, name)[-1]


def _numbers(datasets: list[Dataset], name: str) -> list[int]:
    numbers = [n for n, dataset in enumerate(datasets, start=1) if dataset.name == name]
    if not numbers:
        raise ValueError(f"the .frd has no {name} dataset")
    return numbers


def _values(line: str) -> tuple[float, ...]:
    text = line.rstrip("\n")
    return tuple(
        float(text[start : start + _FIELD_WIDTH])
        for start in range(_FIELD_START, len(text), _FIELD_WIDTH)
    )

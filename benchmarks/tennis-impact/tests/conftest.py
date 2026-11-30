from dataclasses import dataclass
from pathlib import Path

import pytest

from benchmark_parameters import MESH_LEVELS, STRING_BED
from runner import LevelResult, find_ccx, run_level


@dataclass(frozen=True)
class AllLevels:
    work_dir: Path
    """Where the runs of every mesh level left their solver output."""
    results: tuple[LevelResult, ...]
    """Coarse, medium and fine, in that order."""


@pytest.fixture(scope="session")
def all_levels(tmp_path_factory) -> AllLevels:
    """The real coarse, medium and fine runs, solved once per session: several minutes."""
    ccx = find_ccx()
    if ccx is None:
        pytest.skip("ccx not found: set CCX or run inside the calculix-bench environment")
    work_dir = tmp_path_factory.mktemp("all-levels")
    results = tuple(run_level(level, STRING_BED, work_dir, ccx) for level in MESH_LEVELS)
    return AllLevels(work_dir, results)

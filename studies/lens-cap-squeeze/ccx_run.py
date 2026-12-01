"""Solve a committed squeeze deck with ccx, for the tests that re-solve when ccx is there."""

import os
import re
import shutil
import subprocess
from pathlib import Path


def find_ccx() -> Path | None:
    """$CCX if set, else ccx on PATH; None when there is no such executable."""
    found = shutil.which(os.environ.get("CCX") or "ccx")
    return Path(found) if found else None


def solve(deck: Path, work: Path, ccx: Path) -> Path:
    """Solve a copy of `deck` and its includes in `work`; return its .dat."""
    includes = re.findall(r"^\*INCLUDE, INPUT=(\S+)", deck.read_text(), re.MULTILINE)
    for name in [deck.name, *includes]:
        shutil.copy(deck.parent / name, work / name)
    env = {**os.environ, "OMP_NUM_THREADS": "4"}
    completed = subprocess.run(
        [str(ccx), "-i", deck.stem], cwd=work, env=env, capture_output=True, text=True
    )
    assert completed.returncode == 0, completed.stdout[-2000:]
    return work / f"{deck.stem}.dat"

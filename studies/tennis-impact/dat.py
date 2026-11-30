"""Minimal reader for the printed tables in a CalculiX .dat file, kept as histories over time.

An explicit step prints a table every FREQUENCY increments, each headed like
" forces (fx,fy,fz) for set CLAMPED and time  0.8012134E-04" and followed by `node v1 v2 v3` rows.
A TOTALS=ONLY table, such as " total internal energy for set BALL and time ...", has a single
row of values without a node, and a *CONTACT PRINT table is headed "... for all contact elements
and time ..." with a row per slave node in contact.
"""

import re
from pathlib import Path

_HEADER = re.compile(
    r"^ (\w[\w ]*?) (?:\([^)]*\) )?for (?:set (\S+)|(all contact elements)) and time\s+(\S+)"
)
_EXPONENT_WITHOUT_E = re.compile(r"(?<=\d)([+-]\d{3})$")
"""Fortran's E12.6 drops the E of a three-digit exponent: ccx prints -1.214305E-112 as
-1.214305-112."""

TOTAL = 0
"""The key of a TOTALS=ONLY table's single row, which belongs to no node."""
CONTACT_ELEMENTS = "all contact elements"
"""The set name of a *CONTACT PRINT table."""

NodalValues = dict[int, tuple[float, ...]]
History = list[tuple[float, NodalValues]]
"""(time in s, values per node) for each printed table, in time order."""


def read_printed_histories(path: Path) -> dict[tuple[str, str], History]:
    """Every printed table, keyed by (quantity, node set), e.g. ("forces", "CLAMPED") or
    ("total internal energy", "BALL"). Node set names are upper case as ccx prints them."""
    histories: dict[tuple[str, str], History] = {}
    table: NodalValues | None = None
    total = False
    with path.open() as f:
        for line in f:
            if header := _HEADER.search(line):
                quantity, name, contact, time = header.groups()
                table = {}
                total = quantity.startswith("total ")
                histories.setdefault((quantity, name or contact), []).append((float(time), table))
            elif table is not None:
                fields = line.split()
                if not fields:
                    continue
                if total and TOTAL not in table:
                    table[TOTAL] = tuple(_number(v) for v in fields)
                elif fields[0].isdigit():
                    table[int(fields[0])] = tuple(_number(v) for v in fields[1:])
                else:
                    table = None
    return histories


def _number(text: str) -> float:
    return float(_EXPONENT_WITHOUT_E.sub(r"E\1", text))

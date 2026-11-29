"""CalculiX input deck for the stage-1 string bed: SPRINGA chains with built-in pre-tension,
lumped MASS elements, clamped ends and an explicit rest run.

Axes: the bed lies in the z = 0 plane with the head centre at the origin; main strings run
along x (the head's long axis) and cross strings along y. Main and cross strings share a node
at every crossing. Each string ends where its line meets the head ellipse, and those end nodes
are clamped. Each bay is split into the mesh level's number of segments.
"""

import math
from dataclasses import dataclass

from benchmark_parameters import BenchmarkParameters, Ellipse, MeshLevel

CLAMPED_ENDS = "CLAMPED"
CENTRE_NODE = "CENTRE"
"""The crossing nearest the head centre."""
CROSSINGS = "CROSSING"
STRING_NODES = "NALL"
SPRINGS = "SPRINGS"

Point = tuple[float, float, float]

_NUMBER = ".12e"
"""Float format in the deck: ccx reads at most 20 characters per number and silently cuts a
longer one, so repr's 1.381402374805496e-06 would become 1.381402374805496e-0."""


@dataclass(frozen=True)
class Deck:
    text: str
    nodes: dict[int, Point]
    strings: tuple[tuple[int, ...], ...]
    """Node ids along each string, end to end: the main strings first, then the cross strings."""
    segments: tuple[tuple[int, int], ...]
    """The node pair of each SPRINGA element; element ids count from 1."""
    nodal_masses: dict[int, float]
    """The MASS element value at each string node, in t."""
    node_sets: dict[str, tuple[int, ...]]
    time_increment: float
    """Δt in s, the safety factor times the critical time increment."""
    critical_time_increment: float
    """Δt_crit = min √(m/k) over the segments in s, see critical_time_increment()."""
    step_time: float
    """Length of the rest run in s."""

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def element_count(self) -> int:
        """SPRINGA and MASS elements."""
        return len(self.segments) + len(self.nodal_masses)


def generate_deck(params: BenchmarkParameters, level: MeshLevel) -> Deck:
    if level.segments_per_bay < 1:
        raise ValueError(f"segments_per_bay must be at least 1, got {level.segments_per_bay}")
    net = _Net(params, level)
    clamped = tuple(n for string in net.strings for n in (string[0], string[-1]))
    lengths = [_distance(net.nodes[a], net.nodes[b]) for a, b in net.segments]
    masses = _nodal_masses(net, lengths, params.mass_per_length)
    critical = critical_time_increment(net.segments, lengths, masses, set(clamped), params)
    time_increment = params.safety_factor * critical
    step_time = params.rest_periods * single_string_period(params)
    node_sets = {
        STRING_NODES: tuple(net.nodes),
        CLAMPED_ENDS: clamped,
        CROSSINGS: tuple(net.crossings.values()),
        CENTRE_NODE: (_nearest_to_centre(net),),
    }
    text = _deck_text(net, lengths, masses, node_sets, params, time_increment, step_time)
    return Deck(
        text=text,
        nodes=net.nodes,
        strings=tuple(tuple(s) for s in net.strings),
        segments=tuple(net.segments),
        nodal_masses=masses,
        node_sets=node_sets,
        time_increment=time_increment,
        critical_time_increment=critical,
        step_time=step_time,
    )


def critical_time_increment(
    segments, lengths, masses: dict[int, float], clamped: set[int], params: BenchmarkParameters
) -> float:
    """min over segments of √(m/k), with k = EA/L_e and m the smaller mass of the segment's
    free end nodes. A clamped node does not move, so its mass does not count."""
    return min(
        math.sqrt(
            min(masses[n] for n in pair if n not in clamped) * length / params.axial_stiffness
        )
        for pair, length in zip(segments, lengths, strict=True)
    )


def single_string_period(params: BenchmarkParameters) -> float:
    """1/f₁ of the longest main string on its own, f₁ = (1/2L)·√(T₀/μ)."""
    longest = 2 * max(
        _half_chord(params.head.semi_axis_x, params.head.semi_axis_y, y)
        for y in _positions(params.strings.main_count, params.head.semi_axis_y)
    )
    return 2 * longest / math.sqrt(params.pre_tension / params.mass_per_length)


class _Net:
    def __init__(self, params: BenchmarkParameters, level: MeshLevel):
        head = params.head
        self.nodes: dict[int, Point] = {}
        self.crossings: dict[tuple[int, int], int] = {}
        self.strings: list[list[int]] = []
        self.segments: list[tuple[int, int]] = []
        xs = _positions(params.strings.cross_count, head.semi_axis_x)
        ys = _positions(params.strings.main_count, head.semi_axis_y)
        for j, y in enumerate(ys):
            stations = [(i, x) for i, x in enumerate(xs) if _inside(head, x, y)]
            end = _half_chord(head.semi_axis_x, head.semi_axis_y, y)
            self._add_string(
                [(-end, y)] + [(x, y) for _, x in stations] + [(end, y)],
                [(i, j) for i, _ in stations],
                level.segments_per_bay,
            )
        for i, x in enumerate(xs):
            stations = [(j, y) for j, y in enumerate(ys) if _inside(head, x, y)]
            end = _half_chord(head.semi_axis_y, head.semi_axis_x, x)
            self._add_string(
                [(x, -end)] + [(x, y) for _, y in stations] + [(x, end)],
                [(i, j) for j, _ in stations],
                level.segments_per_bay,
            )

    def _add_string(self, stations, crossing_keys, segments_per_bay: int) -> None:
        """A string through `stations`: its two clamped ends with the crossings in between,
        whose lattice keys (cross index, main index) are `crossing_keys`."""
        station_ids = [self._new_node(stations[0])]
        for key, point in zip(crossing_keys, stations[1:-1], strict=True):
            if key not in self.crossings:
                self.crossings[key] = self._new_node(point)
            station_ids.append(self.crossings[key])
        station_ids.append(self._new_node(stations[-1]))
        string = [station_ids[0]]
        for start, end, end_id in zip(stations, stations[1:], station_ids[1:], strict=False):
            for s in range(1, segments_per_bay):
                t = s / segments_per_bay
                string.append(
                    self._new_node(
                        (start[0] + t * (end[0] - start[0]), start[1] + t * (end[1] - start[1]))
                    )
                )
            string.append(end_id)
        self.strings.append(string)
        self.segments += list(zip(string, string[1:], strict=False))

    def _new_node(self, point: tuple[float, float]) -> int:
        nid = len(self.nodes) + 1
        self.nodes[nid] = (_snap(point[0]), _snap(point[1]), 0.0)
        return nid


def _positions(count: int, semi_axis: float) -> list[float]:
    """`count` evenly spaced positions across (−semi_axis, semi_axis), the gap to each end equal
    to the gap between neighbours."""
    return [_snap(semi_axis * (2 * (n + 1) / (count + 1) - 1)) for n in range(count)]


def _inside(head: Ellipse, x: float, y: float) -> bool:
    return (x / head.semi_axis_x) ** 2 + (y / head.semi_axis_y) ** 2 < 1


def _half_chord(along: float, across: float, offset: float) -> float:
    """Half the length of the ellipse chord parallel to the `along` semi-axis at `offset`."""
    return along * math.sqrt(1 - (offset / across) ** 2)


def _nodal_masses(net: _Net, lengths: list[float], mass_per_length: float) -> dict[int, float]:
    """Half of μ·L_e of every segment at each of its two end nodes."""
    masses = dict.fromkeys(net.nodes, 0.0)
    for (a, b), length in zip(net.segments, lengths, strict=True):
        masses[a] += mass_per_length * length / 2
        masses[b] += mass_per_length * length / 2
    return masses


def _nearest_to_centre(net: _Net) -> int:
    """The crossing nearest the origin; of equally near ones, the lowest node id."""
    return min(
        net.crossings.values(),
        key=lambda n: (round(math.hypot(*net.nodes[n][:2]), 9), n),
    )


def _deck_text(net, lengths, masses, node_sets, params, time_increment, step_time) -> str:
    lines = ["*HEADING", "Tennis impact stage 1, string bed rest run", "*NODE"]
    lines += [
        f"{nid}, {x:{_NUMBER}}, {y:{_NUMBER}}, {z:{_NUMBER}}"
        for nid, (x, y, z) in net.nodes.items()
    ]
    spring_groups = _groups(range(1, len(net.segments) + 1), lengths)
    for g, eids in enumerate(spring_groups.values(), start=1):
        lines.append(f"*ELEMENT, TYPE=SPRINGA, ELSET=S{g}")
        lines += [f"{eid}, {a}, {b}" for eid in eids for a, b in [net.segments[eid - 1]]]
    first_mass = len(net.segments) + 1
    mass_ids = dict(zip(net.nodes, range(first_mass, first_mass + len(net.nodes)), strict=True))
    mass_groups = _groups(net.nodes, [masses[n] for n in net.nodes])
    for g, (_, nids) in enumerate(mass_groups.items(), start=1):
        lines.append(f"*ELEMENT, TYPE=MASS, ELSET=M{g}")
        lines += [f"{mass_ids[n]}, {n}" for n in nids]
    for name, ids in node_sets.items():
        lines.append(f"*NSET, NSET={name}")
        lines += _wrap(ids)
    t0 = params.pre_tension
    for g, (length, _) in enumerate(spring_groups.items(), start=1):
        k = params.axial_stiffness / length
        lines += [
            f"*SPRING, ELSET=S{g}, NONLINEAR",
            f"{t0 - k * length:{_NUMBER}}, {-length:{_NUMBER}}",
            f"{t0:{_NUMBER}}, 0.0",
            f"{t0 + k * length:{_NUMBER}}, {length:{_NUMBER}}",
        ]
    for g, (_, nids) in enumerate(mass_groups.items(), start=1):
        lines += [f"*MASS, ELSET=M{g}", f"{masses[nids[0]]:{_NUMBER}}"]
    increments = math.ceil(step_time / time_increment)
    frequency = max(1, increments // OUTPUT_FRAMES)
    lines += [
        "*BOUNDARY",
        f"{CLAMPED_ENDS}, 1, 3",
        f"*STEP, NLGEOM, INC={increments + 100}",
        "*DYNAMIC, EXPLICIT, DIRECT",
        f"{time_increment:{_NUMBER}}, {step_time:{_NUMBER}}",
        f"*NODE FILE, FREQUENCY={frequency}",
        "U, RF",
        f"*NODE PRINT, NSET={CLAMPED_ENDS}, FREQUENCY={frequency}",
        "RF",
        "*END STEP",
    ]
    return "\n".join(lines) + "\n"


OUTPUT_FRAMES = 60
"""About how many times the rest run writes U and RF to the .frd and prints the clamped-end
reactions to the .dat. ccx 2.24 keeps one output frequency for both: the last FREQUENCY given
on a *NODE FILE or *NODE PRINT card sets it for the other too."""


def _groups(ids, values, digits: int = 9) -> dict[float, list[int]]:
    """The ids grouped by their value rounded to `digits` significant digits, in first-seen
    order, keyed by the first member's value."""
    groups: dict[str, list[int]] = {}
    keys: dict[str, float] = {}
    for i, value in zip(ids, values, strict=True):
        key = f"{value:.{digits}e}"
        groups.setdefault(key, []).append(i)
        keys.setdefault(key, value)
    return {keys[k]: members for k, members in groups.items()}


def _distance(p: Point, q: Point) -> float:
    return math.dist(p, q)


def _snap(value: float) -> float:
    return 0.0 if abs(value) < 1e-9 else value


def _wrap(ids: tuple[int, ...], per_line: int = 16) -> list[str]:
    return [", ".join(map(str, ids[n : n + per_line])) for n in range(0, len(ids), per_line)]

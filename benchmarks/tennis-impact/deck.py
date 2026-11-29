"""CalculiX input deck for the stage-1 string bed: SPRINGA chains with built-in pre-tension,
lumped MASS elements, clamped ends and one explicit run: the rest run, the quasi-static run or
the free-vibration run.

Axes: the bed lies in the z = 0 plane with the head centre at the origin; main strings run
along x (the head's long axis) and cross strings along y. Main and cross strings share a node
at every crossing. Each string ends where its line meets the head ellipse, and those end nodes
are clamped. Each bay is split into the mesh level's number of segments.
"""

import math
from dataclasses import dataclass

from benchmark_parameters import BenchmarkParameters, Ellipse, MeshLevel
from reference import Mode, fundamental_mode

CLAMPED_ENDS = "CLAMPED"
CENTRE_NODE = "CENTRE"
"""The crossing nearest the head centre."""
CROSSINGS = "CROSSING"
STRING_NODES = "NALL"
SPRINGS = "SPRINGS"

REST = "rest"
"""No load: the clamped-end tensions must stay at T₀."""
FREE_VIBRATION = "free"
"""The bed starts with a z-velocity shaped like the reference fundamental mode."""
QUASI_STATIC = "quasi-static"
"""A +z centre load is ramped up slowly, then held: the centre stiffness."""
RUNS = (REST, QUASI_STATIC, FREE_VIBRATION)
RAMP = "RAMP"
"""The *AMPLITUDE of the quasi-static centre load."""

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
    """Δt_crit in s, the per-node bound of critical_time_increment()."""
    run: str
    """REST, QUASI_STATIC or FREE_VIBRATION, also the ccx job name."""
    fundamental: Mode
    """The tension-net reference's fundamental mode at this discretisation."""
    initial_velocities: dict[int, float]
    """The initial z-velocity in mm/s at each free node; empty for the rest run."""
    step_time: float
    """Length of the run in s."""
    output_interval: float
    """Time in s between the printed (and .frd) results."""
    centre_load: float = 0.0
    """F in N at the centre node in +z; 0 except in the quasi-static run."""
    ramp_time: float = 0.0
    """Time in s over which F ramps linearly from 0 to its full value; then it is held."""

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def element_count(self) -> int:
        """SPRINGA and MASS elements."""
        return len(self.segments) + len(self.nodal_masses)


def generate_deck(params: BenchmarkParameters, level: MeshLevel, run: str = REST) -> Deck:
    if level.segments_per_bay < 1:
        raise ValueError(f"segments_per_bay must be at least 1, got {level.segments_per_bay}")
    if run not in RUNS:
        raise ValueError(f"run must be one of {RUNS}, got {run!r}")
    net = _Net(params, level)
    clamped = tuple(n for string in net.strings for n in (string[0], string[-1]))
    lengths = [_distance(net.nodes[a], net.nodes[b]) for a, b in net.segments]
    masses = _nodal_masses(net, lengths, params.mass_per_length)
    critical = critical_time_increment(net.segments, lengths, masses, set(clamped), params)
    time_increment = params.safety_factor * critical
    fundamental = fundamental_mode(
        net.nodes, net.segments, masses, set(clamped), params.pre_tension
    )
    period = 1 / fundamental.frequency
    velocities, load, ramp_time = {}, 0.0, 0.0
    sampled = max(1, math.floor(period / (params.samples_per_period * time_increment)))
    if run == REST:
        step_time = params.rest_periods * period
        frequency = max(1, math.ceil(step_time / time_increment) // OUTPUT_FRAMES)
    elif run == QUASI_STATIC:
        ramp_time = params.ramp_periods * period
        step_time = ramp_time + params.hold_periods * period
        frequency = sampled
        load = params.centre_load
    else:
        step_time = params.free_vibration_periods * period
        frequency = sampled
        peak = 2 * math.pi * fundamental.frequency * params.vibration_amplitude
        velocities = {n: peak * fundamental.shape[n] for n in net.nodes if n not in clamped}
    node_sets = {
        STRING_NODES: tuple(net.nodes),
        CLAMPED_ENDS: clamped,
        CROSSINGS: tuple(net.crossings.values()),
        CENTRE_NODE: (_nearest_to_centre(net),),
    }
    text = _deck_text(
        net, lengths, masses, node_sets, params, run, velocities, time_increment, step_time,
        frequency, load, ramp_time,
    )  # fmt: skip
    return Deck(
        text=text,
        nodes=net.nodes,
        strings=tuple(tuple(s) for s in net.strings),
        segments=tuple(net.segments),
        nodal_masses=masses,
        node_sets=node_sets,
        time_increment=time_increment,
        critical_time_increment=critical,
        run=run,
        fundamental=fundamental,
        initial_velocities=velocities,
        step_time=step_time,
        output_interval=frequency * time_increment,
        centre_load=load,
        ramp_time=ramp_time,
    )


def critical_time_increment(
    segments, lengths, masses: dict[int, float], clamped: set[int], params: BenchmarkParameters
) -> float:
    """min over free nodes of 2·√(m_n / R_n), the Gershgorin bound on 2/ω_max, so it never
    exceeds the exact limit of the assembled stiffness and lumped mass.

    R_n is the row sum of the node's stiffness: every attached segment adds k = (EA + T₀)/L_e,
    the axial and the pre-tension stiffness, to the diagonal and once more as the coupling to
    its other end, unless that end is clamped. Counting the clamped coupling too, 2·Σk, gives
    2.81 µs on coarse against the exact 5.16 µs, because of the short segments at the frame;
    this row sum gives 3.74 µs."""
    row_sums = dict.fromkeys(masses, 0.0)
    for (a, b), length in zip(segments, lengths, strict=True):
        k = (params.axial_stiffness + params.pre_tension) / length
        for node, other in ((a, b), (b, a)):
            row_sums[node] += k if other in clamped else 2 * k
    return min(2 * math.sqrt(masses[n] / row_sums[n]) for n in masses if n not in clamped)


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


def _deck_text(
    net, lengths, masses, node_sets, params, run, velocities, time_increment, step_time, frequency,
    load, ramp_time,
) -> str:  # fmt: skip
    title = {REST: "rest run", QUASI_STATIC: "quasi-static run"}.get(run, "free-vibration run")
    lines = ["*HEADING", f"Tennis impact stage 1, string bed {title}", "*NODE"]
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
    lines += ["*BOUNDARY", f"{CLAMPED_ENDS}, 1, 3"]
    if load:
        lines += [
            f"*AMPLITUDE, NAME={RAMP}",
            f"0.0, 0.0, {ramp_time:{_NUMBER}}, 1.0, {step_time:{_NUMBER}}, 1.0",
        ]
    if velocities:
        lines.append("*INITIAL CONDITIONS, TYPE=VELOCITY")
        lines += [f"{n}, 3, {v:{_NUMBER}}" for n, v in velocities.items()]
    loads = [f"*CLOAD, AMPLITUDE={RAMP}", f"{CENTRE_NODE}, 3, {load:{_NUMBER}}"] if load else []
    if run == REST:
        output = ["U, RF", f"*NODE PRINT, NSET={CLAMPED_ENDS}, FREQUENCY={frequency}", "RF"]
    elif run == QUASI_STATIC:
        output = ["U", f"*NODE PRINT, NSET={CENTRE_NODE}, FREQUENCY={frequency}", "U"]
    else:
        output = ["U, V", f"*NODE PRINT, NSET={STRING_NODES}, FREQUENCY={frequency}", "U, V"]
    increments = math.ceil(step_time / time_increment)
    lines += [
        f"*STEP, NLGEOM, INC={increments + 100}",
        "*DYNAMIC, EXPLICIT, DIRECT",
        f"{time_increment:{_NUMBER}}, {step_time:{_NUMBER}}",
        *loads,
        f"*NODE FILE, FREQUENCY={frequency}",
        *output,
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

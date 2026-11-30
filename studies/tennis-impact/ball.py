"""The stage-2 ball: a full solid sphere of C3D8 elements meshed as a spherified cube, and the
Hertz calibration of its rubber.

The inner cube, of half-width INNER_CUBE × R, has the mesh level's cube_elements along each
edge. Each of its six faces is wrapped by a curved outer block: straight lines run from the
cube face's nodes out to the sphere, where the nodes sit at equal angles (the gnomonic map
tan(π/4 · ξ)), and each line is split into the level's layers. Neighbouring blocks share
their edge nodes, so the mesh is conforming, and every outer node lies exactly on the sphere.

The ball is placed with its centre anywhere and its node and element ids offset, so a later
stage can put it next to the string bed.
"""

import math
from dataclasses import dataclass

import numpy as np

from benchmark_parameters import BallMeshLevel, BallParameters

BALL_ELEMENTS = "BALL"
BALL_NODES = "BALLN"
BALL_SURFACE_NODES = "BALLSURF"
"""The nodes on the sphere: the slave nodes of the ball's contact."""
BALL_SURFACE = "BALLFACES"
"""The *SURFACE of the elements' outer faces."""
POLE = "POLE"
"""The lowest node, (0, 0, −R) from the centre: where the ball first touches a plate below."""
TOP_POLE = "TOPPOLE"
"""The highest node, (0, 0, +R) from the centre."""

INNER_CUBE = 0.45
"""The inner cube's half-width as a fraction of the radius. Its corners then sit 0.78 R out,
which leaves the thinnest outer elements, at the cube's corners, a fifth of the radius thick
and the thickest, over the face centres, about half of it."""

OUTER_FACE = "S2"
"""Every outer element is numbered with its nodes 5–8 on the sphere, so its outer face is S2."""

Point = tuple[float, float, float]

_CORNERS = ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))
"""The C3D8 corner order as lattice offsets: nodes 1–4 at the bottom, 5–8 above them."""
_MIRRORED = (0, 3, 2, 1, 4, 7, 6, 5)
"""The corner order that turns a left-handed brick right-handed, keeping 5–8 on top."""


@dataclass(frozen=True)
class Ball:
    nodes: dict[int, Point]
    elements: dict[int, tuple[int, ...]]
    """The eight nodes of each C3D8 element, in ccx's order."""
    node_sets: dict[str, tuple[int, ...]]
    """BALL_NODES, BALL_SURFACE_NODES, POLE and TOP_POLE; BALL_ELEMENTS is an element set."""
    surface: tuple[tuple[int, str], ...]
    """(element id, face label) of every face on the sphere: the BALL_SURFACE."""
    density: float
    """In t/mm³, set so the meshed volume carries the ball's mass."""
    centre: Point

    @property
    def volume(self) -> float:
        return sum(_volume(self._points(eid)) for eid in self.elements)

    def nodal_masses(self) -> dict[int, float]:
        """The lumped mass at each node in t: an eighth of every attached element's mass."""
        masses = dict.fromkeys(self.nodes, 0.0)
        for eid, connectivity in self.elements.items():
            share = self.density * _volume(self._points(eid)) / 8
            for n in connectivity:
                masses[n] += share
        return masses

    def surface_areas(self) -> dict[int, float]:
        """The contact area ccx gives each surface node in mm²: a quarter of every attached
        outer face's area."""
        areas = dict.fromkeys(self.node_sets[BALL_SURFACE_NODES], 0.0)
        for face in self.surface_faces():
            a, b, c, d = (np.array(self.nodes[n]) for n in face)
            area = np.linalg.norm(np.cross(c - a, d - b)) / 2
            for n in face:
                areas[n] += area / 4
        return areas

    def surface_faces(self) -> list[tuple[int, int, int, int]]:
        """The four corner nodes of every face of the BALL_SURFACE."""
        return [tuple(self.elements[eid][i] for i in (4, 7, 6, 5)) for eid, _ in self.surface]

    def _points(self, eid: int) -> np.ndarray:
        return np.array([self.nodes[n] for n in self.elements[eid]])


def generate_ball(
    params: BallParameters,
    level: BallMeshLevel,
    centre: Point = (0.0, 0.0, 0.0),
    first_node: int = 1,
    first_element: int = 1,
) -> Ball:
    if level.cube_elements < 2 or level.cube_elements % 2:
        raise ValueError(f"cube_elements must be even and at least 2, got {level.cube_elements}")
    mesh = _Mesh(centre, first_node)
    elements: dict[int, tuple[int, ...]] = {}
    surface: list[tuple[int, str]] = []
    n, radius = level.cube_elements, params.radius
    half = INNER_CUBE * radius

    def cube_point(i, j, k):
        return tuple(half * (2 * q / n - 1) for q in (i, j, k))

    for i, j, k in np.ndindex(n, n, n):
        elements[first_element + len(elements)] = mesh.brick(cube_point, (i, j, k))
    for axis in range(3):
        for sign in (-1.0, 1.0):
            block = _block_point(axis, sign, n, level.layers, half, radius)
            for i, j, k in np.ndindex(n, n, level.layers):
                eid = first_element + len(elements)
                elements[eid] = mesh.brick(block, (i, j, k))
                if k == level.layers - 1:
                    surface.append((eid, OUTER_FACE))
    on_sphere = sorted({elements[eid][c] for eid, _ in surface for c in (4, 5, 6, 7)})
    volume = sum(_volume(np.array([mesh.nodes[m] for m in e])) for e in elements.values())
    return Ball(
        nodes=mesh.nodes,
        elements=elements,
        node_sets={
            BALL_ELEMENTS: tuple(elements),
            BALL_NODES: tuple(mesh.nodes),
            BALL_SURFACE_NODES: tuple(on_sphere),
            POLE: (mesh.ids[_key((0.0, 0.0, -radius))],),
            TOP_POLE: (mesh.ids[_key((0.0, 0.0, radius))],),
        },
        surface=tuple(surface),
        density=params.mass / volume,
        centre=centre,
    )


def _block_point(axis: int, sign: float, n: int, layers: int, half: float, radius: float):
    """The lattice point (i, j, k) of the outer block on the cube face at `sign` along `axis`:
    k = 0 on the cube face, k = layers on the sphere."""
    u, v = (a for a in range(3) if a != axis)
    if sign < 0:
        u, v = v, u

    def point(i, j, k):
        xi, eta = 2 * i / n - 1, 2 * j / n - 1
        inner, direction = np.zeros(3), np.zeros(3)
        inner[axis], inner[u], inner[v] = sign * half, xi * half, eta * half
        direction[axis] = sign
        direction[u] = math.tan(math.pi / 4 * xi)
        direction[v] = math.tan(math.pi / 4 * eta)
        outer = radius * direction / np.linalg.norm(direction)
        t = k / layers
        return tuple((1 - t) * inner + t * outer)

    return point


class _Mesh:
    """Nodes shared by position, so neighbouring blocks meet in one node."""

    def __init__(self, centre: Point, first_node: int):
        self.centre = np.array(centre)
        self.first_node = first_node
        self.nodes: dict[int, Point] = {}
        self.ids: dict[tuple[float, ...], int] = {}

    def brick(self, point, origin: tuple[int, int, int]) -> tuple[int, ...]:
        corners = [point(*(o + d for o, d in zip(origin, offset, strict=True)))
                   for offset in _CORNERS]  # fmt: skip
        if _jacobian(np.array(corners)) < 0:
            corners = [corners[c] for c in _MIRRORED]
        return tuple(self._node(p) for p in corners)

    def _node(self, local: Point) -> int:
        key = _key(local)
        if key not in self.ids:
            nid = self.first_node + len(self.nodes)
            self.ids[key] = nid
            self.nodes[nid] = tuple(float(c) for c in self.centre + np.array(key))
        return self.ids[key]


def _key(local) -> tuple[float, ...]:
    """The position relative to the centre, rounded so that one point computed two ways is one
    node; exact zeros keep the poles on the axis."""
    return tuple(0.0 if abs(c) < 1e-9 else round(float(c), 9) for c in local)


def _jacobian(corners: np.ndarray) -> float:
    """The triple product of the edges at corner 1: positive for a right-handed C3D8."""
    a, b, c = corners[1] - corners[0], corners[3] - corners[0], corners[4] - corners[0]
    return float(np.dot(np.cross(a, b), c))


_GAUSS = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


def _volume(points: np.ndarray) -> float:
    """The exact volume of a trilinear brick by 2 × 2 × 2 Gauss integration."""
    signs = np.array([[2 * d - 1 for d in offset] for offset in _CORNERS], dtype=float)
    volume = 0.0
    g = 1 / math.sqrt(3)
    for gauss in _GAUSS:
        x = np.array(gauss) * g
        derivatives = np.empty((8, 3))
        for c, s in enumerate(signs):
            factors = 1 + s * x
            for d in range(3):
                others = [factors[e] for e in range(3) if e != d]
                derivatives[c, d] = s[d] * others[0] * others[1] / 8
        volume += np.linalg.det(points.T @ derivatives)
    return volume


def hertz_modulus(radius: float, poisson_ratio: float, force: float, deformation: float) -> float:
    """Young's modulus in MPa at which two rigid plates squeezing a solid elastic sphere by
    `deformation` in total need `force`, by Hertz: each contact closes by d/2, so
    F = 4/3 · E/(1 − ν²) · √R · (d/2)^1.5."""
    contact_modulus = 3 * force / (4 * math.sqrt(radius) * (deformation / 2) ** 1.5)
    return contact_modulus * (1 - poisson_ratio**2)

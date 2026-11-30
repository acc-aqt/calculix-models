import math

import numpy as np
import pytest

from ball import BALL_ELEMENTS, BALL_SURFACE_NODES, POLE, TOP_POLE, generate_ball, hertz_modulus
from benchmark_parameters import BALL, BALL_COARSE, BALL_MESH_LEVELS

SPHERE_VOLUME = 4 / 3 * math.pi * 33.5**3

C3D8_FACES = {
    "S1": (0, 1, 2, 3),
    "S2": (4, 7, 6, 5),
    "S3": (0, 4, 5, 1),
    "S4": (1, 5, 6, 2),
    "S5": (2, 6, 7, 3),
    "S6": (3, 7, 4, 0),
}
"""ccx's C3D8 face numbering, as 0-based positions in the element's node list."""

CORNER_NEIGHBOURS = (
    (1, 3, 4), (2, 0, 5), (3, 1, 6), (0, 2, 7), (7, 5, 0), (4, 6, 1), (5, 7, 2), (6, 4, 3),
)  # fmt: skip
"""For each C3D8 corner, its three edge neighbours in right-handed order."""


def corner_jacobians(points: np.ndarray) -> list[float]:
    """The triple product of the three edges at each corner of a hexahedron: all positive for a
    valid, right-handed C3D8."""
    return [
        float(np.dot(np.cross(points[a] - points[c], points[b] - points[c]), points[d] - points[c]))
        for c, (a, b, d) in enumerate(CORNER_NEIGHBOURS)
    ]


def hex_volume(points: np.ndarray) -> float:
    """The hexahedron split into 24 tetrahedra on its body centre and face centres."""
    centre = points.mean(axis=0)
    volume = 0.0
    for face in C3D8_FACES.values():
        corners = points[list(face)]
        middle = corners.mean(axis=0)
        for k in range(4):
            a, b = corners[k], corners[(k + 1) % 4]
            # Faces are numbered so that their normal points into the element.
            volume += np.dot(np.cross(a - middle, b - middle), centre - middle) / 6
    return volume


@pytest.fixture(scope="module", params=BALL_MESH_LEVELS, ids=lambda level: level.name)
def ball(request):
    return generate_ball(BALL, request.param)


def element_points(ball, eid):
    return np.array([ball.nodes[n] for n in ball.elements[eid]])


def test_hertz_modulus_puts_the_closed_form_squeeze_force_at_the_target():
    # Two rigid plates squeeze a sphere of radius R by d in total, d/2 at each contact:
    # F = 4/3 · E/(1 − ν²) · √R · (d/2)^1.5.
    E = hertz_modulus(radius=33.5, poisson_ratio=0.45, force=80.0, deformation=6.5)

    force = 4 / 3 * E / (1 - 0.45**2) * math.sqrt(33.5) * (6.5 / 2) ** 1.5
    assert force == pytest.approx(80.0, rel=1e-12)
    # Worked by hand: E* = 3·80 / (4·√33.5·3.25^1.5) = 1.7693 MPa, E = 0.7975·E*.
    assert E == pytest.approx(1.4110, abs=1e-4)


def test_ball_is_eight_node_bricks_all_with_positive_jacobians_at_every_corner(ball):
    assert set(ball.node_sets[BALL_ELEMENTS]) == set(ball.elements)
    for eid, connectivity in ball.elements.items():
        assert len(set(connectivity)) == 8
        assert min(corner_jacobians(element_points(ball, eid))) > 0


@pytest.mark.parametrize(
    ("level", "tolerance"), list(zip(BALL_MESH_LEVELS, (0.07, 0.02, 0.01), strict=True))
)
def test_mesh_volume_approaches_the_sphere_and_carries_the_ball_mass(level, tolerance):
    ball = generate_ball(BALL, level)
    volume = sum(hex_volume(element_points(ball, eid)) for eid in ball.elements)

    # The flat outer faces cut the sphere, so the mesh falls short of it by a gap that shrinks
    # like 1/n². Prototype: 6.5 % on coarse, 1.7 % on medium and 0.75 % on fine.
    assert volume == pytest.approx(SPHERE_VOLUME, rel=tolerance)
    assert volume < SPHERE_VOLUME
    assert ball.density * volume == pytest.approx(57.7e-6, rel=1e-6)
    assert volume < SPHERE_VOLUME
    assert ball.density * volume == pytest.approx(57.7e-6, rel=1e-3)


def test_surface_nodes_sit_on_the_sphere_and_close_the_contact_surface(ball):
    surface = set(ball.node_sets[BALL_SURFACE_NODES])
    for n in surface:
        assert math.dist(ball.nodes[n], (0, 0, 0)) == pytest.approx(33.5, rel=1e-10)
    inside = set(ball.nodes) - surface
    assert max(math.dist(ball.nodes[n], (0, 0, 0)) for n in inside) < 33.5 * 0.999
    faces = [tuple(ball.elements[eid][i] for i in C3D8_FACES[label]) for eid, label in ball.surface]
    assert {n for face in faces for n in face} == surface
    # A closed surface: every face edge is shared by exactly two faces.
    edges = [frozenset(pair) for f in faces for pair in zip(f, f[1:] + f[:1], strict=True)]
    assert set(np.unique([edges.count(e) for e in set(edges)])) == {2}


def test_contact_surface_faces_point_out_of_the_ball(ball):
    for eid, label in ball.surface:
        points = element_points(ball, eid)
        face = points[list(C3D8_FACES[label])]
        middle = face.mean(axis=0)
        # ccx numbers faces so that the corner order turns clockwise seen from outside.
        normal = np.cross(face[2] - face[0], face[3] - face[1])
        assert np.dot(normal, middle) < 0


def test_poles_are_the_lowest_and_highest_nodes_on_the_z_axis(ball):
    (pole,) = ball.node_sets[POLE]
    (top,) = ball.node_sets[TOP_POLE]
    assert ball.nodes[pole] == pytest.approx((0, 0, -33.5), abs=1e-12)
    assert ball.nodes[top] == pytest.approx((0, 0, 33.5), abs=1e-12)


def test_ball_can_be_placed_anywhere_with_its_ids_offset():
    placed = generate_ball(BALL, BALL_COARSE, centre=(10.0, -5.0, 100.0), first_node=1001,
                           first_element=2001)  # fmt: skip
    at_origin = generate_ball(BALL, BALL_COARSE)

    assert min(placed.nodes) == 1001
    assert min(placed.elements) == 2001
    (pole,) = placed.node_sets[POLE]
    assert placed.nodes[pole] == pytest.approx((10.0, -5.0, 66.5))
    assert placed.density == pytest.approx(at_origin.density)

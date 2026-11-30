"""The tension-net reference: a linear small-deflection model of the string bed, independent of
ccx and pure numpy.

Every segment of a string at tension T₀ resists out-of-plane motion with stiffness T₀/L_e, so
the out-of-plane stiffness K over the free nodes is a weighted graph Laplacian with the clamped
ends removed. The mass M is the deck's lumped nodal masses. The fundamental is the smallest
eigenvalue of K·φ = ω²·M·φ, and a static load F at one node deflects it by w from K·w = F·e.
"""

import math
from dataclasses import dataclass

import numpy as np

Point = tuple[float, float, float]


@dataclass(frozen=True)
class Mode:
    frequency: float
    """f = ω/2π in Hz."""
    shape: dict[int, float]
    """The out-of-plane mode shape at every node, 0 at the clamped ends, scaled so that its
    largest value is +1."""


def fundamental_mode(
    nodes: dict[int, Point],
    segments,
    nodal_masses: dict[int, float],
    clamped: set[int],
    pre_tension: float,
) -> Mode:
    free = [n for n in nodes if n not in clamped]
    index = {n: i for i, n in enumerate(free)}
    stiffness = _out_of_plane_stiffness(nodes, segments, index, pre_tension)
    scale = 1 / np.sqrt([nodal_masses[n] for n in free])
    eigenvalues, eigenvectors = np.linalg.eigh(scale[:, None] * stiffness * scale[None, :])
    phi = scale * eigenvectors[:, 0]
    phi /= phi[np.argmax(np.abs(phi))]
    shape = dict.fromkeys(nodes, 0.0)
    shape.update({n: float(phi[i]) for n, i in index.items()})
    return Mode(frequency=math.sqrt(eigenvalues[0]) / (2 * math.pi), shape=shape)


def point_load_deflection(
    nodes: dict[int, Point],
    segments,
    clamped: set[int],
    pre_tension: float,
    node: int,
    force: float,
) -> float:
    """The out-of-plane deflection in mm at `node` under a force of `force` N there, from
    K·w = F·e_node."""
    free = [n for n in nodes if n not in clamped]
    index = {n: i for i, n in enumerate(free)}
    load = np.zeros(len(free))
    load[index[node]] = force
    w = np.linalg.solve(_out_of_plane_stiffness(nodes, segments, index, pre_tension), load)
    return float(w[index[node]])


def _out_of_plane_stiffness(nodes, segments, index: dict[int, int], pre_tension: float):
    stiffness = np.zeros((len(index), len(index)))
    for a, b in segments:
        k = pre_tension / math.dist(nodes[a], nodes[b])
        ends = [index[n] for n in (a, b) if n in index]
        for i in ends:
            stiffness[i, i] += k
        if len(ends) == 2:
            i, j = ends
            stiffness[i, j] -= k
            stiffness[j, i] -= k
    return stiffness

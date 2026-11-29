"""The stage-1 string bed in one place. Units: N, mm, s, tonne (t), MPa; densities in t/mm³.

Override a value with dataclasses.replace, e.g.
    replace(STRING_BED, pre_tension=220.0)
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Ellipse:
    """An ellipse centred on the origin, x²/a² + y²/b² = 1."""

    semi_axis_x: float
    semi_axis_y: float


@dataclass(frozen=True)
class Strings:
    main_count: int
    """Main strings, parallel to the head's long axis (x), evenly spaced across it in y."""
    cross_count: int
    """Cross strings, parallel to y, evenly spaced across the head in x."""
    diameter: float


@dataclass(frozen=True)
class Material:
    youngs_modulus: float
    density: float


@dataclass(frozen=True)
class BenchmarkParameters:
    head: Ellipse
    """The inside of the frame, in the z = 0 plane. String ends are clamped where they meet it."""
    strings: Strings
    material: Material
    pre_tension: float
    """T₀, the tension in every string at rest."""
    safety_factor: float
    """Δt = safety factor × the critical time increment."""
    rest_periods: float
    """Length of the rest run in periods of the reference fundamental."""
    free_vibration_periods: float
    """Length of the free-vibration run in periods of the reference fundamental."""
    samples_per_period: int
    """At least how many times per reference period the free-vibration run prints U and V."""
    vibration_amplitude: float
    """Peak out-of-plane displacement in mm of the free vibration, small enough to stay linear."""

    @property
    def string_area(self) -> float:
        return math.pi * self.strings.diameter**2 / 4

    @property
    def axial_stiffness(self) -> float:
        """EA in N."""
        return self.material.youngs_modulus * self.string_area

    @property
    def mass_per_length(self) -> float:
        """μ = ρA in t/mm."""
        return self.material.density * self.string_area


STRING_BED = BenchmarkParameters(
    head=Ellipse(semi_axis_x=165.0, semi_axis_y=124.0),
    strings=Strings(main_count=16, cross_count=19, diameter=1.30),
    material=Material(youngs_modulus=5000.0, density=1.14e-9),
    pre_tension=250.0,
    safety_factor=0.5,
    rest_periods=3.0,
    free_vibration_periods=10.0,
    samples_per_period=25,
    vibration_amplitude=0.1,
)


@dataclass(frozen=True)
class MeshLevel:
    """How many spring segments each bay is split into."""

    name: str
    segments_per_bay: int

    @property
    def label(self) -> str:
        """Name and segments per bay, e.g. "coarse 1/bay"."""
        return f"{self.name} {self.segments_per_bay}/bay"


COARSE = MeshLevel("coarse", segments_per_bay=1)

MESH_LEVELS = (COARSE,)

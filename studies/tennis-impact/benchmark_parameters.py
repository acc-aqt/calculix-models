"""The stage-1 string bed and the stage-2 ball in one place. Units: N, mm, s, tonne (t), MPa;
densities in t/mm³.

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
    centre_load: float
    """F in N, the +z force at the centre node of the quasi-static run, small enough to stay
    linear: about 0.1 mm of deflection, as in the free vibration."""
    ramp_periods: float
    """How many periods of the reference fundamental the quasi-static run ramps F up over."""
    hold_periods: float
    """How many periods the quasi-static run then holds F for; the hold window."""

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
    centre_load=2.5,
    ramp_periods=10.0,
    hold_periods=5.0,
)


STIFFNESS_TOLERANCE_PERCENT = 2.0
"""The verdict's limit on |centre stiffness error| against the same-discretisation reference."""
FREQUENCY_TOLERANCE_PERCENT = 1.0
"""The verdict's limit on |fundamental frequency error| against the same-discretisation
reference."""
PUBLISHED_FREQUENCY_RANGE = (500.0, 600.0)
"""Roughly the fundamental frequency in Hz of real racket string beds; for information only,
never part of the verdict."""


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
MEDIUM = MeshLevel("medium", segments_per_bay=2)
FINE = MeshLevel("fine", segments_per_bay=4)

MESH_LEVELS = (COARSE, MEDIUM, FINE)

FINE_REFERENCE = MeshLevel("fine reference", segments_per_bay=8)
"""The discretisation of the fine reference frequency: twice the fine level's, for the
tension-net reference only, never solved with ccx."""


@dataclass(frozen=True)
class BallParameters:
    """The stage-2 ball: a full solid sphere of compressible Neo-Hooke rubber, its modulus
    calibrated to the ITF forward deformation."""

    diameter: float
    mass: float
    """In t; the density is set so the meshed ball carries exactly this mass."""
    poisson_ratio: float
    target_force: float
    """The ITF forward-deformation load in N, 8.165 kg."""
    target_deformation: float
    """The deformation in mm the modulus is calibrated to under target_force: the middle of
    the ITF band."""
    deformation_band: tuple[float, float]
    """The ITF forward-deformation band in mm; the stage-2 verdict."""
    drop_speed: float
    """The ITF drop's impact speed in mm/s. It is not derived from drop_height: √(2·g·h) with
    g = 9.81 m/s² gives 7.06 m/s, and the drop run is set up and checked at 7.05 m/s."""
    drop_height: float
    """The ITF rebound test's drop height in mm, onto a granite block in the ITF laboratory."""
    rebound_band: tuple[float, float]
    """The ITF rebound band in mm from drop_height; for information only."""
    contact_time_band: tuple[float, float]
    """A real ball's measured contact time in s on a rigid surface (Cross 1999;
    arXiv 1708.01282); for information only."""
    safety_factor: float
    """Δt = safety factor × the critical time increment."""
    penalty_factor: float
    """The contact penalty K = penalty factor × E / h in N/mm³, h the mean edge of the ball's
    surface faces."""
    squeeze_periods: float
    """How many squeeze periods the pushing plate takes to close by squeeze_depth."""
    squeeze_depth: float
    """How far the pushing plate moves, as a multiple of target_deformation: far enough to pass
    target_force."""

    @property
    def radius(self) -> float:
        return self.diameter / 2


BALL = BallParameters(
    diameter=67.0,
    mass=57.7e-6,
    poisson_ratio=0.45,
    target_force=80.0,
    target_deformation=6.5,
    deformation_band=(5.6, 7.4),
    drop_speed=7050.0,
    drop_height=2540.0,
    rebound_band=(1350.0, 1470.0),
    contact_time_band=(4.0e-3, 4.5e-3),
    safety_factor=0.5,
    penalty_factor=10.0,
    squeeze_periods=10.0,
    squeeze_depth=1.5,
)


@dataclass(frozen=True)
class BallMeshLevel:
    """How many elements run along the edge of the ball's inner cube; the six outer blocks get
    half as many layers through their thickness."""

    name: str
    cube_elements: int

    @property
    def layers(self) -> int:
        return max(1, self.cube_elements // 2)

    @property
    def label(self) -> str:
        """Name and elements along the inner cube's edge, e.g. "coarse 4/edge"."""
        return f"{self.name} {self.cube_elements}/edge"


BALL_COARSE = BallMeshLevel("coarse", cube_elements=4)
BALL_MEDIUM = BallMeshLevel("medium", cube_elements=8)
BALL_FINE = BallMeshLevel("fine", cube_elements=12)

BALL_MESH_LEVELS = (BALL_COARSE, BALL_MEDIUM, BALL_FINE)


@dataclass(frozen=True)
class ImpactParameters:
    """The stage-3 bed impact run: the stage-2 ball on the stage-1 string bed, the frame
    clamped."""

    speed: float
    """The ball's speed towards the bed in mm/s, normal to it."""
    gap: float
    """How far in mm the ball's pole starts from the bed."""
    tail: float
    """How long in s the run goes on after the flight over the gap; contact must have ended by
    then."""
    ball_restitution: float
    """e_ball, the ITF rebound of a real ball as a COR: the loss-corrected apparent COR takes
    the share 1 − e_ball² of the ball's peak strain energy as lost."""
    restitution_band: tuple[float, float]
    """The ITF rebound band as a COR, √(135/254) to √(147/254)."""
    modulus_scale: float
    """The ball's E scale of the stage-3 sensitivity run: it would centre the stage-2 fine
    squeeze deformation in the ITF band."""
    safety_factor: float
    """Δt = safety factor × the smallest of the bed's, the ball's and the contact's limits."""


IMPACT = ImpactParameters(
    speed=30000.0,
    gap=1.0,
    tail=10e-3,
    ball_restitution=0.75,
    restitution_band=(0.73, 0.76),
    modulus_scale=0.87,
    safety_factor=0.5,
)

IMPACT_BALL_LEVEL = BALL_COARSE
"""The ball of the bed impact runs. The contact probe (#73) found that the medium ball fails
the energy guard on the medium and the fine bed: its faces are smaller than the bed's bays, so
it folds around the string nodes. The coarse ball holds both guards on both beds."""
IMPACT_BED_LEVELS = (MEDIUM, FINE)
"""The bed levels stage 3 runs by default. The probe found that the coarse bed blows up with
either ball, whatever the time increment or the penalty."""
EDGE_CROSSING = 260
"""The crossing of the edge impact that benchmark.py --stage 3 runs on the medium bed for the
figures: (99, −7.29) mm, 60 % of the way out along the head's long axis and 65 mm from the
nearest clamped end. The ball puts string nodes into contact up to 34 mm from the crossing, so
its contact patch stays two bays inside the frame. At the next crossing out, (115.5, −7.29) mm,
the patch reaches the last free nodes before the frame, 15 mm from a clamped end."""


@dataclass(frozen=True)
class GridParameters:
    """The stage-3 grid of impact points: crossings in one quadrant of the head."""

    spacing: int
    """Every how many crossings along x and along y a grid point lies, counted from the centre
    crossing."""
    patch_radius: float
    """The radius in mm of the ball's contact patch on the bed: a crossing is a grid point only
    when a circle of this radius around it lies inside the head ellipse."""


GRID = GridParameters(spacing=1, patch_radius=33.5)
"""Every crossing: at about 4 minutes per point single-threaded and (cores − 2) points at
once, the densest grid the bed allows stays far under the 6 h budget. The patch is the ball's
radius: in the centre run on the medium bed with the coarse ball, string nodes were inside the
ball up to 33.0 mm from the crossing, the ball wrapping into the bed nearly to its equator."""

GRID_BED_LEVEL = MEDIUM
"""The bed of the grid until the centre study (#75) chooses one."""

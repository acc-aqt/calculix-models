import math
import re
from dataclasses import replace

import pytest
from test_ball_deck import deck_nodes

from benchmark_parameters import BALL, BALL_COARSE, IMPACT, MEDIUM, STRING_BED
from deck import generate_deck
from impact_deck import generate_impact_deck, mirror, plan_grid


@pytest.fixture(scope="module")
def centre_deck():
    return generate_impact_deck(MEDIUM, BALL_COARSE)


def changed_lines(deck, other):
    """The lines of `deck` that differ from those of `other`, a deck of the same length."""
    lines, others = deck.text.splitlines(), other.text.splitlines()
    assert len(lines) == len(others)
    return [line for line, o in zip(lines, others, strict=True) if line != o]


def test_ball_nodes_and_elements_are_numbered_after_the_bed_s(centre_deck):
    # The medium bed: 885 nodes and 1995 SPRINGA and MASS elements; the coarse ball: 321 nodes
    # and 256 C3D8 elements.
    assert min(centre_deck.ball.nodes) == 886
    assert max(centre_deck.ball.nodes) == 885 + 321
    assert min(centre_deck.ball.elements) == 1996
    assert max(centre_deck.ball.elements) == 1995 + 256


def test_every_string_node_but_the_clamped_ends_is_a_slave_on_the_ball_s_faces(centre_deck):
    text = centre_deck.text
    clamped = set(centre_deck.bed.node_sets["CLAMPED"])

    assert len(clamped) == 70
    assert set(centre_deck.slaves) == set(centre_deck.bed.nodes) - clamped
    assert "*SURFACE, NAME=STRINGSLAVE, TYPE=NODE\nSTRINGFREE\n" in text
    pairs = re.findall(r"^\*CONTACT PAIR, (.*)\n(.*)$", text, re.MULTILINE)
    assert pairs == [("INTERACTION=BEDCONTACT, TYPE=NODE TO SURFACE", "STRINGSLAVE, BALLFACES")]
    assert "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR" in text


def test_ball_starts_1_mm_over_the_centre_crossing_moving_at_30_m_s_towards_the_bed(centre_deck):
    nodes = deck_nodes(centre_deck.text)
    (pole,) = centre_deck.ball.node_sets["POLE"]
    (top,) = centre_deck.ball.node_sets["TOPPOLE"]
    (centre,) = centre_deck.bed.node_sets["CENTRE"]

    assert centre_deck.crossing == centre
    # The centre crossing: 16 mains leave none on y = 0, so it sits half a main spacing off.
    assert nodes[centre] == pytest.approx((0.0, -7.294, 0.0), abs=1e-3)
    assert nodes[pole] == pytest.approx((0.0, -7.294, 1.0), abs=1e-3)
    assert nodes[top] == pytest.approx((0.0, -7.294, 68.0), abs=1e-3)
    assert min(nodes[n][2] for n in centre_deck.ball.nodes) == pytest.approx(1.0)
    assert "*INITIAL CONDITIONS, TYPE=VELOCITY\nBALLN, 3, -3.000000000000e+04\n" in (
        centre_deck.text
    )


def test_run_lasts_the_flight_over_the_gap_and_10_ms(centre_deck):
    assert centre_deck.step_time == pytest.approx(1.0 / 30000.0 + 10e-3)
    assert f"{centre_deck.time_increment:.12e}, {centre_deck.step_time:.12e}\n" in (
        centre_deck.text
    )


def test_time_increment_is_half_the_smallest_of_the_bed_ball_and_contact_limits(centre_deck):
    # The probe: the bed governs, 0.504 µs on medium, against the coarse ball's elements'
    # 33.55 µs and the lightest string node on the ball's largest face (159 mm², K = 1.171
    # N/mm³), 3.89 µs.
    assert centre_deck.bed_time_increment == pytest.approx(5.042e-7, rel=1e-3)
    assert centre_deck.ball_time_increment == pytest.approx(3.355e-5, rel=1e-3)
    assert centre_deck.contact_time_increment == pytest.approx(3.890e-6, rel=1e-3)
    assert centre_deck.penalty == pytest.approx(1.171, rel=1e-3)
    assert centre_deck.critical_time_increment == centre_deck.bed_time_increment
    assert centre_deck.time_increment == pytest.approx(0.5 * 5.042e-7, rel=1e-3)
    assert "*DYNAMIC, EXPLICIT, DIRECT" in centre_deck.text
    assert centre_deck.increments == math.ceil(centre_deck.step_time / centre_deck.time_increment)


def test_a_stiffer_penalty_gives_a_smaller_time_increment(centre_deck):
    stiff = generate_impact_deck(
        MEDIUM, BALL_COARSE, ball_params=replace(BALL, penalty_factor=1000.0)
    )

    # A contact spring's limit goes with 1/√k: a 100× stiffer penalty, a 10× smaller limit, now
    # below the bed's.
    assert stiff.contact_time_increment == pytest.approx(centre_deck.contact_time_increment / 10)
    assert stiff.critical_time_increment == stiff.contact_time_increment
    assert stiff.time_increment < centre_deck.time_increment


def test_one_explicit_step_without_gravity_or_damping(centre_deck):
    text = centre_deck.text
    assert text.count("*STEP") == 1
    assert "*STEP, NLGEOM" in text
    assert "*STATIC" not in text
    assert "GRAV" not in text
    assert "DAMPING" not in text
    assert "*AMPLITUDE" not in text
    assert "*CLOAD" not in text
    assert "CLAMPED, 1, 3" in text


def test_run_prints_what_the_guards_and_the_loss_correction_need_about_200_times(centre_deck):
    text = centre_deck.text
    f = round(centre_deck.output_interval / centre_deck.time_increment)

    assert 200 <= centre_deck.step_time / centre_deck.output_interval < 400
    # The ball's ELSE apart from the springs', for the loss correction.
    assert f"*EL PRINT, ELSET=BALL, FREQUENCY={f}, TOTALS=ONLY\nELSE\n" in text
    assert f"*CONTACT PRINT, FREQUENCY={f}\nCDIS\n" in text
    assert f"*NODE PRINT, NSET=BALLN, FREQUENCY={f}\nU, V\n" in text
    # Every string node: the springs' energy from their displacements, and the impact
    # crossing's displacement. ccx's own ELSE of the springs is about 2.7e7 N·mm at rest, a
    # thousand times the impact energy, and is never printed at time zero.
    assert f"*NODE PRINT, NSET=NALL, FREQUENCY={f}\nU, V\n" in text
    assert "ELSET=SPRINGS" not in text
    assert f"*NODE FILE, FREQUENCY={f}\nU\n" in text


def test_force_job_is_the_run_cut_short_printing_only_the_contact_at_every_increment(
    centre_deck,
):
    job = centre_deck.force_job(4e-3)
    setup = centre_deck.text.split("*STEP")[0]

    assert job.run == "impactforce"
    assert job.text.startswith(setup)
    assert job.text.endswith(
        f"*DYNAMIC, EXPLICIT, DIRECT\n{centre_deck.time_increment:.12e}, {4e-3:.12e}\n"
        "*CONTACT PRINT, FREQUENCY=1\nCDIS\n*END STEP\n"
    )


def test_every_number_in_the_deck_fits_in_ccx_s_20_characters(centre_deck):
    numbers = re.findall(r"[-+.\deE]+", "\n".join(
        line for line in centre_deck.text.splitlines() if not line.startswith("*")
    ))  # fmt: skip
    assert max(len(n) for n in numbers) <= 20


def test_an_off_centre_crossing_moves_only_the_ball(centre_deck):
    bed = centre_deck.bed
    (centre,) = bed.node_sets["CENTRE"]
    x, y, _ = bed.nodes[centre]
    edge = max(bed.node_sets["CROSSING"], key=lambda n: (bed.nodes[n][0], -bed.nodes[n][1]))
    moved = generate_impact_deck(MEDIUM, BALL_COARSE, crossing=edge)
    ex, ey, _ = bed.nodes[edge]

    changed = changed_lines(moved, centre_deck)
    assert len(changed) == len(centre_deck.ball.nodes)
    nodes, before = deck_nodes(moved.text), deck_nodes(centre_deck.text)
    for n in centre_deck.ball.nodes:
        assert nodes[n] == pytest.approx(
            (before[n][0] + ex - x, before[n][1] + ey - y, before[n][2]), abs=1e-9
        )


def test_a_node_that_is_no_crossing_is_refused(centre_deck):
    between = next(n for n in centre_deck.slaves if n not in centre_deck.bed.node_sets["CROSSING"])

    with pytest.raises(ValueError, match="not a crossing"):
        generate_impact_deck(MEDIUM, BALL_COARSE, crossing=between)


def test_the_e_scale_changes_only_the_ball_s_material_card(centre_deck):
    scaled = generate_impact_deck(MEDIUM, BALL_COARSE, modulus_scale=IMPACT.modulus_scale)

    (changed,) = changed_lines(scaled, centre_deck)
    c10, d1 = (float(v) for v in changed.split(","))
    hyperelastic = centre_deck.text.split("*HYPERELASTIC, NEO HOOKE\n")[1].splitlines()[0]
    c10_before, d1_before = (float(v) for v in hyperelastic.split(","))
    # C10 = G/2 goes with E, D1 = 2/K with 1/E.
    assert c10 == pytest.approx(0.87 * c10_before, rel=1e-9)
    assert d1 == pytest.approx(d1_before / 0.87, rel=1e-9)
    assert scaled.material.youngs_modulus == pytest.approx(0.87 * 1.411, rel=1e-3)
    assert scaled.penalty == centre_deck.penalty


def crossing_positions(crossings):
    bed = generate_deck(STRING_BED, MEDIUM)
    return sorted((round(bed.nodes[n][0], 2), round(bed.nodes[n][1], 2)) for n in crossings)


def test_a_coarse_grid_takes_every_sixth_crossing_from_the_centre_in_one_quadrant():
    crossings = plan_grid(MEDIUM, spacing=6, patch_radius=25.0)

    # Crosses every 16.5 mm in x, mains every 14.59 mm in y. Six crossings out from the centre
    # crossing (0, −7.29): x = 99, y = −94.82. The fourth corner, (99, −94.82), is inside the
    # head but a 25 mm patch around it is not.
    assert crossing_positions(crossings) == [(0.0, -94.82), (0.0, -7.29), (99.0, -7.29)]


def test_the_grid_stops_where_the_contact_patch_would_leave_the_head():
    positions = crossing_positions(plan_grid(MEDIUM, spacing=1, patch_radius=25.0))

    assert all(x >= 0 and y < 0 for x, y in positions)
    # Along the centre row the head's edge is at x = 164.7 mm: a 25 mm patch fits around
    # x = 132 but not around x = 148.5. Down the centre column the edge is at y = −124 mm: it
    # fits around y = −94.82 but not around y = −109.41.
    row = [x for x, y in positions if y == -7.29]
    column = [y for x, y in positions if x == 0.0]
    assert row == [0.0, 16.5, 33.0, 49.5, 66.0, 82.5, 99.0, 115.5, 132.0]
    assert column == [-94.82, -80.24, -65.65, -51.06, -36.47, -21.88, -7.29]


def test_a_larger_patch_leaves_fewer_grid_points():
    small = plan_grid(MEDIUM, spacing=1, patch_radius=25.0)
    large = plan_grid(MEDIUM, spacing=1, patch_radius=35.0)

    assert set(large) < set(small)


def test_the_grid_starts_at_the_centre_crossing():
    bed = generate_deck(STRING_BED, MEDIUM)

    assert plan_grid(MEDIUM)[0] == bed.node_sets["CENTRE"][0]


def test_mirroring_spreads_a_quadrant_over_the_whole_head():
    whole = mirror({(0.0, -7.29): 0.9, (16.5, -7.29): 0.8})

    assert whole == {
        (0.0, -7.29): 0.9,
        (0.0, 7.29): 0.9,
        (16.5, -7.29): 0.8,
        (-16.5, -7.29): 0.8,
        (16.5, 7.29): 0.8,
        (-16.5, 7.29): 0.8,
    }

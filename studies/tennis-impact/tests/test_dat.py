import pytest

from dat import CONTACT_ELEMENTS, TOTAL, read_printed_histories

DAT = """
                        S T E P       1


                                INCREMENT    58


 forces (fx,fy,fz) for set CLAMPED and time  0.8012134E-04

         1 -2.500000E+02  0.000000E+00  0.000000E+00
        11  2.500000E+02  0.000000E+00  1.000000E-03

 displacements (vx,vy,vz) for set CENTRE and time  0.8012134E-04

       136  0.000000E+00  0.000000E+00 -2.000000E-06

                                INCREMENT   116


 forces (fx,fy,fz) for set CLAMPED and time  0.1602427E-03

         1 -2.500100E+02  0.000000E+00  0.000000E+00
        11  2.499900E+02  0.000000E+00  0.000000E+00
"""


def test_histories_are_read_per_quantity_and_set_in_time_order(tmp_path):
    path = tmp_path / "job.dat"
    path.write_text(DAT)

    histories = read_printed_histories(path)

    forces = histories["forces", "CLAMPED"]
    assert [time for time, _ in forces] == pytest.approx([0.8012134e-4, 0.1602427e-3])
    assert forces[0][1] == {1: (-250.0, 0.0, 0.0), 11: (250.0, 0.0, 1e-3)}
    assert forces[1][1][11] == (249.99, 0.0, 0.0)
    ((time, centre),) = histories["displacements", "CENTRE"]
    assert time == pytest.approx(0.8012134e-4)
    assert centre == {136: (0.0, 0.0, -2e-6)}


def test_a_dat_without_tables_has_no_histories(tmp_path):
    path = tmp_path / "job.dat"
    path.write_text("\n                        S T E P       1\n")
    assert read_printed_histories(path) == {}


FREE_VIBRATION_DAT = """
                        S T E P       1


                                INCREMENT    27


 displacements (vx,vy,vz) for set NALL and time  0.5048586E-04

         1  0.000000E+00  0.000000E+00  0.000000E+00
         2 -1.424290E-08 -4.150862E-09  9.966932E-04

 velocities (vx,vy,vz) for set NALL and time  0.5048586E-04

         1  0.000000E+00  0.000000E+00  0.000000E+00
         2 -3.101234E-04  1.000000E-05  1.952219E+01

                                INCREMENT    54


 displacements (vx,vy,vz) for set NALL and time  0.1009717E-03

         1  0.000000E+00  0.000000E+00  0.000000E+00
         2 -5.000000E-08 -1.000000E-08  1.900000E-03

 velocities (vx,vy,vz) for set NALL and time  0.1009717E-03

         1  0.000000E+00  0.000000E+00  0.000000E+00
         2 -1.000000E-04  2.000000E-05  1.700000E+01
"""


def test_displacement_and_velocity_histories_of_one_set_are_read_side_by_side(tmp_path):
    path = tmp_path / "free.dat"
    path.write_text(FREE_VIBRATION_DAT)

    histories = read_printed_histories(path)

    u, v = histories["displacements", "NALL"], histories["velocities", "NALL"]
    assert [t for t, _ in u] == [t for t, _ in v] == pytest.approx([0.5048586e-4, 0.1009717e-3])
    assert u[0][1][2] == (-1.42429e-8, -4.150862e-9, 9.966932e-4)
    assert v[0][1][2] == (-3.101234e-4, 1e-5, 19.52219)
    assert v[1][1] == {1: (0.0, 0.0, 0.0), 2: (-1e-4, 2e-5, 17.0)}


def test_values_with_a_three_digit_exponent_are_read_although_ccx_drops_the_e(tmp_path):
    path = tmp_path / "job.dat"
    path.write_text(
        " displacements (vx,vy,vz) for set NALL and time  0.1000000E-04\n\n"
        "         6 -1.214305-112 -2.728469E-08  4.070842E-03\n"
        "         7  3.500000+101  0.000000E+00  0.000000E+00\n"
    )

    ((_, values),) = read_printed_histories(path)["displacements", "NALL"]

    assert values[6] == pytest.approx((-1.214305e-112, -2.728469e-08, 4.070842e-03))
    assert values[7] == pytest.approx((3.5e101, 0.0, 0.0))


DROP_DAT = """
                                INCREMENT   138


 total force (fx,fy,fz) for set FIXED and time  0.2315222E-02

       -2.756562E-16  1.643079E-14  3.254182E+02

 total internal energy for set BALL and time  0.2315222E-02

        9.486891E+02

 relative contact displacement (slave node,normal,tang1,tang2) for all contact elements and \
time 0.2315222E-02

       287 -1.014921E-01  0.000000E+00  0.000000E+00
       295 -3.341571E-01  0.000000E+00  0.000000E+00

 velocities (vx,vy,vz) for set BALLN and time  0.2315222E-02

         1  0.000000E+00  0.000000E+00 -2.000000E+03
"""


def test_totals_and_contact_tables_are_read_beside_the_node_tables(tmp_path):
    path = tmp_path / "drop.dat"
    path.write_text(DROP_DAT)

    histories = read_printed_histories(path)

    ((time, force),) = histories["total force", "FIXED"]
    assert time == pytest.approx(0.2315222e-2)
    assert force == {TOTAL: (-2.756562e-16, 1.643079e-14, 325.4182)}
    ((_, energy),) = histories["total internal energy", "BALL"]
    assert energy == {TOTAL: (948.6891,)}
    ((_, gaps),) = histories["relative contact displacement", CONTACT_ELEMENTS]
    assert gaps == {287: (-0.1014921, 0.0, 0.0), 295: (-0.3341571, 0.0, 0.0)}
    ((_, velocities),) = histories["velocities", "BALLN"]
    assert velocities == {1: (0.0, 0.0, -2000.0)}

import pytest

from dat import read_printed_histories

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

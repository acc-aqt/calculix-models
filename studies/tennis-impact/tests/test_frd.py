import pytest

from frd import last_dataset, last_increment, read_frd_datasets

FRD = """\
    1C
    2C                             2                                     1
 -1         1-1.65000E+02 0.00000E+00 0.00000E+00
 -1         2 0.00000E+00 0.00000E+00 0.00000E+00
 -3
    1PSTEP                         1          58           1
  100CL  101 8.01213E-05           2                     1    1           1
 -4  DISP        4    1
 -5  D1          1    2    1    0
 -1         1 0.00000E+00 0.00000E+00 0.00000E+00
 -1         2 0.00000E+00 0.00000E+00-1.00000E-06
 -3
    1PSTEP                         2          58           1
  100CL  101 8.01213E-05           2                     1    1           1
 -4  FORC        4    1
 -5  F1          1    2    1    0
 -1         1-2.50000E+02 0.00000E+00 0.00000E+00
 -1         2 0.00000E+00 0.00000E+00 0.00000E+00
 -3
    1PSTEP                         3         116           1
  100CL  102 1.60243E-04           2                     1    2           1
 -4  DISP        4    1
 -1         1 0.00000E+00 0.00000E+00 0.00000E+00
 -1         2 0.00000E+00 0.00000E+00 2.00000E-06
 -3
    1PSTEP                         4         116           1
  100CL  102 1.60243E-04           2                     1    2           1
 -4  FORC        4    1
 -1         1-2.50010E+02 0.00000E+00 0.00000E+00
 -1         2 0.00000E+00 0.00000E+00 0.00000E+00
 -3
 9999
"""


@pytest.fixture
def datasets(tmp_path):
    path = tmp_path / "rest.frd"
    path.write_text(FRD)
    return read_frd_datasets(path)


def test_datasets_are_read_in_file_order_with_their_time_and_fixed_width_values(datasets):
    assert [d.name for d in datasets] == ["DISP", "FORC", "DISP", "FORC"]
    assert [d.time for d in datasets] == pytest.approx(
        [8.01213e-5, 8.01213e-5, 1.60243e-4, 1.60243e-4]
    )
    assert datasets[1].values[1] == (-250.0, 0.0, 0.0)
    assert datasets[2].values[2] == (0.0, 0.0, 2e-6)


def test_last_frame_is_picked_by_its_cgx_dataset_number(datasets):
    # cgx counts every dataset in the file: DISP 1, FORC 2, DISP 3, FORC 4.
    assert last_dataset(datasets, "DISP") == 3
    assert last_dataset(datasets, "FORC") == 4
    with pytest.raises(ValueError, match="STRESS"):
        last_dataset(datasets, "STRESS")


def test_last_increment_is_the_increment_of_the_last_written_frame(tmp_path):
    path = tmp_path / "rest.frd"
    path.write_text(FRD)

    assert last_increment(path) == 116


def test_a_frd_without_frames_has_no_last_increment(tmp_path):
    path = tmp_path / "empty.frd"
    path.write_text(FRD.split("    1PSTEP")[0] + " 9999\n")

    assert last_increment(path) is None

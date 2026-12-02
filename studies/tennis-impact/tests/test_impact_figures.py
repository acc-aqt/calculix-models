from impact_figures import draw_force_histories

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def test_force_histories_are_drawn_into_one_png(tmp_path):
    png = tmp_path / "figures" / "fig11-contact-force.png"
    centre = [(0.0, 0.0), (1e-3, 1500.0), (2e-3, 2000.0), (3e-3, 900.0), (4e-3, 0.0)]
    edge = [(0.0, 0.0), (1e-3, 2100.0), (2e-3, 2500.0), (3e-3, 0.0)]

    draw_force_histories([("centre (0, −7.3)", centre), ("edge (99, −7.3)", edge)], png)

    assert png.read_bytes().startswith(PNG_SIGNATURE)

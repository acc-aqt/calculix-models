import math

import matplotlib.image

from benchmark_parameters import MEDIUM, STRING_BED
from cor_map import draw_cor_map
from deck import generate_deck
from impact_deck import plan_grid


def synthetic_map(spacing):
    """A loss-corrected apparent COR falling away from the centre, at the grid's crossings."""
    bed = generate_deck(STRING_BED, MEDIUM)
    return bed, {
        bed.nodes[n][:2]: 0.9 - 1e-3 * math.hypot(*bed.nodes[n][:2])
        for n in plan_grid(MEDIUM, spacing=spacing)
    }


def test_map_is_a_png_of_the_whole_head(tmp_path):
    bed, values = synthetic_map(spacing=3)

    path = draw_cor_map(
        values, max(values, key=values.get), bed, STRING_BED.head, tmp_path / "figures" / "map.png"
    )

    image = matplotlib.image.imread(path)
    height, width = image.shape[:2]
    # The head is 330 × 248 mm, drawn wider than tall with room for the colour bar.
    assert width > height > 300


def test_a_grid_of_three_points_still_draws_a_map(tmp_path):
    bed, values = synthetic_map(spacing=5)

    path = draw_cor_map(values, (0.0, -7.29), bed, STRING_BED.head, tmp_path / "map.png")

    assert len(values) == 3
    assert path.stat().st_size > 0

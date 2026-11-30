import re
from pathlib import Path

BENCHMARK = Path(__file__).resolve().parent.parent
README = BENCHMARK / "README.md"
REPORT = BENCHMARK / "REPORT.md"


def level_tables(text: str) -> list[dict[str, dict[str, str]]]:
    """The cells of every table whose header starts with "Mesh level", by level and column."""
    lines = text.splitlines()
    tables = []
    for start, line in enumerate(lines):
        if not line.startswith("| Mesh level |"):
            continue
        header = [cell.strip() for cell in line.strip("|").split("|")]
        rows = {}
        for row in lines[start + 2 :]:
            if not row.startswith("|"):
                break
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            rows[cells[0]] = dict(zip(header, cells, strict=True))
        tables.append(rows)
    return tables


def test_results_quoted_in_the_readme_match_the_committed_report():
    (report,) = level_tables(REPORT.read_text())
    readme_tables = level_tables(README.read_text())

    quoted_columns = set()
    for table in readme_tables:
        assert set(table) == {"coarse", "medium", "fine"}
        for level, cells in table.items():
            quoted = {column: value for column, value in cells.items() if column != "Mesh level"}
            assert quoted == {column: report[level][column] for column in quoted}
            quoted_columns |= set(quoted)
    assert {"Δt (s)", "Δt_crit (s)", "k (N/mm)", "f (Hz)", "Energy drift (%)"} <= quoted_columns


def test_readme_links_the_adr_the_report_the_parent_issue_and_the_figures():
    text = README.read_text()
    targets = re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", text)
    local = [t for t in targets if not t.startswith("http")]

    assert "../../docs/adr/0005-string-bed-as-springa-chains.md" in local
    assert "REPORT.md" in local
    assert "FIGURES.md" in local
    assert any(t.startswith("figures/") and t.endswith(".png") for t in local)
    assert "https://github.com/acc-aqt/calculix-models/issues/39" in targets
    assert [t for t in local if not (BENCHMARK / t).exists()] == []


def test_figures_page_shows_both_stages_at_every_level_and_every_image_exists():
    text = (BENCHMARK / "FIGURES.md").read_text()
    images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)

    assert "## Stage 1: string bed" in text
    assert "## Stage 2: ball" in text
    assert {
        f"figures/fig{number}-{name}-{level}.png"
        for number, name in ((7, "ball"), (8, "squeeze"), (9, "drop"))
        for level in ("coarse", "medium", "fine")
    } <= set(images)
    assert [image for image in images if not (BENCHMARK / image).is_file()] == []

import re
from pathlib import Path

BENCHMARK = Path(__file__).resolve().parent.parent
README = BENCHMARK / "README.md"
REPORT = BENCHMARK / "REPORT.md"
STAGE_2_REPORT = BENCHMARK / "REPORT-stage2.md"
LEVELS = {"coarse", "medium", "fine"}


def level_tables(text: str) -> list[dict[str, dict[str, str]]]:
    """The cells of every table whose header starts with "Mesh level", by row and column.

    A row is keyed by its mesh level, or by its mesh level and run when the second column is
    "Run", as in "coarse squeeze".
    """
    lines = text.splitlines()
    tables = []
    for start, line in enumerate(lines):
        if not line.startswith("| Mesh level |"):
            continue
        header = [cell.strip() for cell in line.strip("|").split("|")]
        key_columns = 2 if header[1] == "Run" else 1
        rows = {}
        for row in lines[start + 2 :]:
            if not row.startswith("|"):
                break
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            rows[" ".join(cells[:key_columns])] = dict(zip(header, cells, strict=True))
        tables.append(rows)
    return tables


def _quotes(quoted: dict[str, dict[str, str]], report: dict[str, dict[str, str]]) -> bool:
    return set(quoted) == set(report) and all(
        report[key].get(column) == value
        for key, cells in quoted.items()
        for column, value in cells.items()
    )


def test_results_quoted_in_the_readme_match_the_committed_reports():
    reports = level_tables(REPORT.read_text()) + level_tables(STAGE_2_REPORT.read_text())
    readme_tables = level_tables(README.read_text())

    quoted_columns = set()
    for table in readme_tables:
        assert {key.split()[0] for key in table} == LEVELS
        assert any(_quotes(table, report) for report in reports), table
        quoted_columns |= {column for cells in table.values() for column in cells}
    assert {"Δt (s)", "Δt_crit (s)", "k (N/mm)", "f (Hz)", "Energy drift (%)"} <= quoted_columns
    assert {
        "Deformation at 80 N (mm)",
        "COR",
        "Contact time (ms)",
        "Peak contact force (N)",
        "Increments",
        "Wall time (s)",
    } <= quoted_columns


def test_readme_links_the_adr_the_report_the_parent_issue_and_the_figures():
    text = README.read_text()
    targets = re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", text)
    local = [t for t in targets if not t.startswith("http")]

    assert "../../docs/adr/0005-string-bed-as-springa-chains.md" in local
    assert "../../docs/adr/0006-lossless-calibrated-solid-ball.md" in local
    assert "REPORT.md" in local
    assert "REPORT-stage2.md" in local
    assert "FIGURES.md" in local
    assert any(t.startswith("figures/fig1-") for t in local)
    assert any(t.startswith(("figures/fig8-", "figures/fig9-")) for t in local)
    assert "https://github.com/acc-aqt/calculix-models/issues/39" in targets
    assert "https://github.com/acc-aqt/calculix-models/issues/50" in targets
    assert [t for t in local if not (BENCHMARK / t).exists()] == []


def test_figures_page_shows_both_stages_at_every_level_and_every_image_exists():
    text = (BENCHMARK / "FIGURES.md").read_text()
    images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)

    assert "## Stage 1: string bed" in text
    assert "## Stage 2: ball" in text
    assert "[REPORT-stage2.md](REPORT-stage2.md)" in text
    assert {
        f"figures/fig{number}-{name}-{level}.png"
        for number, name in ((7, "ball"), (8, "squeeze"), (9, "drop"))
        for level in ("coarse", "medium", "fine")
    } <= set(images)
    assert [image for image in images if not (BENCHMARK / image).is_file()] == []

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
TIERS = ("benchmarks", "studies")
BENCHMARKS = TIERS[0]


def table_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip("|").split("|")]


def link_targets(text: str) -> list[str]:
    """Every Markdown link and image target, without its #fragment."""
    return re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text)


def table_rows_by_model(text: str) -> dict[str, list[str]]:
    """The cells of every table row that links a model folder, keyed by tier/folder."""
    rows = {}
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        for target in link_targets(line):
            match = re.match(rf"((?:{'|'.join(TIERS)})/[^/]+)", target)
            if match:
                rows[match.group(1)] = table_cells(line)
    return rows


def model_folders() -> set[str]:
    return {
        f"{tier}/{folder.name}"
        for tier in TIERS
        for folder in (ROOT / tier).iterdir()
        if (folder / "README.md").is_file()
    }


def test_the_tables_link_exactly_the_model_folders():
    assert set(table_rows_by_model(README.read_text())) == model_folders()


def fine_level_errors(report: str) -> list[float]:
    """Every error column of the fine mesh level, across the report's mesh-level tables."""
    lines = report.splitlines()
    errors = []
    for start, line in enumerate(lines):
        if not line.startswith("| Mesh level |"):
            continue
        header = table_cells(line)
        for row in lines[start + 2 :]:
            if not row.startswith("|"):
                break
            cells = table_cells(row)
            if cells[0].split()[0] == "fine":
                errors += [
                    float(value)
                    for column, value in zip(header, cells, strict=True)
                    if column.startswith("Error")
                ]
    return errors


def quoted_percentages(cell: str) -> list[float]:
    return [float(n.replace("−", "-")) for n in re.findall(r"([+\-−]?\d+(?:\.\d+)?)\s*%", cell)]


def test_every_headline_error_matches_the_fine_level_of_the_committed_report():
    rows = table_rows_by_model(README.read_text())

    for model in sorted(m for m in model_folders() if m.startswith(f"{BENCHMARKS}/")):
        reported = fine_level_errors((ROOT / model / "REPORT.md").read_text())
        quoted = [value for cell in rows[model] for value in quoted_percentages(cell)]
        assert quoted, model
        assert [value for value in quoted if value not in reported] == [], model


def test_every_local_link_in_the_readme_resolves():
    local = [t for t in link_targets(README.read_text()) if not t.startswith("http")]

    assert local
    assert [t for t in local if not (ROOT / t).exists()] == []

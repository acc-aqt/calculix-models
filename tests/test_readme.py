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


HEADLINE_ERROR_COLUMNS = {
    "benchmarks/ibeam-cantilever": {
        "δ": "Error vs Timoshenko (%)",
        "σ_xx": "Error (%) of σ_xx top (MPa)",
    },
    "benchmarks/tube-cantilever": {
        "δ": "Error vs δ_T (%)",
        "σ_xx": "Error (%) of σ fit top (MPa)",
    },
    "benchmarks/ibeam-torsion": {
        "φ(L)": "Error vs Vlasov (%)",
        "σ_w": "Error (%) of σ_w top −z (MPa)",
    },
    "benchmarks/le10-thick-plate": {
        "σ_yy(D)": "Error (%) of σ_yy(D) (MPa)",
    },
}
"""The REPORT.md error column behind each quantity a benchmark's README headline quotes."""


def fine_level_errors(report: str) -> dict[str, float]:
    """The fine mesh level's error columns, across the report's mesh-level tables.

    A column headed just "Error (%)" is named after the quantity column before it.
    """
    lines = report.splitlines()
    errors = {}
    for start, line in enumerate(lines):
        if not line.startswith("| Mesh level |"):
            continue
        header = table_cells(line)
        for row in lines[start + 2 :]:
            if not row.startswith("|"):
                break
            cells = table_cells(row)
            if cells[0].split()[0] != "fine":
                continue
            for index, (column, value) in enumerate(zip(header, cells, strict=True)):
                if column == "Error (%)":
                    errors[f"{column} of {header[index - 1]}"] = float(value)
                elif column.startswith("Error"):
                    errors[column] = float(value)
    return errors


def quoted_errors(cells: list[str]) -> dict[str, float]:
    """Each quantity symbol quoted with a percentage, such as "δ -0.035 %", and its value."""
    return {
        symbol: float(value.replace("−", "-"))
        for cell in cells
        for symbol, value in re.findall(r"(\S+) ([+\-−]?\d+(?:\.\d+)?) %", cell)
    }


def test_every_benchmark_has_its_headline_error_columns_stated():
    assert set(HEADLINE_ERROR_COLUMNS) == {
        m for m in model_folders() if m.startswith(f"{BENCHMARKS}/")
    }


def test_every_headline_error_matches_its_column_at_the_fine_level_of_the_committed_report():
    rows = table_rows_by_model(README.read_text())

    for model, columns in HEADLINE_ERROR_COLUMNS.items():
        reported = fine_level_errors((ROOT / model / "REPORT.md").read_text())
        expected = {symbol: reported[column] for symbol, column in columns.items()}
        assert quoted_errors(rows[model]) == expected, model


def test_every_local_link_in_the_readme_resolves():
    local = [t for t in link_targets(README.read_text()) if not t.startswith("http")]

    assert local
    assert [t for t in local if not (ROOT / t).exists()] == []

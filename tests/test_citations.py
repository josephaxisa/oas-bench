from pathlib import Path

from oas_conformance.cases import Case, Citation
from oas_conformance.citations import missing_quotes, normalize


def test_normalize_reduces_markdown_to_text() -> None:
    source = 'A <a name="x"></a>unique [name](#p) and `in`, **not** _here_ or snake_case.\n  End.'

    assert normalize(source) == "A unique name and in, not here or snake_case. End."


def test_reports_quotes_missing_from_the_cached_text(tmp_path: Path) -> None:
    (tmp_path / "3.1.1.md").write_text("The [Schema Object](#s) allows `$ref`.")
    case = Case(
        "res-001-a",
        "resolve",
        "t",
        "r",
        "normative",
        "3.1.1",
        (Citation("s", "The Schema Object allows $ref."), Citation("s", "Something else.")),
        Path("."),
    )

    assert list(missing_quotes([case], tmp_path)) == ["res-001-a: not found in OAS 3.1.1: 'Something else.'"]

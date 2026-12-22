"""What `README.md` must say (tram-departures.spec.md)."""

from __future__ import annotations

from tests.conftest import REPO_ROOT


# TRAM-AC38, AC 17: the data's licence (CC BY 4.0) asks for the source to be named.
def test_the_readme_names_the_source_of_the_tram_data() -> None:
    paragraphs = (REPO_ROOT / "README.md").read_text(encoding="utf-8").split("\n\n")

    credit = " ".join(paragraph for paragraph in paragraphs if "ZTP Kraków" in paragraph)

    assert "timetable" in credit
    assert "live feed" in credit
    assert "CC BY 4.0" in credit

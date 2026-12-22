"""What `README.md` must say (tram-departures.spec.md, overview.spec.md)."""

from __future__ import annotations

from tests.conftest import REPO_ROOT


# TRAM-AC38, AC 17: the data's licence (CC BY 4.0) asks for the source to be named.
def test_the_readme_names_the_source_of_the_tram_data() -> None:
    paragraphs = (REPO_ROOT / "README.md").read_text(encoding="utf-8").split("\n\n")

    credit = " ".join(paragraph for paragraph in paragraphs if "ZTP Kraków" in paragraph)

    assert "timetable" in credit
    assert "live feed" in credit
    assert "CC BY 4.0" in credit


# SYS-AC5, AC 13
def test_one_section_of_the_readme_shows_tram_questions_and_evaluations() -> None:
    sections = (REPO_ROOT / "README.md").read_text(encoding="utf-8").split("\n## ")

    def shows_all(section: str) -> bool:
        lines = section.splitlines()
        return (
            any("homespeaker ask" in line and "tram" in line for line in lines)
            and any("homespeaker eval" in line and "--compare" not in line for line in lines)
            and any("homespeaker eval --compare" in line for line in lines)
        )

    assert any(shows_all(section) for section in sections)

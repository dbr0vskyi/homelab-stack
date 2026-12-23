"""What `README.md` and the setup guide must say.

See tram-departures.spec.md, weather-forecast.spec.md and overview.spec.md.
"""

from __future__ import annotations

from tests.conftest import REPO_ROOT


def _paragraphs_with(document: str, word: str) -> str:
    paragraphs = (REPO_ROOT / document).read_text(encoding="utf-8").split("\n\n")
    return " ".join(paragraph for paragraph in paragraphs if word in paragraph)


# FCST-AC12, AC 10: the licence of both sources asks for them to be named.
def test_the_readme_names_the_sources_of_the_weather() -> None:
    forecast = _paragraphs_with("README.md", "Open-Meteo")
    places = _paragraphs_with("README.md", "GeoNames")

    assert "(https://open-meteo.com/)" in forecast
    assert "CC BY 4.0" in forecast
    assert "CC BY 4.0" in places


# FCST-AC14, AC 10
def test_the_readme_and_the_setup_guide_say_what_the_home_position_is_for() -> None:
    readme = _paragraphs_with("README.md", "SPEAKER_HOME_POSITION")
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")
    rows = [line for line in guide.splitlines() if line.startswith("| `SPEAKER_HOME_POSITION`")]

    assert "weather" in readme
    assert "no place" in readme
    assert len(rows) == 1
    for words in ("weather", "no place is named", "latitude", "longitude", "comma"):
        assert words in rows[0]
    for source in ("Open-Meteo", "GeoNames"):
        assert "CC BY 4.0" in _paragraphs_with("docs/setup-guide.md", source)
    assert "setup.sh volumes" in _paragraphs_with("docs/setup-guide.md", "older `.env`")


# FCST-AC16, AC 3
def test_the_setup_guide_says_that_open_meteo_gets_the_exact_position() -> None:
    guide = _paragraphs_with("docs/setup-guide.md", "position")

    for words in (
        "Open-Meteo gets the exact position",
        "each request for the weather at home",
        "may keep coordinates in its server logs",
        "up to 90 days",
    ):
        assert words in guide

    for document in ("docs/setup-guide.md", "README.md"):
        assert "one decimal" not in (REPO_ROOT / document).read_text(encoding="utf-8")
        about_the_position = _paragraphs_with(document, "position") + _paragraphs_with(
            document, "SPEAKER_HOME_POSITION"
        )
        assert "rounded" not in about_the_position.replace("unrounded", "")


# POS-AC18
def test_the_setup_guide_names_the_command_that_sets_the_home_position() -> None:
    setting = _paragraphs_with("docs/setup-guide.md", "SPEAKER_HOME_POSITION")

    assert "./scripts/setup.sh position" in setting


# TRAM-AC38, AC 17: the data's licence (CC BY 4.0) asks for the source to be named.
def test_the_readme_names_the_source_of_the_tram_data() -> None:
    paragraphs = (REPO_ROOT / "README.md").read_text(encoding="utf-8").split("\n\n")

    credit = " ".join(paragraph for paragraph in paragraphs if "ZTP Kraków" in paragraph)

    assert "timetable" in credit
    assert "live feed" in credit
    assert "CC BY 4.0" in credit


def _section(document: str, heading: str) -> str:
    """The text under a `## ` heading, up to the next one."""
    text = (REPO_ROOT / document).read_text(encoding="utf-8")
    return text.split(f"\n## {heading}\n")[1].split("\n## ")[0]


# The sections that say how the speaker answers.
def _speaker_sections() -> list[str]:
    return [
        _section("README.md", "Voice gateway"),
        _section("docs/setup-guide.md", "The voice gateway"),
        _section("docs/speaker-guide.md", "5. Using the speaker"),
    ]


# HAND-AC18, AC 12
def test_the_documents_say_what_is_handed_over_where_it_goes_and_what_it_costs() -> None:
    for section in _speaker_sections():
        for words in (
            "handed over",
            "current information",
            "brain",
            "web",
            "3 to 4 cents",
            "0.1 cent",
        ):
            assert words in section


# HAND-AC19, AC 12
def test_the_documents_say_what_the_sum_from_the_journal_leaves_out() -> None:
    for section in _speaker_sections():
        for words in ("journal", "leaves out", "pending", "cancelled"):
            assert words in section


# SYS-AC6, AC 13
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

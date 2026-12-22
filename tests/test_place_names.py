"""The repository's list of place names that speech-to-text gets as hints."""

from pathlib import Path

PLACE_NAMES = Path(__file__).parents[1] / "src" / "homespeaker" / "place_names.txt"


def test_repository_list_holds_the_places_the_owner_asks_about() -> None:
    # AC 13: one name per line; `#` comments and blank lines are not names.
    lines = (line.strip() for line in PLACE_NAMES.read_text(encoding="utf-8").splitlines())
    names = {line for line in lines if line and not line.startswith("#")}

    assert names >= {"Salwator", "Rondo Mogilskie", "Bronowice"}

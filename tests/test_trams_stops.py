"""Finding a stop by its name (`homespeaker.trams.stops`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from homespeaker.cli import main
from homespeaker.trams.stops import UnknownStopError, find_stop, fold
from homespeaker.trams.timetable import TIMETABLE_URL
from tests.fake_feeds import FakeWeb, timetable_zip

STOPS = [
    ("1", "Łagiewniki"),
    ("2", "Mały Płaszów"),
    ("3", "Bronowice"),
    ("4", "Bronowice Małe"),
    ("5", "Czerwone Maki P+R"),
    ("6", "Dworzec Główny Tunel"),
    ("7", "Dworzec Główny Zachód"),
    ("8", "Święty Wawrzyniec"),
    ("9", "SWIETY WAWRZYNIEC"),
]


def refused(asked: str, stops: list[tuple[str, str]] = STOPS) -> tuple[str, ...]:
    with pytest.raises(UnknownStopError) as raised:
        find_stop(asked, stops)
    assert raised.value.asked == asked
    return raised.value.stop_names


def test_fold_drops_case_diacritics_and_extra_spaces() -> None:
    assert fold("  ŁAGIEWNIKI   Święty ") == "lagiewniki swiety"


@pytest.mark.parametrize(
    ("asked", "platforms"),
    [
        ("lagiewniki", ["1"]),
        ("MALY PLASZOW", ["2"]),
        ("  mały   płaszów ", ["2"]),
        ("swiet", ["8", "9"]),  # a part of a name that has diacritics
    ],
)
# TRAM-AC2, AC 3
def test_case_diacritics_and_spaces_do_not_matter(asked: str, platforms: list[str]) -> None:
    assert find_stop(asked, STOPS) == platforms


# TRAM-B2: names that differ only in case or diacritics are one stop.
def test_platforms_of_one_name_are_one_stop() -> None:
    assert sorted(find_stop("swiety wawrzyniec", STOPS)) == ["8", "9"]


# TRAM-AC3
def test_whole_name_wins_over_a_longer_one() -> None:
    assert find_stop("bronowice", STOPS) == ["3"]


# TRAM-AC4
def test_only_containing_name_is_chosen() -> None:
    assert find_stop("maki", STOPS) == ["5"]


# TRAM-B4: several names contain the text.
def test_text_in_several_names_is_refused_with_them() -> None:
    assert refused("dworzec glowny") == ("Dworzec Główny Tunel", "Dworzec Główny Zachód")


# TRAM-AC39, AC 4: the long names come first in the alphabet and are not the closest.
def test_the_five_closest_of_the_containing_names_are_given() -> None:
    names = [
        "Plac Bohaterów Getta",
        "Plac Centralny im. R.Reagana",
        "Plac Żółty",
        "Plac Cichy",
        "Plac Ładny",
        "Plac Dobry",
        "Plac Zacny",
    ]
    stops = [(str(number), name) for number, name in enumerate(names)]

    assert refused("plac", stops) == (
        "Plac Cichy",
        "Plac Dobry",
        "Plac Ładny",
        "Plac Zacny",
        "Plac Żółty",
    )


# TRAM-AC6, AC 4
def test_misspelled_name_gets_close_names(
    monkeypatch: pytest.MonkeyPatch, clean_env: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    names = refused("lagiewnicki")

    assert names[0] == "Łagiewniki"
    assert len(names) <= 3

    # The command prints those names and exits 2.
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    FakeWeb(monkeypatch).answers[TIMETABLE_URL] = timetable_zip(
        stops=STOPS,
        routes=[("4", "4")],
        trips=[("t1", "4", "daily", "Bronowice")],
        stop_times=[("t1", "10:00:00", "10:00:00", "1", 1)],
        calendar=[("daily", "1111111", "20260101", "20271231")],
    )

    code = main(["trams", "next", "lagiewnicki"])

    assert code == 2
    assert capsys.readouterr().err.splitlines()[1:] == [f"  {name}" for name in names]


# The names are the city's own, of December 2026, when no stop held "Bronowice".
CITY = [
    (name, name)
    for name in (
        "Czerwone Maki P+R",
        "Kurdwanów P+R",
        "Mistrzejowice",
        "Ogród Doświadczeń",
        "Rondo Mogilskie",
        "Rondo Piastowskie",
        "Rzemieślnicza",
        "Teatr Bagatela",
        "Turowicza",
        "Wańkowicza",
        "Wawel",
    )
]


@pytest.mark.parametrize(
    ("asked", "stops"),
    [("Hogwarts", CITY), ("kalinowa", [("1", "Wierzbowa"), ("2", "Brzezina")])],
)
# TRAM-AC46
def test_a_name_like_no_stop_gets_no_suggestion(asked: str, stops: list[tuple[str, str]]) -> None:
    assert refused(asked, stops) == ()


@pytest.mark.parametrize(
    ("asked", "stop"),
    [
        ("Vavel", "Wawel"),
        ("vah vel", "Wawel"),
        ("Rondo Mogilska", "Rondo Mogilskie"),
        ("Chervone Maki", "Czerwone Maki P+R"),
        ("Bagatella", "Teatr Bagatela"),  # like a part of the name
        ("Kurdvanov", "Kurdwanów P+R"),
    ],
)
# TRAM-AC6: names as speech-to-text may write them.
def test_a_misheard_name_gets_its_stop_first(asked: str, stop: str) -> None:
    assert refused(asked, CITY)[0] == stop


# TRAM-AC52 (TRAM-B40), AC 3: without its space and with `w` read as `v` it is the name.
def test_a_split_name_written_with_v_is_offered_its_stop() -> None:
    stops = [("1", "Wierzbowa"), ("2", "Brzezina")]

    assert refused("vierz bova", stops) == ("Wierzbowa",)


# TRAM-AC53 (TRAM-B40), AC 3: like the second word, not like the whole name.
def test_a_name_like_one_word_of_a_stop_name_is_offered_it() -> None:
    stops = [("1", "Stara Brzozowa Olszyna"), ("2", "Brzezina")]

    assert refused("olszina", stops) == ("Stara Brzozowa Olszyna",)


# TRAM-AC54 (TRAM-B41), AC 3: likenesses by spelling of 0.7, 0.6 and 0.2; by sound
# the last is below 0.55 too.
def test_a_name_is_offered_from_a_likeness_of_0_55() -> None:
    stops = [("1", "Abklmnoprs"), ("2", "Abcdefklmn"), ("3", "Abcdefgklm")]

    assert refused("abcdefgxyz", stops) == ("Abcdefgklm", "Abcdefklmn")


# TRAM-AC6: at most 3, the closest first.
def test_three_of_the_similar_names_are_given() -> None:
    names = ["Łagiewniki", *(f"Łagiewniki {letter}" for letter in "ABCDEF")]

    suggested = refused("lagiewnicki", [(name, name) for name in names])

    assert suggested == tuple(names[:3])


@pytest.mark.parametrize(
    ("asked", "name", "likeness"),
    [("vovil", "Wawel", 0.76), ("olshina", "Stara Olszyna", 1.0)],
)
# STOP-AC2 (STOP-B1)
def test_likeness_by_sound_weighs_the_consonants(asked: str, name: str, likeness: float) -> None:
    from homespeaker.trams.stops import sound_likeness

    assert sound_likeness(asked, name) == pytest.approx(likeness)


@pytest.mark.parametrize(
    ("asked", "name", "likeness"),
    [
        ("mali plasov", "Mały Płaszów", 1.0),
        ("cervone maki pr", "Czerwone Maki P+R", 1.0),
        ("+", "Wawel", 0.0),  # no letter or digit to compare
        ("+", "+", 0.0),
    ],
)
# STOP-AC3 (STOP-B2)
def test_letters_that_sound_alike_are_written_alike(asked: str, name: str, likeness: float) -> None:
    from homespeaker.trams.stops import sound_likeness

    assert sound_likeness(asked, name) == pytest.approx(likeness)


@pytest.mark.parametrize(
    ("asked", "name"), [("plak", "Plac"), ("karna", "czarna"), ("vila", "willa")]
)
# STOP-AC4 (STOP-B3)
def test_a_hard_c_is_k_and_a_repeated_letter_is_one(asked: str, name: str) -> None:
    from homespeaker.trams.stops import sound_likeness

    assert sound_likeness(asked, name) == pytest.approx(1.0)


# STOP-AC1 (STOP-B1, TRAM-B41): below 0.55 by spelling, the same by sound.
def test_a_name_that_only_sounds_like_a_stop_is_offered_it() -> None:
    stops = [("1", "Quox"), ("2", "Brzezina")]

    assert refused("kwoks", stops) == ("Quox",)


@pytest.mark.parametrize(
    ("asked", "names", "stop"),
    [
        ("brzoz", ["Zabrzozie", "Pod Brzozami"], "2"),  # after a space
        ("gaj", ["Rozgajnik", "Kolonia-Gaje"], "2"),  # after a sign
    ],
)
# STOP-AC5, AC 10
def test_only_the_start_of_a_word_selects_a_stop(asked: str, names: list[str], stop: str) -> None:
    stops = [(str(number), name) for number, name in enumerate(names, start=1)]

    assert find_stop(asked, stops) == [stop]


# STOP-AC5, AC 10
def test_a_text_inside_a_word_is_compared_by_likeness() -> None:
    with pytest.raises(UnknownStopError) as raised:
        find_stop("szyna", [("1", "Stara Olszyna")])

    assert [name for name, _ in raised.value.by_spelling] == ["Stara Olszyna"]


# STOP-AC6, AC 10
def test_only_names_holding_the_text_at_a_word_start_are_offered() -> None:
    names = ["Brzozowa", "Pod Brzozami", "Zabrzozie"]

    offered = refused("brzoz", [(name, name) for name in names])

    assert sorted(offered) == ["Brzozowa", "Pod Brzozami"]


# TRAM-B4: an empty name is contained in every name.
def test_empty_name_is_refused_with_the_first_names() -> None:
    assert len(refused("")) == 5
    assert find_stop("", [("1", "Bronowice")]) == ["1"]

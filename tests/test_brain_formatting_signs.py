"""The removal of formatting signs (docs/specs/brain-formatting-signs.spec.md)."""

from __future__ import annotations

import pytest

from homespeaker.brain.formatting_signs import without_formatting_signs


# BSIGN-AC3, AC 3
@pytest.mark.parametrize(
    "text",
    [
        "https://example.org/a_b/_c_",
        "https://example.org/s?q=*new*",
        "See www.example.org/_a_?q=*b* today",
        "See example.org/_a_?q=*b* today",
        "- 5 * 6 is thirty",
        "* a list item",
        "2*3*4",
        "#home",
        "#garden",
        "room # four",
        "*",
        "**word*",
        "****word****",
        "**very\ncold**",
        "[a link](https://example.org/a_b)",
        "| a | b |",
        "> a quotation",
        "~~~\ncode\n~~~",
        "```",
        "  # a heading sign after spaces",
        pytest.param("a * b _ c ` " * 5_000, id="many lone signs"),
        pytest.param("*(" * 20_000 + " x", id="many signs that could open"),
        pytest.param("_a" * 20_000, id="many underscores in one word"),
        pytest.param("https://example.org/" + "*." * 20_000, id="many signs in one address"),
    ],
)
def test_what_is_no_formatting_sign_stays(text: str) -> None:
    assert without_formatting_signs(text) == text


# BSIGN-AC3, AC 3
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("**https://example.org/page**", "https://example.org/page"),
        ("_example.org/page_", "example.org/page"),
        ("#### Prices", "Prices"),
        ("## ## x", "x"),
        ("It is **open** _today_, see `note`.", "It is open today, see note."),
        ("**_x_**", "x"),
        ("\n  *a*  \n\n", "\n  a  \n\n"),
    ],
)
def test_heading_signs_and_pairs_are_taken_out(text: str, expected: str) -> None:
    assert without_formatting_signs(text) == expected


# BSIGN-AC4
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("max_words", "max_words"),
        ("__main__", "__main__"),
        ("_soon_", "soon"),
        ("__very soon__", "very soon"),
    ],
)
def test_underscores_of_a_name_of_code_stay(text: str, expected: str) -> None:
    assert without_formatting_signs(text) == expected

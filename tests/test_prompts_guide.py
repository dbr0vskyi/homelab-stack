"""What the guide to prompts, `docs/prompts-guide.md`, must say. See prompts.spec.md."""

from __future__ import annotations

from tests.conftest import REPO_ROOT


def _guide() -> str:
    """The guide with its lines joined, so that a wrapped sentence is still found."""
    text = (REPO_ROOT / "docs/prompts-guide.md").read_text(encoding="utf-8")
    return " ".join(text.split())


# PRM-AC21, AC 10
def test_the_guide_explains_versioned_prompts_and_links_the_standards() -> None:
    guide = _guide()

    for words in (
        "like code",
        "made from the text",
        "What a prompt registry is",
        "has none",
        "prompts-stay-in-git-without-a-registry.adr.md",
        "(https://openinf.dev/spec/attributes/semantic-conventions.html)",
        "(https://yaml.org/spec/1.2.2/)",
        "(https://csrc.nist.gov/pubs/fips/180-4/upd1/final)",
    ):
        assert words in guide


# PRM-AC22, AC 10
def test_the_guide_says_what_a_trace_shows_and_how_to_compare_and_change() -> None:
    guide = _guide()

    for words in (
        "prompt.id",
        "llm.prompt_template.version",
        "metadata.prompts",
        "metadata['prompts']",
        "uv run homespeaker prompts",
        "make check",
        "git commit",
        "build gateway",
        "build telegram",
        "build brain",
        "--force-recreate gateway",
        "--force-recreate telegram",
        "--force-recreate brain",
    ):
        assert words in guide


# PRM-AC22
def test_the_guide_says_how_the_reading_prompt_is_seen_and_measured() -> None:
    guide = _guide()

    for words in (
        "`conversation-reading` shows in no trace",
        "`homespeaker reading-eval` measures `conversation-reading`",
    ):
        assert words in guide

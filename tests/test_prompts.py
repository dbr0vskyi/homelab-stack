"""Tests of the prompts (docs/specs/prompts.spec.md)."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path

import pytest
import yaml
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, cli, prompts, tracing
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.web_addresses import WebText
from homespeaker.gateway.turn import APOLOGY
from homespeaker.settings import Settings
from tests.fake_claude_brain import FakeClaude as FakeBrainClaude
from tests.fake_claude_brain import brain, reply
from tests.fake_device import gateway, tone
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import PHOENIX_KEY
from tests.test_unanswered_notes import asked, rig_with

# Each prompt of the home with the setting that chooses its model (PRM-B1, PRM-B2).
HOME_PROMPTS = {
    "voice-agent": "SPEAKER_LLM_MODEL",
    "chat-agent": "SPEAKER_BRAIN_MODEL",
    "chat-tasks": "SPEAKER_BRAIN_MODEL",
    "background-task": "SPEAKER_BRAIN_MODEL",
    "researcher": "SPEAKER_RESEARCHER_MODEL",
    "voice-research": "SPEAKER_BRAIN_MODEL",
    "answer-check": "SPEAKER_LLM_MODEL",
    "conversation-reading": "SPEAKER_LLM_MODEL",  # PRM-AC3, AC 4
    "judge-helpful": "SPEAKER_JUDGE_MODEL",
    "judge-grounded": "SPEAKER_JUDGE_MODEL",
    "judge-tone": "SPEAKER_JUDGE_MODEL",
}
FIELDS = ("name", "purpose", "used_by", "model_setting")
QUESTION = "What time is it?"


def front_matter(**changes: object) -> str:
    """A front matter block of the four fields. A field given as `None` is left out."""
    fields: dict[str, object] = {
        "name": "one",
        "purpose": "Says something",
        "used_by": "a test",
        "model_setting": "SPEAKER_LLM_MODEL",
    } | changes
    block = yaml.safe_dump({k: v for k, v in fields.items() if v is not None}, sort_keys=False)
    return f"---\n{block}---\n"


def put(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode())
    return path


def use_tree(monkeypatch: pytest.MonkeyPatch, root: Path, files: dict[str, str]) -> None:
    """Make `root` the package whose prompts are `files`, name to path below it."""
    monkeypatch.setattr(prompts, "ROOT", root)
    monkeypatch.setattr(prompts, "FILES", files)


def redirect(monkeypatch: pytest.MonkeyPatch, name: str, path: Path) -> None:
    monkeypatch.setitem(prompts.FILES, name, str(path))


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# PRM-AC1, PRM-AC2, PRM-AC3, PRM-AC4, AC 1
@pytest.mark.parametrize(("name", "setting"), HOME_PROMPTS.items())
def test_each_prompt_of_the_home_says_what_it_is(name: str, setting: str) -> None:
    content = (prompts.ROOT / prompts.FILES[name]).read_text(encoding="utf-8")
    assert content.startswith("---\n")
    block, closed, text = content.removeprefix("---\n").partition("\n---\n")
    assert closed
    fields = yaml.safe_load(block)
    assert set(fields) == set(FIELDS)
    assert (fields["name"], fields["model_setting"]) == (name, setting)

    prompt = prompts.load(name)

    assert (prompt.name, prompt.text) == (name, text)
    assert (prompt.fingerprint, prompt.version) == (sha256(text), sha256(text)[:12])
    assert {field: getattr(prompt.metadata, field) for field in FIELDS} == fields


# PRM-AC5 (the half of `load`), PRM-AC6, AC 1
@pytest.mark.parametrize(
    ("content", "text"),
    [
        (front_matter() + "Say it.\n---\nAnd this.\n", "Say it.\n---\nAnd this.\n"),
        (front_matter() + "\nAfter an empty line.", "\nAfter an empty line."),
        ((front_matter() + "Two\nlines.\n").replace("\n", "\r\n"), "Two\nlines.\n"),
        ("\ufeff" + front_matter() + "Marked.\n", "Marked.\n"),
        ("Prose first.\n---\nname: one\n---\n", "Prose first.\n---\nname: one\n---\n"),
        ("--- \nno block\n", "--- \nno block\n"),
    ],
    ids=["a rule in the text", "empty line", "CRLF", "byte order mark", "no block", "not ---"],
)
def test_the_text_is_what_follows_the_front_matter(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, content: str, text: str
) -> None:
    put(tmp_path / "another" / "folder" / "one.md", content)
    use_tree(monkeypatch, tmp_path, {"one": "another/folder/one.md"})

    assert prompts.load("one").text == text


# PRM-AC8, PRM-AC9, AC 3
def test_the_version_is_made_from_the_text_alone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = put(tmp_path / "one.md", front_matter() + "Zażółć.\n")
    use_tree(monkeypatch, tmp_path, {"one": "one.md"})

    first = prompts.load("one")
    assert first.fingerprint == sha256("Zażółć.\n")
    assert len(first.fingerprint) == 64
    assert first.version == first.fingerprint[:12]

    put(path, front_matter(purpose="Says something else") + "Zażółć.\n")
    assert prompts.load("one").version == first.version

    put(path, front_matter() + "Zażółć!\n")
    assert prompts.load("one").version != first.version


# PRM-B1, AC 11 (DEV-B1)
def test_the_prompts_of_the_repository_have_no_problem() -> None:
    assert prompts.problems() == []


GOOD = front_matter(name="one") + "Text.\n"


# PRM-AC16, PRM-AC17, PRM-AC18
@pytest.mark.parametrize(
    ("files", "wrong", "content"),
    [
        ({"two": "two.md"}, "two.md", None),
        ({}, "sub/two.md", front_matter(name="two")),
        ({"two": "two.md"}, "two.md", "No block.\n"),
        ({"two": "two.md"}, "two.md", "---\nname: two\n"),
        ({"two": "two.md"}, "two.md", "---\n- two\n---\n"),
        ({"two": "two.md"}, "two.md", "---\nname: [two\n---\n"),
        ({"two": "two.md"}, "two.md", front_matter(name="two", used_by=None)),
        ({"two": "two.md"}, "two.md", front_matter(name="two", purpose="  ")),
        ({"two": "two.md"}, "two.md", front_matter(name="two", purpose=3)),
        ({"two": "two.md"}, "two.md", front_matter(name="two", score=1)),
        ({"voice,check": "two.md"}, "two.md", front_matter(name="voice,check")),
        ({"follow-up": "two.md"}, "two.md", front_matter(name="follow-up")),
        ({"two": "two.md"}, "two.md", front_matter(name="other")),
        ({"two": "two.md"}, "two.md", front_matter(name="two", model_setting="SPEAKER_TIMEZONE")),
    ],
    ids=[
        "missing file",
        "not registered",
        "no block",
        "unclosed block",
        "not a mapping",
        "not YAML",
        "field missing",
        "field blank",
        "field no string",
        "further field",
        "comma in the name",
        "name of an added line",
        "name not as registered",
        "no model's setting",
    ],
)
def test_wrong_front_matter_is_found(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    files: dict[str, str],
    wrong: str,
    content: str | None,
) -> None:
    put(tmp_path / "one.md", GOOD)
    put(tmp_path / "notes.md", "# Not a prompt\n")
    use_tree(monkeypatch, tmp_path, {"one": "one.md"})
    assert prompts.problems() == []

    use_tree(monkeypatch, tmp_path, {"one": "one.md"} | files)
    if content is not None:
        put(tmp_path / wrong, content)

    found = prompts.problems()

    assert any(line.startswith(str(tmp_path / wrong)) for line in found)
    # Each line names a file.
    assert all(line.startswith(str(tmp_path)) and "\n" not in line for line in found)


# PRM-AC17
def test_a_name_that_two_prompts_have_is_found_at_both_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    one = put(tmp_path / "one.md", GOOD)
    two = put(tmp_path / "two.md", GOOD)
    use_tree(monkeypatch, tmp_path, {"one": "one.md", "two": "two.md"})

    found = prompts.problems()

    # `one.md` is right in itself, so what is said of it is about the taken name.
    # `two.md` also has a name other than its key, so it must be told the same too.
    [taken] = [line.removeprefix(f"{one}: ") for line in found if line.startswith(f"{one}: ")]
    assert f"{two}: {taken}" in found


@pytest.fixture
def keys(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The keys of a turn that is traced, and Phoenix replaced."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    return clean_env


@pytest.fixture
def exported(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    return exporter


# PRM-AC11, PRM-AC14, AC 9
@pytest.mark.usefixtures("exported")
@pytest.mark.parametrize("content", [None, "---\nname: voice-agent\n"], ids=["missing", "unclosed"])
def test_a_spoken_question_fails_when_the_voice_prompt_cannot_be_read(
    keys: Path, monkeypatch: pytest.MonkeyPatch, content: str | None
) -> None:
    path = keys / "voice.md"
    if content is not None:
        put(path, content)
    redirect(monkeypatch, "voice-agent", path)
    claude = FakeClaude(words("It is noon."))

    async def scenario() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            assert bytes(rig.device.received) == tone(APOLOGY)

    asyncio.run(scenario())

    assert claude.requests == []


# PRM-AC12, AC 9
def test_ask_without_the_voice_prompt_fails_and_prints_no_answer(
    keys: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    redirect(monkeypatch, "voice-agent", keys / "missing.md")
    claude = FakeClaude(words("It is noon."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    # Nothing catches it, so the program ends with a code other than 0.
    with pytest.raises(FileNotFoundError):
        cli.main(["ask", QUESTION])

    assert capsys.readouterr().out == ""
    assert claude.requests == []


# PRM-AC13, AC 9
@pytest.mark.usefixtures("noting")
def test_a_check_without_its_prompt_keeps_no_case_and_warns(
    keys: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    redirect(monkeypatch, "answer-check", keys / "missing.md")
    rig = rig_with(caplog, words("{}"))

    rig.run(asked())

    assert rig.cases() == []
    assert rig.logged(logging.WARNING)
    assert rig.claude.requests == []


# PRM-AC23, PRM-AC24, AC 9
def test_without_the_researcher_prompt_only_a_voice_question_is_answered(
    keys: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    redirect(monkeypatch, "researcher", keys / "missing.md")
    claude = FakeBrainClaude(monkeypatch)
    claude.script = lambda body: reply("It is noon.")

    async def scenario() -> None:
        async with brain(keys) as home:
            with pytest.raises(FileNotFoundError):
                await home.text(QUESTION)
            deadline = asyncio.get_running_loop().time() + 60
            recorder = RunRecorder(home.assistant.settings)
            with pytest.raises(FileNotFoundError):
                await home.assistant.run_task(
                    QUESTION, recorder, deadline=deadline, web=WebText(QUESTION)
                )
            assert claude.bodies == []
            assert await home.voice(QUESTION) == "It is noon."

    asyncio.run(scenario())


BROKEN_FACTS = {
    "not-yaml": "---\nname: [voice-agent\n---\nBe brief.\n",
    "field-missing": front_matter(purpose=None) + "Be brief.\n",
}


# PRM-AC15, AC 9
@pytest.mark.parametrize("content", BROKEN_FACTS.values(), ids=BROKEN_FACTS.keys())
def test_missing_facts_fail_no_answer(
    keys: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    exported: InMemorySpanExporter,
    content: str,
) -> None:
    redirect(monkeypatch, "voice-agent", put(keys / "voice.md", content))
    claude = FakeClaude(words("It is noon."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    assert cli.main(["ask", QUESTION]) == cli.EXIT_OK

    assert capsys.readouterr().out == "It is noon.\n"
    assert [request["system"] for request in claude.requests] == ["Be brief.\n"]
    assert exported.get_finished_spans()


# PRM-B11: a block that is not YAML gives the text and none of the four fields.
def test_a_block_that_is_not_yaml_gives_no_fields(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    put(tmp_path / "one.md", "---\nname: [one\n---\nText.\n")
    use_tree(monkeypatch, tmp_path, {"one": "one.md"})

    prompt = prompts.load("one")

    assert prompt.text == "Text.\n"
    assert [getattr(prompt.metadata, field) for field in FIELDS] == [None] * 4


def listed(output: str) -> dict[str, dict[str, str]]:
    """What `homespeaker prompts` printed: each name with its indented lines."""
    prompts_of: dict[str, dict[str, str]] = {}
    name = ""
    for line in output.splitlines():
        if line.startswith(" "):
            key, _, value = line.strip().partition(":")
            prompts_of[name][key] = value.strip()
        else:
            name = line
            prompts_of[name] = {}
    return prompts_of


def list_prompts(capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, dict[str, str]]]:
    code = cli.main(["prompts"])
    return code, listed(capsys.readouterr().out)


# PRM-AC19, PRM-AC20, AC 8: no key is set.
@pytest.mark.usefixtures("clean_env")
def test_the_prompts_command_lists_each_prompt_without_a_key(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SPEAKER_BRAIN_MODEL", "claude-other-brain")
    settings = Settings()
    models = {
        "SPEAKER_LLM_MODEL": settings.llm_model,
        "SPEAKER_BRAIN_MODEL": "claude-other-brain",
        "SPEAKER_RESEARCHER_MODEL": settings.researcher_model,
        "SPEAKER_JUDGE_MODEL": settings.judge_model,
    }

    code, shown = list_prompts(capsys)

    assert code == cli.EXIT_OK
    for name, setting in HOME_PROMPTS.items():
        prompt = prompts.load(name)
        assert shown[name] == {
            "version": prompt.version,
            "purpose": prompt.metadata.purpose,
            "used_by": prompt.metadata.used_by,
            "model": models[setting],
        }


# PRM-AC20, AC 8: with keys set, no part of one is printed.
@pytest.mark.usefixtures("keys")
def test_the_prompts_command_prints_no_part_of_a_key(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["prompts"]) == cli.EXIT_OK

    printed = capsys.readouterr()
    assert set(HOME_PROMPTS) <= set(listed(printed.out))
    for key in (API_KEY, PHOENIX_KEY):
        parts = [key[start : start + 8] for start in range(len(key) - 7)]
        assert not [part for part in parts if part in printed.out + printed.err]


# PRM-AC5, PRM-AC19, AC 8
@pytest.mark.usefixtures("clean_env")
def test_the_prompts_command_shows_an_added_prompt_and_an_edit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = put(tmp_path / "another" / "folder" / "one.md", front_matter() + "Before.\n")
    redirect(monkeypatch, "one", path)

    assert list_prompts(capsys)[1]["one"]["version"] == sha256("Before.\n")[:12]

    put(path, front_matter() + "After.\n")

    assert list_prompts(capsys)[1]["one"]["version"] == sha256("After.\n")[:12]


# PRM-AC19, AC 8: a fact that is not given fails nothing.
@pytest.mark.usefixtures("clean_env")
@pytest.mark.parametrize(
    ("field", "line"),
    [("purpose", "purpose"), ("used_by", "used_by"), ("model_setting", "model")],
)
def test_the_prompts_command_shows_a_missing_field_as_not_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    field: str,
    line: str,
) -> None:
    content = front_matter(**{field: None}) + "Text.\n"
    redirect(monkeypatch, "voice-agent", put(tmp_path / "voice.md", content))

    code, shown = list_prompts(capsys)

    assert code == cli.EXIT_OK
    assert shown["voice-agent"][line] == "not set"


# PRM-AC19, AC 8: one file that cannot be read hides none of the others.
@pytest.mark.usefixtures("clean_env")
@pytest.mark.parametrize(
    "content",
    [None, b"---\nname: voice-agent\n", b"\xff\xfe"],
    ids=["missing", "unclosed", "not UTF-8"],
)
def test_the_prompts_command_names_a_prompt_it_cannot_read(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    content: bytes | None,
) -> None:
    path = tmp_path / "voice.md"
    if content is not None:
        path.write_bytes(content)
    redirect(monkeypatch, "voice-agent", path)

    assert cli.main(["prompts"]) == 1

    lines = capsys.readouterr().out.splitlines()
    assert lines[lines.index("voice-agent") + 1].strip() == "cannot be read"
    assert set(HOME_PROMPTS) <= set(lines)
    assert any(line.strip() == f"version: {prompts.load('answer-check').version}" for line in lines)

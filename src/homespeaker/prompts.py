"""The prompts of the home, each given by its name (prompts.spec.md).

A prompt is a Markdown file of this package that starts with a YAML "front
matter" block, between two `---` lines, which says what the prompt is. What
follows the block is the text a model is sent. Its version is made from that
text, so that nobody has to remember to raise a number.

This is the only module that reads a prompt file.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

from homespeaker.records import Carried
from homespeaker.settings import Settings

ROOT = Path(__file__).parent
# The one place to register a prompt: its name and its file below `ROOT`.
FILES = {
    "voice-agent": "instructions.md",
    "chat-agent": "brain/instructions.md",
    "chat-tasks": "brain/chat_tasks_instructions.md",
    "background-task": "brain/background_instructions.md",
    "researcher": "brain/researcher_instructions.md",
    "voice-research": "brain/voice_instructions.md",
    "answer-check": "unanswered/instructions.md",
    "conversation-reading": "reading/instructions.md",
    "judge-helpful": "evaluation/judge_helpful.md",
    "judge-grounded": "evaluation/judge_grounded.md",
    "judge-tone": "evaluation/judge_tone.md",
}

# The names of the lines that code adds to a request beside the prompts (TRACE-B15).
SPEECH_RECOGNITION = "speech-recognition"
HAND_OVER = "hand-over"
FOLLOW_UP = "follow-up"
CLOSING_ANSWER = "closing-answer"
CLOSING_REPORT = "closing-report"
ADDED_LINES = (SPEECH_RECOGNITION, HAND_OVER, FOLLOW_UP, CLOSING_ANSWER, CLOSING_REPORT)

# The variables of the settings that choose a model.
MODEL_SETTINGS = frozenset(
    info.alias
    for name, info in Settings.model_fields.items()
    if name.endswith("_model") and info.alias
)


class UnreadablePromptError(OSError):
    """A prompt's file begins a front matter block that nothing closes (PRM-B10).

    An `OSError`, so that it fails a turn just as a file that cannot be read does.
    """


@dataclass(frozen=True)
class Metadata:
    """The facts of a front matter block. A fact that is not given is `None`."""

    name: str | None = None
    purpose: str | None = None
    used_by: str | None = None
    model_setting: str | None = None


FIELDS = tuple(item.name for item in fields(Metadata))


@dataclass(frozen=True)
class Prompt:
    """A prompt as its file has it now."""

    name: str  # the name it was asked for by
    text: str = field(repr=False)
    metadata: Metadata

    @property
    def fingerprint(self) -> str:
        """The SHA-256 of the text, as 64 hexadecimal digits."""
        return _fingerprint(self.text)

    @property
    def version(self) -> str:
        """The first 12 digits of the fingerprint."""
        return _version(self.text)

    @property
    def carried(self) -> Carried:
        """What the record of a request that carries this prompt says of it."""
        return Carried(self.name, self.version)


def load(name: str) -> Prompt:
    """Read the prompt of this name.

    Its file is read on every call, so an edit takes effect without a restart.
    Raises `OSError` when the file cannot be read.
    """
    block, text = _split(_read(ROOT / FILES[name]))
    values = (_mapping(block) if block is not None else None) or {}
    facts = {key: _fact(values.get(key)) for key in FIELDS}
    return Prompt(name, text, Metadata(**facts))


def added_line(name: str, words: str) -> Carried:
    """The record of a line that code adds, versioned as the text of a prompt is."""
    return Carried(name, _version(words), added_line=True)


def problems() -> list[str]:
    """What is wrong with the prompt files, one line each, led by the file's path.

    A test asserts that there is nothing, so `make check` fails for a wrong file.
    """
    registered = {ROOT / relative: name for name, relative in FILES.items()}
    others = [path for path in sorted(ROOT.rglob("*.md")) if path not in registered]
    found: list[str] = []
    holders: dict[str, list[Path]] = {}
    for path in [*registered, *others]:
        key = registered.get(path)
        try:
            content = _read(path)
            if key is None and content.split("\n")[0] != "---":
                continue  # an ordinary Markdown file, not a prompt
            block, _ = _split(content)
        except (OSError, UnicodeDecodeError) as error:
            found.append(f"{path}: cannot be read: {type(error).__name__}")
            continue
        if key is None:
            found.append(f"{path}: has front matter but no line in `FILES`")
        values = _mapping(block) if block is not None else None
        if values is None:
            found.append(f"{path}: has no front matter block that is a YAML mapping")
            continue
        found += [f"{path}: {problem}" for problem in _field_problems(values, key)]
        name = _fact(values.get("name"))
        if name is not None:
            holders.setdefault(name, []).append(path)
    for name, paths in holders.items():
        if len(paths) > 1:
            found += [f"{path}: another prompt has the name {name!r} too" for path in paths]
    return found


def _field_problems(values: dict[object, object], key: str | None) -> list[str]:
    """What is wrong with the fields of one block. `key` is its name in `FILES`."""
    found = [
        f"`{name}` is missing, blank or no text"
        for name in FIELDS
        if _fact(values.get(name)) is None
    ]
    found += [f"`{extra}` is no field of a prompt" for extra in values if extra not in FIELDS]
    name = _fact(values.get("name"))
    if name is not None:
        if "," in name:
            found.append("a name holds no comma")
        if name in ADDED_LINES:
            found.append(f"{name!r} is the name of a line that code adds")
        if key is not None and name != key:
            found.append(f"`name` is {name!r}, but `FILES` says {key!r}")
    setting = _fact(values.get("model_setting"))
    if setting is not None and setting not in MODEL_SETTINGS:
        found.append(f"`model_setting` names no setting of a model: {setting!r}")
    return found


def _read(path: Path) -> str:
    # `utf-8-sig` drops a byte order mark. Reading as text turns CRLF into LF.
    return path.read_text(encoding="utf-8-sig")


def _split(content: str) -> tuple[str | None, str]:
    """The front matter block, `None` if there is none, and the text that follows it."""
    # Not `splitlines`, which also splits at characters that belong to the text.
    lines = content.split("\n")
    if lines[0] != "---":
        return None, content
    for number, line in enumerate(lines[1:], start=1):
        if line == "---":
            return "\n".join(lines[1:number]), "\n".join(lines[number + 1 :])
    msg = "the front matter block is not closed"
    raise UnreadablePromptError(msg)


def _mapping(block: str) -> dict[object, object] | None:
    """The block read as YAML, or `None` when it is no YAML mapping."""
    try:
        values = yaml.safe_load(block)
    except Exception:  # missing facts fail no answer (PRM-B11)
        return None
    return values if isinstance(values, dict) else None


def _fact(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _version(text: str) -> str:
    return _fingerprint(text)[:12]

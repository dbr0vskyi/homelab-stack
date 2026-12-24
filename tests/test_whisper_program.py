"""Tests for the speech-to-text program over its pipes (second-hearing.spec.md).

The engine is a fake `faster_whisper`; the program runs as it does for the gateway.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from homespeaker.voice.whisper_program import END_OF_RECORDING, LENGTH, Config
from tests.fake_speech import FakeWhisper, fake_faster_whisper, louder, speech

SETTINGS_HINT = "When is the next tram? Tram 8 leaves Wawel."


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeWhisper:
    """Put a fake engine in place and run in an empty folder."""
    monkeypatch.chdir(tmp_path)
    return fake_faster_whisper(monkeypatch)


def run_program(*requests: tuple[str, bytes]) -> tuple[list[str], str]:
    """Give the program its settings and each (hint, recording); replies and stderr."""
    config = Config(model="model", language="en", prompt=SETTINGS_HINT)
    sent = json.dumps(config).encode() + b"\n"
    for hint, pcm in requests:
        for part in (hint.encode(), pcm):
            sent += LENGTH.pack(len(part)) + part
    done = subprocess.run(
        [sys.executable, "-m", "homespeaker.voice.whisper_program"],
        input=sent,
        capture_output=True,
        timeout=30,
        check=True,
    )
    received = io.BytesIO(done.stdout)
    replies = []
    while header := received.read(LENGTH.size):
        replies.append(received.read(LENGTH.unpack(header)[0]).decode())
    # The first reply is the empty one that says the model is loaded.
    return replies[1:], done.stderr.decode()


# HEAR-AC11, AC 7
def test_a_recording_asked_twice_is_read_once(engine: FakeWhisper) -> None:
    engine.answer(" Tram.")
    engine.answer_again(" Tram 8.")

    replies, _ = run_program(("", speech(1)), ("Another hint: Łagiewniki.", speech(1)))

    assert replies == [" Tram.", " Tram 8."]
    assert [call["hint"] for call in engine.calls] == [SETTINGS_HINT, "Another hint: Łagiewniki."]
    assert len(engine.reads) == 1


# HEAR-AC12, AC 7
def test_nothing_read_of_another_recording_is_used(engine: FakeWhisper) -> None:
    engine.answer("{sound}")

    replies, _ = run_program(("", speech(1)), ("", louder(1)), ("", speech(1)))

    first, other, again = replies
    assert first != other
    assert again == first
    assert engine.reads == [first, other, first]


# HEAR-AC13
def test_what_was_read_of_a_sound_is_written_nowhere(engine: FakeWhisper, tmp_path: Path) -> None:
    replies, errors = run_program(("", speech(1)), ("A second hint.", speech(1)))

    assert len(replies) == 2
    [sound] = engine.reads
    assert sound not in errors
    assert not [
        path
        for path in tmp_path.rglob("*")
        if path.is_file() and sound.encode() in path.read_bytes()
    ]


# FUP-AC13, AC 8
def test_the_end_of_each_recordings_lines_is_marked(engine: FakeWhisper) -> None:
    engine.answer("{sound}")

    replies, errors = run_program(("", speech(1)), ("", louder(1)))

    first, second, rest = errors.split(f"\n{END_OF_RECORDING}\n")
    assert f"a library that prints: {replies[0]}" in first
    assert f"a library that prints: {replies[1]}" in second
    assert rest == ""

"""Tests for speaker-voice.spec.md: what the speaker does in a voice turn.

No board and no ESPHome run here. `Device` below is a pretend speaker that walks
the actions of `firmware/speaker.yaml`, so a test can set up a state, let one
trigger fire and look at what was done. It knows only the actions and conditions
that the configuration uses, and fails on any other one. How the hardware then
behaves is checked by the operator after flashing.
"""

from __future__ import annotations

import re
from typing import Any

import pytest

from tests.conftest import REPO_ROOT
from tests.esphome_yaml import load_esphome_yaml

CONFIG = REPO_ROOT / "firmware" / "speaker.yaml"
FLAGS = ("turn_recording", "turn_is_say", "stream_open", "speech_playing")

Step = tuple[str, object]
Node = Any  # a piece of the parsed YAML: a mapping, a list or a value


def speaker() -> dict[str, Any]:
    return load_esphome_yaml(CONFIG)


class Device:
    def __init__(
        self,
        *,
        connected: bool = True,
        turn: bool = False,
        muted: bool = False,
        interrupting: bool = False,
        playing: bool = False,
        gateway_ends_turn: bool = True,
        flags: tuple[str, ...] = (),
    ) -> None:
        self.config = speaker()
        self.connected = connected
        self.turn = turn
        self.muted = muted  # the mute switch
        self.interrupting = interrupting  # the script `interrupt` is running
        self.playing = playing  # the loudspeaker is running
        self.gateway_ends_turn = gateway_ends_turn
        self.flags = {name: name in flags for name in FLAGS}
        self.mic_muted = False
        self.log: list[Step] = []

    # The triggers

    def wake_word(self) -> None:
        self.run(self.config["micro_wake_word"]["on_wake_word_detected"])

    def speak(self) -> None:
        (action,) = [a for a in self.config["api"]["actions"] if a["action"] == "speak"]
        self.run(action["then"])

    def tick(self) -> None:
        (interval,) = self.config["interval"]
        self.run(interval["then"])

    def script(self, name: str) -> None:
        (script,) = [s for s in self.config["script"] if s["id"] == name]
        self.run(script["then"])

    # The walk

    def run(self, actions: Node) -> None:
        for action in actions if isinstance(actions, list) else [actions]:
            if "then" in action and len(action) == 1:
                self.run(action["then"])
                continue
            ((kind, value),) = action.items()
            self._do(kind, value)

    def _do(self, kind: str, value: Node) -> None:
        match kind:
            case "if":
                branch = "then" if self.holds(value["condition"]) else "else"
                if branch in value:
                    self.run(value[branch])
            case "globals.set":
                self.flags[value["id"]] = value["value"] == "true"
                self.log.append((value["id"], self.flags[value["id"]]))
            case "script.execute":
                self.log.append((kind, value))
                self.script(value)
            case "voice_assistant.start":
                self.turn = True
                self.log.append(("start", value["wake_word"]))
            case "microphone.mute" | "microphone.unmute":
                self.mic_muted = kind == "microphone.mute"
                self.log.append((kind, value))
            case "wait_until":
                assert value["condition"] == {"not": {"voice_assistant.is_running": None}}
                timeout = value.get("timeout")
                self.log.append(("wait", timeout))
                # A wait with no limit lasts until the turn is over.
                if timeout is None or self.gateway_ends_turn:
                    self.turn = False
            case "switch.turn_off" | "switch.turn_on" | "speaker.stop" | "event.trigger" | "lambda":
                self.log.append((kind, value))
            case _:
                raise AssertionError(f"unknown action {kind}")

    def holds(self, condition: Node) -> bool:
        if isinstance(condition, list):
            return all(self.holds(item) for item in condition)
        ((kind, value),) = condition.items()
        match kind:
            case "and":
                return self.holds(value)
            case "or":
                return any(self.holds(item) for item in value)
            case "not":
                return not self.holds(value)
            case "lambda":
                return self._flag_lambda(value)
            case "voice_assistant.connected":
                return self.connected
            case "voice_assistant.is_running":
                return self.turn
            case "script.is_running":
                assert value == "interrupt"
                return self.interrupting
            case "switch.is_on" | "switch.is_off":
                assert value == "mic_muted"
                return self.muted is (kind == "switch.is_on")
            case "speaker.is_playing":
                return self.playing
            case _:
                raise AssertionError(f"unknown condition {kind}")

    def _flag_lambda(self, code: str) -> bool:
        """`return id(a) && !id(b) || id(c);` on the flags."""

        def term(text: str) -> bool:
            found = re.fullmatch(r"\s*(!?)id\((\w+)\)\s*", text)
            assert found, f"unknown lambda {code}"
            return self.flags[found[2]] != bool(found[1])

        expression = code.strip().removeprefix("return ").removesuffix(";")
        return any(all(term(t) for t in part.split("&&")) for part in expression.split("||"))

    # What was done

    def starts(self) -> list[object]:
        return [value for kind, value in self.log if kind == "start"]


def keys(node: object) -> list[str]:
    """Every mapping key anywhere under `node`."""
    if isinstance(node, dict):
        return [*node, *keys(list(node.values()))]
    if isinstance(node, list):
        return [key for item in node for key in keys(item)]
    return []


def only_platform(config: dict[str, Any], domain: str) -> dict[str, Any]:
    (entry,) = config[domain]
    assert entry["platform"] == "aec_speexdsp"
    return dict(entry)


def sound_format(entry: dict[str, Any]) -> tuple[int, int, int]:
    return entry["sample_rate"], entry["bits_per_sample"], entry["num_channels"]


# SPK-AC1
def test_the_wake_word_is_okay_nabu_detected_on_the_speaker() -> None:
    config = speaker()
    wake = config["micro_wake_word"]
    assert [m["model"] for m in wake["models"]] == ["okay_nabu"]
    assert wake["stop_after_detection"] is False
    assert "micro_wake_word.start" in keys(config["esphome"]["on_boot"])


# SPK-AC1
def test_the_wake_word_on_a_ready_speaker_starts_a_turn() -> None:
    device = Device()
    device.wake_word()
    assert device.starts() == ["Okay Nabu"]
    assert device.flags["turn_recording"]
    assert not device.flags["turn_is_say"]


# SPK-AC1, SPK-AC23
@pytest.mark.parametrize(
    "state",
    [
        {"connected": False},
        {"turn": True},
        {"interrupting": True},
        {"muted": True},
        {"turn": True, "flags": ("turn_is_say",)},
    ],
)
def test_the_wake_word_starts_nothing_on_a_speaker_that_is_not_ready(
    state: dict[str, Any],
) -> None:
    device = Device(**state)
    device.wake_word()
    assert device.log == []


# SPK-AC2
def test_only_the_wake_word_and_speak_start_a_turn() -> None:
    config = speaker()
    assert "use_wake_word" not in config["voice_assistant"]
    assert "wake_word_audio" not in config["voice_assistant"]
    config["script"] = [s for s in config["script"] if s["id"] != "start_wake_turn"]
    config["api"]["actions"] = [a for a in config["api"]["actions"] if a["action"] != "speak"]
    assert "voice_assistant.start" not in keys(config)
    assert "voice_assistant.start_continuous" not in keys(config)


# SPK-AC3
def test_both_voice_parts_hear_through_the_echo_canceller() -> None:
    config = speaker()
    microphone = only_platform(config, "microphone")
    assert config["voice_assistant"]["microphone"] == microphone["id"]
    assert config["micro_wake_word"]["microphone"] == microphone["id"]
    assert sound_format(microphone) == (16000, 16, 1)


# SPK-AC4
def test_the_end_of_the_recording_is_the_gateways() -> None:
    config = speaker()
    device = Device(turn=True, flags=("turn_recording",))
    device.run(config["voice_assistant"]["on_stt_vad_end"])
    assert not device.flags["turn_recording"]
    assert ("script.execute", "apply_mute") in device.log
    assert "voice_assistant.stop" not in keys(config)


# SPK-AC4, SPK-AC24
@pytest.mark.parametrize(
    ("muted", "flags", "expected"),
    [
        (False, (), False),
        (False, ("turn_recording",), False),
        (False, ("turn_is_say",), False),
        (False, ("turn_recording", "turn_is_say"), True),
        (True, (), True),
        (True, ("turn_recording",), True),
    ],
)
def test_apply_mute(muted: bool, flags: tuple[str, ...], expected: bool) -> None:
    device = Device(muted=muted, flags=flags)
    device.mic_muted = not expected
    device.script("apply_mute")
    assert device.mic_muted is expected


# SPK-AC5
def test_the_answer_plays_through_the_echo_canceller_uncut() -> None:
    config = speaker()
    loudspeaker = only_platform(config, "speaker")
    assert config["voice_assistant"]["speaker"] == loudspeaker["id"]
    (codec,) = config["audio_dac"]
    assert codec["platform"] == "es8311"
    assert loudspeaker["audio_dac"] == codec["id"]
    assert sound_format(loudspeaker) == (16000, 16, 1)
    assert "media_player" not in config
    config["script"] = [s for s in config["script"] if s["id"] != "interrupt"]
    del config["voice_assistant"]["on_client_disconnected"]
    for cut in ("speaker.stop", "speaker.finish", "speaker.mute_on", "switch.turn_off"):
        assert cut not in keys(config)


# SPK-AC6
@pytest.mark.parametrize("flag", FLAGS)
def test_the_end_of_a_turn_clears_the_flags(flag: str) -> None:
    device = Device(flags=(flag,))
    device.tick()
    assert not any(device.flags.values())
    assert ("script.execute", "apply_mute") in device.log
    assert "speaker.play" not in keys(speaker())  # no sounds of its own


# SPK-AC6
@pytest.mark.parametrize("state", [{"flags": ()}, {"turn": True, "flags": ("turn_recording",)}])
def test_the_flags_stay_while_there_is_nothing_to_clear(state: dict[str, Any]) -> None:
    device = Device(**state)
    device.tick()
    assert device.log == []


# SPK-AC9: only speech that the loudspeaker plays can be interrupted.
@pytest.mark.parametrize(("playing", "expected"), [(True, True), (False, False)])
def test_speech_counts_as_playing_once_the_stream_plays(playing: bool, expected: bool) -> None:
    device = Device(turn=True, playing=playing)
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.tick()
    assert device.flags["speech_playing"] is expected


# SPK-AC7
def test_a_lost_gateway_stops_the_loudspeaker_and_plays_nothing() -> None:
    device = Device(turn=True, connected=False)
    device.run(device.config["voice_assistant"]["on_client_disconnected"])
    assert [kind for kind, _ in device.log] == ["speaker.stop"]


# SPK-AC8
def test_no_time_limit_ends_a_turn() -> None:
    config = speaker()
    assert not [key for key in config["voice_assistant"] if "timeout" in key]
    config["script"] = [s for s in config["script"] if s["id"] != "interrupt"]
    for limit in ("delay", "timeout", "voice_assistant.stop"):
        assert limit not in keys(config)


# SPK-AC25
@pytest.mark.parametrize("muted", [True, False])
def test_muting_leaves_the_loudspeaker_alone(muted: bool) -> None:
    device = Device(muted=muted, turn=True)
    device.script("apply_mute")
    assert {kind for kind, _ in device.log} <= {"microphone.mute", "microphone.unmute"}
    (mute_switch,) = [s for s in device.config["switch"] if s.get("id") == "mic_muted"]
    for key in keys(mute_switch):
        assert not key.startswith(("speaker.", "switch.turn"))


def interrupted(**state: bool) -> Device:
    """A speaker that hears the wake word while it plays an answer."""
    device = Device(turn=True, playing=True, flags=("stream_open", "speech_playing"), **state)
    device.wake_word()
    return device


# SPK-AC9
def test_the_wake_word_silences_an_answer_first() -> None:
    log = interrupted().log
    assert log[0] == ("script.execute", "interrupt")
    assert log[1] == ("switch.turn_off", "amplifier")
    assert set(log[2:4]) == {("speech_playing", False), ("stream_open", False)}


# SPK-AC9
def test_the_wake_word_leaves_an_answer_to_a_muted_speaker() -> None:
    assert interrupted(muted=True).log == []


# SPK-AC10
def test_an_interruption_fires_barge_in() -> None:
    device = interrupted()
    (event,) = device.config["event"]
    assert event["name"] == "barge_in"
    assert event["event_types"] == ["wake_word"]
    assert "internal" not in event
    assert ("event.trigger", {"id": event["id"], "event_type": "wake_word"}) in device.log


# SPK-AC11
def test_one_new_turn_starts_when_the_gateway_ends_the_old_one() -> None:
    device = interrupted()
    (script,) = [s for s in device.config["script"] if s["id"] == "interrupt"]
    assert script["mode"] == "single"
    assert [value for kind, value in device.log if kind == "wait"] == ["1200ms", None]
    assert "lambda" not in [kind for kind, _ in device.log]
    assert device.starts() == ["Okay Nabu"]


# SPK-AC11
def test_a_silent_gateway_is_not_waited_for() -> None:
    device = interrupted(gateway_ends_turn=False)
    kinds = [kind for kind, _ in device.log]
    first_wait = kinds.index("wait")
    assert device.log[first_wait] == ("wait", "1200ms")
    assert kinds[first_wait + 1 : first_wait + 3] == ["lambda", "wait"]
    code = str(device.log[first_wait + 1][1])
    assert "VOICE_ASSISTANT_TTS_STREAM_END" in code
    assert "on_event" in code
    assert device.starts() == ["Okay Nabu"]


# SPK-AC11
def test_an_interruption_without_a_gateway_starts_nothing() -> None:
    device = Device(connected=False, turn=True)
    device.script("interrupt")
    assert device.starts() == []


# SPK-AC29
@pytest.mark.parametrize("gateway_ends_turn", [True, False])
def test_the_amplifier_stays_off_until_the_old_turn_is_over(gateway_ends_turn: bool) -> None:
    log = interrupted(gateway_ends_turn=gateway_ends_turn).log
    amplifier_on = log.index(("switch.turn_on", "amplifier"))
    assert amplifier_on > log.index(("wait", None))
    assert amplifier_on < log.index(("script.execute", "start_wake_turn"))


# SPK-AC29: without the echo canceller the wake word is not heard over an answer.
def test_the_echo_canceller_is_pinned_to_a_commit() -> None:
    (source,) = speaker()["external_components"]
    assert "aec_speexdsp" in source["components"]
    assert re.fullmatch(r"[0-9a-f]{40}", source["source"]["ref"])


# SPK-AC29: the ES7210 sends its inputs in the order 1, 3, 2, 4.
def test_the_echo_canceller_compares_with_the_loudspeakers_signal() -> None:
    config = speaker()
    canceller = config["aec_speexdsp"]
    (codec,) = config["audio_adc"]
    assert codec["tdm"] is True
    assert canceller["audio_adc"] == codec["id"]
    assert canceller["reference_source"] == "analog_slot"
    assert canceller["reference_slot"] == 1
    assert canceller["microphone_slots"] == [0]


# SPK-AC12
def test_speak_starts_a_turn_that_sends_only_silence() -> None:
    device = Device()
    (action,) = [a for a in device.config["api"]["actions"] if a["action"] == "speak"]
    assert "variables" not in action
    device.speak()
    assert device.starts() == ["say"]
    assert device.flags["turn_recording"]
    assert device.flags["turn_is_say"]
    # Muted before the turn starts, so that no sound slips out.
    assert device.log.index(("microphone.mute", "mic")) < device.log.index(("start", "say"))


# SPK-AC12, SPK-AC13
@pytest.mark.parametrize("state", [{"connected": False}, {"interrupting": True}, {"turn": True}])
def test_speak_does_nothing_on_a_speaker_that_cannot_take_it(state: dict[str, Any]) -> None:
    device = Device(**state)
    device.speak()
    assert device.log == []

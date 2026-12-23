"""Tests for speaker-voice.spec.md: what the speaker does in a voice turn.

No board and no ESPHome run here. `Device` below is a pretend speaker that walks
the actions of `firmware/speaker.yaml`, so a test can set up a state, let one
trigger fire and look at what was done. It knows only the actions and conditions
that the configuration uses, and fails on any other one. How the hardware then
behaves is checked by the operator after flashing.
"""

from __future__ import annotations

import re
import subprocess
from typing import Any

import pytest

from homespeaker.settings import Settings
from homespeaker.voice.detector import MAX_SPEECH_SECONDS, TOTAL_GUARD_MARGIN_SECONDS
from tests.conftest import REPO_ROOT
from tests.esphome_yaml import Tagged, load_esphome_yaml

CONFIG = REPO_ROOT / "firmware" / "speaker.yaml"
FLAGS = (
    "turn_recording",
    "turn_is_say",
    "turn_is_follow_up",
    "follow_up_silenced",
    "mute_pressed",
    "listen_asked",
    "stream_open",
    "speech_playing",
    "answer_silent",
)
RING = ("ring_state", "shown_state")  # what the ring should show, and what it shows
RING_SCRIPTS = ("update_ring", "show_state")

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
        audio: bool = False,
        gateway_ends_turn: bool = True,
        flags: tuple[str, ...] = (),
        wifi: bool = True,
        step: int = 6,  # the volume step
    ) -> None:
        self.config = speaker()
        self.wifi = wifi
        self.step = step
        self.volume: float | None = None  # of the loudspeaker
        self.ring = dict.fromkeys(RING, "")
        self.looks: list[Node] = []  # every `light.turn_on` of the ring
        self.connected = connected
        self.turn = turn
        self.muted = muted  # the mute switch
        self.interrupting = interrupting  # the script `interrupt` is running
        self.playing = playing  # the loudspeaker is running
        self.audio = audio  # it holds audio that it has not played yet
        self.gateway_ends_turn = gateway_ends_turn
        self.flags = {name: name in flags for name in FLAGS}
        self.mic_muted = False
        self.limit = False  # the script `turn_limit` is counting
        self.limit_seconds = 0  # and for how long, from its last start
        self.quiet = False  # the script `answer_silence` is counting
        self.due = False  # the script `follow_up` is waiting out its pause
        self.pause = 0  # the global `listen_pause`
        self.pause_ms = 0  # the argument of the last call of `listen`
        self.log: list[Step] = []

    # The triggers

    def wake_word(self) -> None:
        self.run(self.config["micro_wake_word"]["on_wake_word_detected"])

    def speak(self) -> None:
        (action,) = [a for a in self.config["api"]["actions"] if a["action"] == "speak"]
        self.run(action["then"])

    def listen(self, pause_ms: int = 300) -> None:
        (action,) = [a for a in self.config["api"]["actions"] if a["action"] == "listen"]
        assert action["variables"] == {"pause_ms": "int"}
        self.pause_ms = pause_ms
        self.run(action["then"])

    def pause_passes(self) -> None:
        """So long that the follow-up turn, if one is due, is started or refused."""
        if self.due:
            self.due = False
            self.script("follow_up")

    def tick(self) -> None:
        (interval,) = self.config["interval"]
        self.run(interval["then"])

    def script(self, name: str) -> None:
        (script,) = [s for s in self.config["script"] if s["id"] == name]
        self.run(script["then"])

    def time_passes(self) -> None:
        """So long that `turn_limit`, if it is counting, runs out."""
        if self.limit:
            self.limit = False
            self.script("turn_limit")

    def a_second_passes(self) -> None:
        """So long that `answer_silence`, if it is counting, runs out."""
        if self.quiet:
            self.quiet = False
            self.script("answer_silence")
        self.tick()

    def boot(self) -> None:
        self.run(self.config["esphome"]["on_boot"]["then"])

    def press(self, pin: int) -> None:
        """Press the button on this pin of the IO expander."""
        (button,) = [b for b in self.config["binary_sensor"] if b["pin"]["number"] == pin]
        self.run(button["on_press"])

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
            case "globals.set" if value["id"] in RING:
                self.ring[value["id"]] = self._text(value["value"])
            case "globals.set" if value["id"] == "interrupted_at":
                assert value["value"].value.strip() == "return millis();"
            case "globals.set" if value["id"] == "listen_pause":
                assert value["value"].value.strip() == "return pause_ms;"
                self.pause = self.pause_ms
            case "globals.set":
                self.flags[value["id"]] = value["value"] == "true"
                self.log.append((value["id"], self.flags[value["id"]]))
            case "script.execute" | "script.stop" if value == "turn_limit":
                self.limit = kind == "script.execute"
                if self.limit:
                    self.limit_seconds = self._limit_length()
            case "script.execute" if value == "answer_silence":
                self.quiet = True
            case "script.execute" | "script.stop" if value == "follow_up":
                self.due = kind == "script.execute"
                self.log.append((kind, value))
            case "script.execute":
                if value not in RING_SCRIPTS:
                    self.log.append((kind, value))
                self.script(value)
            case "light.turn_on":
                self.looks.append(value)
            case "switch.toggle":
                assert value == "mic_muted"
                self.muted = not self.muted
                (switch,) = [s for s in self.config["switch"] if s.get("id") == value]
                self.run(switch["on_turn_on" if self.muted else "on_turn_off"])
            case "number.increment" | "number.decrement":
                assert value["id"] == "volume_step"
                assert value["cycle"] is False
                (number,) = self.config["number"]
                step = self.step + (1 if kind == "number.increment" else -1)
                self.step = min(max(step, number["min_value"]), number["max_value"])
                self.run(number["on_value"])
            case "speaker.volume_set":
                self.volume = self._volume(value["volume"])
            case "micro_wake_word.start":
                self.log.append((kind, value))
            case "voice_assistant.start":
                self.turn = True
                self.log.append(("start", value["wake_word"]))
            case "microphone.mute" | "microphone.unmute":
                self.mic_muted = kind == "microphone.mute"
                self.log.append((kind, value))
            case "while" if "and" in value["condition"]:  # until a time has passed
                running, in_time = value["condition"]["and"]
                assert running == {"voice_assistant.is_running": None}
                code = r"return millis\(\) - id\(interrupted_at\) < (\d+);"
                found = re.fullmatch(code, in_time["lambda"])
                assert found, f"unknown lambda {in_time}"
                self.log.append(("wait", f"{found[1]}ms"))
                self.run(value["then"])
                if self.gateway_ends_turn:
                    self.turn = False
            case "while":
                assert value["condition"] == {"voice_assistant.is_running": None}
                if self.turn:
                    # ESPHome ends the turn once its stream is over and it holds no audio.
                    assert "TTS_STREAM_END" in str(self.log[-1])
                    self.run(value["then"])
                    assert ("speaker.stop", "loudspeaker") in self.log[-2:]
                    self.turn = False
                self.log.append(("turn over", None))
            case "delay" if isinstance(value, Tagged):
                if "listen_pause" in value.value:
                    assert value.value.strip() == "return id(listen_pause);", value.value
                    self.log.append((kind, f"{self.pause}ms"))
                else:  # the delay of `turn_limit`, worked out as it started
                    self.log.append((kind, f"{self.limit_seconds}s"))
            case "delay" | "voice_assistant.stop":
                self.log.append((kind, value))
            case "lambda":
                self.log.append((kind, value))
                # An answer that streams ends as `while` says, a wait for one at once.
                stream_over = not self.flags["stream_open"] or "TTS_STREAM_END" in value
                if "RUN_END" in value and stream_over and not self.interrupted:
                    self.turn = False
            case "switch.turn_off" | "switch.turn_on" | "speaker.stop" | "event.trigger":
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
                if value == "return id(loudspeaker).has_buffered_data();":
                    return self.audio
                if "_state" in value:
                    return self._ring_lambda(value)
                return self._flag_lambda(value)
            case "wifi.connected":
                return self.wifi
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

    def _ring_lambda(self, code: str) -> bool:
        """`return id(ring_state) == "x";` or `return id(ring_state) != id(shown_state);`."""
        if found := re.fullmatch(r'return id\(ring_state\) == "(\w+)";', code.strip()):
            return self.ring["ring_state"] == found[1]
        assert code.strip() == "return id(ring_state) != id(shown_state);", code
        return self.ring["ring_state"] != self.ring["shown_state"]

    def _text(self, value: Node) -> str:
        """The new value of a text global: `"x"` or `!lambda return id(ring_state);`."""
        if isinstance(value, Tagged):
            assert value.value.strip() == "return id(ring_state);", value.value
            return self.ring["ring_state"]
        return str(value).strip('"')

    def _limit_length(self) -> int:
        """The seconds `turn_limit` counts, worked out as it starts, as ESPHome does."""
        (limit,) = [s for s in self.config["script"] if s["id"] == "turn_limit"]
        delay = limit["then"][0]["delay"]
        if not isinstance(delay, Tagged):
            return int(delay.removesuffix("s"))
        # `return <flags> ? <milliseconds> : <milliseconds>;`
        found = re.fullmatch(r"return (.+) \? (\d+) : (\d+);", delay.value.strip())
        assert found, f"unknown lambda {delay.value}"
        holds = self._flag_lambda(f"return {found[1]};")
        return int(found[2] if holds else found[3]) // 1000

    def _volume(self, value: Tagged) -> float:
        """`return a + b * step;`, where the step is `x` or the number's state."""
        pattern = r"return ([\d.]+)f \+ ([\d.]+)f \* (x|id\(volume_step\)\.state);"
        found = re.fullmatch(pattern, value.value.strip())
        assert found, f"unknown lambda {value.value}"
        return float(found[1]) + float(found[2]) * self.step

    # What was done

    @property
    def interrupted(self) -> bool:
        return "event.trigger" in [kind for kind, _ in self.log]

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


# SPK-AC1, AC 1, AC 3
def test_the_wake_word_is_hey_jarvis_detected_on_the_speaker() -> None:
    config = speaker()
    wake = config["micro_wake_word"]
    assert [m["model"] for m in wake["models"]] == ["hey_jarvis"]
    assert wake["stop_after_detection"] is False
    assert "micro_wake_word.start" in keys(config["esphome"]["on_boot"])
    # The model's licence asks for this credit in the header.
    assert "# - Wake word model hey_jarvis: Apache-2.0" in CONFIG.read_text(encoding="utf-8")


# SPK-AC37, AC 1
def test_the_wake_word_has_a_cutoff_of_090() -> None:
    # No `sliding_window_size` in the entry means the model's own 5 values.
    assert speaker()["micro_wake_word"]["models"] == [
        {"model": "hey_jarvis", "probability_cutoff": 0.9}
    ]
    assert "docs/research/wake-word-cutoff.rsrch.md" in CONFIG.read_text(encoding="utf-8")


# AC 3
def test_the_research_note_holds_the_measurements_behind_the_cutoff() -> None:
    path = REPO_ROOT / "docs" / "research" / "wake-word-cutoff.rsrch.md"
    note = path.read_text(encoding="utf-8")
    for held in (
        "| 25 | 2 of 10 |",
        "| 35 | 10 of 13 |",
        "| 45 | 11 of 14 |",
        "| 55 | 1 of 2 |",
        "| Cutoff | 0.97 | 0.95 | 0.93 | 0.90 | 0.85 | 0.80 | 0.70 |",
        "| all, 1020 | 59 | 63 | 64 | 68 | 70 | 72 | 76 |",
        "| near, noise only, 510 | 69 | 72 | 74 | 79 | 82 | 84 | 87 |",
        "| far, more echo, 306 | 58 | 63 | 65 | 68 | 70 | 72 | 75 |",
        "| other speech in the background, 204 | 34 | 38 | 39 | 40 | 42 | 45 | 50 |",
        "| text without the name, 18.99 hours | 1 | 1 | 1 | 2 | 4 | 4 | 7 |",
        "| sentences that sound like the phrase, 0.32 hours | 5 | 7 | 7 | 7 | 7 | 8 | 10 |",
        "Method:",
        "The cutoff is 0.90",
        "computer voices and a simulated room are no people in a real one",
        "the difference between 1 and 2 may be chance",
        "0.90 was not measured on the speaker",
    ):
        assert held in note, held


# AC 3
def test_nothing_names_the_old_wake_word() -> None:
    # In parts, so that this file does not name it itself. The company of that name may stand.
    old = re.compile("okay[ _-]?" + "nabu", re.IGNORECASE)
    # Only what git tracks: build output and secrets stay out of the search.
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "firmware", "tests", "src"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")[:-1]  # each path ends with a NUL, so the last item is empty
    assert "firmware/speaker.yaml" in tracked  # or an empty search would pass
    naming = [
        path
        for path in tracked
        if old.search(path)
        or old.search((REPO_ROOT / path).read_text(encoding="utf-8", errors="replace"))
    ]
    assert naming == []


# SPK-AC1, AC 1, AC 2
def test_the_wake_word_on_a_ready_speaker_starts_a_turn() -> None:
    device = Device()
    device.wake_word()
    assert device.starts() == ["Hey Jarvis"]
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


# SPK-AC2, AC 2, AC 11: outside these three starts no turn runs, so no audio leaves
def test_only_the_wake_word_speak_and_a_follow_up_start_a_turn() -> None:
    config = speaker()
    assert "use_wake_word" not in config["voice_assistant"]
    assert "wake_word_audio" not in config["voice_assistant"]
    starting = ("start_wake_turn", "follow_up")
    config["script"] = [s for s in config["script"] if s["id"] not in starting]
    config["api"]["actions"] = [a for a in config["api"]["actions"] if a["action"] != "speak"]
    assert "voice_assistant.start" not in keys(config)
    assert "voice_assistant.start_continuous" not in keys(config)


# SPK-AC3
def test_both_voice_parts_hear_through_the_echo_canceller() -> None:
    config = speaker()
    microphone = only_platform(config, "microphone")
    assert config["voice_assistant"]["microphone"]["microphone"] == microphone["id"]
    assert config["micro_wake_word"]["microphone"] == microphone["id"]
    assert sound_format(microphone) == (16000, 16, 1)


# SPK-AC4
def test_the_end_of_the_recording_is_the_gateways() -> None:
    config = speaker()
    device = Device(turn=True, flags=("turn_recording",))
    device.run(config["voice_assistant"]["on_stt_vad_end"])
    assert not device.flags["turn_recording"]
    assert ("script.execute", "apply_mute") in device.log
    # Only the limit for a gateway that hangs ends one in its place.
    config["script"] = [s for s in config["script"] if s["id"] != "turn_limit"]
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
        # SPK-AC35: a follow-up turn that mute was pressed in, until its recording ends
        (False, ("turn_recording", "turn_is_follow_up"), False),
        (False, ("turn_recording", "turn_is_follow_up", "follow_up_silenced"), True),
        (False, ("turn_is_follow_up", "follow_up_silenced"), False),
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
    (amplifier,) = [s for s in config["switch"] if s.get("id") == "amplifier"]
    assert amplifier["restore_mode"] == "ALWAYS_ON"  # or nothing is heard after a boot
    config["script"] = [s for s in config["script"] if s["id"] != "interrupt"]
    del config["voice_assistant"]["on_client_disconnected"]
    for cut in ("speaker.stop", "speaker.finish", "speaker.mute_on", "switch.turn_off"):
        assert cut not in keys(config)


# SPK-AC6: a follow-up turn is due only if it was asked for and speech played
@pytest.mark.parametrize(
    ("flags", "follow_up_due"),
    [
        (("turn_recording",), False),
        (("turn_is_say",), False),
        (("stream_open",), False),
        (("stream_open", "speech_playing"), False),
        (("stream_open", "listen_asked"), False),
        (("stream_open", "speech_playing", "listen_asked"), True),
    ],
)
def test_the_end_of_a_turn_clears_the_flags(flags: tuple[str, ...], follow_up_due: bool) -> None:
    device = Device(flags=flags)
    device.tick()
    running = ("turn_recording", "turn_is_say", "stream_open", "speech_playing")
    assert not any(device.flags[name] for name in running)
    assert device.due is follow_up_due
    assert ("script.execute", "apply_mute") in device.log
    assert "speaker.play" not in keys(speaker())  # no sounds of its own


@pytest.mark.parametrize("state", [{"flags": ()}, {"turn": True, "flags": ("turn_recording",)}])
def test_the_flags_stay_while_there_is_nothing_to_clear(state: dict[str, Any]) -> None:
    device = Device(**state)
    device.tick()
    assert device.log == []


# SPK-AC9, SPK-AC20: ESPHome starts the loudspeaker before the answer's audio
# arrives, so a loudspeaker that runs is not yet one that plays speech.
@pytest.mark.parametrize(
    ("audio", "state", "interrupts"),
    [(False, "thinking", False), (True, "speaking", True)],
)
def test_speech_plays_only_once_its_audio_is_there(
    audio: bool, state: str, interrupts: bool
) -> None:
    device = Device(turn=True, playing=True, audio=audio)
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.tick()
    assert look(device.looks[-1]) == LOOKS[state]
    device.wake_word()
    assert (("script.execute", "interrupt") in device.log) is interrupts


# SPK-AC36
@pytest.mark.parametrize("muted", [False, True])
def test_a_silence_within_an_answer_shows_thinking_and_can_be_interrupted(muted: bool) -> None:
    device = Device(turn=True, playing=True, audio=True, muted=muted)
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.tick()
    assert look(device.looks[-1]) == LOOKS["speaking"]

    device.audio = False  # the end of `Let me check.`
    device.tick()
    assert look(device.looks[-1]) == LOOKS["speaking"]  # no flicker between two sentences
    device.a_second_passes()
    assert look(device.looks[-1]) == LOOKS["muted" if muted else "thinking"]
    assert device.flags["speech_playing"]

    device.audio = True  # the answer goes on
    device.tick()
    assert look(device.looks[-1]) == LOOKS["speaking"]

    device.audio = False
    device.a_second_passes()
    device.wake_word()
    assert (("script.execute", "interrupt") in device.log) is not muted


# SPK-AC36
def test_the_ring_waits_a_second_before_it_shows_a_silence() -> None:
    (script,) = [s for s in speaker()["script"] if s["id"] == "answer_silence"]
    assert script["mode"] == "restart"
    assert script["then"][0] == {"delay": "1s"}


# SPK-AC7
def test_a_lost_gateway_stops_the_loudspeaker_and_plays_nothing() -> None:
    device = Device(turn=True, connected=False)
    device.run(device.config["voice_assistant"]["on_client_disconnected"])
    assert device.log == [
        ("speaker.stop", "loudspeaker"),
        ("script.stop", "follow_up"),  # no follow-up turn either
        ("listen_asked", False),
    ]
    device.tick()
    assert look(device.looks[-1]) == LOOKS["no_gateway"]


# What an earlier follow-up turn or call of `listen` left does not reach a new turn
# (SPK-B30, SPK-B33)
@pytest.mark.parametrize("start", ["wake_word", "speak"])
def test_a_new_turn_is_no_follow_up_turn(start: str) -> None:
    device = Device(flags=("turn_is_follow_up", "follow_up_silenced", "listen_asked"))
    getattr(device, start)()
    assert not device.flags["turn_is_follow_up"]
    assert not device.flags["follow_up_silenced"]
    assert not device.flags["listen_asked"]


def turn_ends(device: Device) -> bool:
    """Let the time pass, and tell whether the speaker ended the turn by itself."""
    device.time_passes()
    return not device.turn and "voice_assistant.stop" in [kind for kind, _ in device.log]


# SPK-AC8
def test_a_silent_gateway_does_not_hold_the_speaker_for_ever() -> None:
    recording = Device()
    recording.wake_word()
    assert recording.limit_seconds == 30
    assert turn_ends(recording)

    thinking = Device()
    thinking.wake_word()
    thinking.limit = False
    thinking.run(thinking.config["voice_assistant"]["on_stt_vad_end"])
    assert thinking.limit_seconds == 30
    assert turn_ends(thinking)

    # It opened the stream of its answer, and hung before any audio.
    thinking.run(thinking.config["voice_assistant"]["on_stt_vad_end"])
    thinking.turn = True
    thinking.run(thinking.config["voice_assistant"]["on_tts_stream_start"])
    thinking.tick()
    assert turn_ends(thinking)

    said = Device()
    said.speak()
    assert said.limit_seconds == 30
    assert turn_ends(said)

    (limit,) = [s for s in speaker()["script"] if s["id"] == "turn_limit"]
    assert limit["mode"] == "restart"


# SPK-AC8
def test_an_answer_is_not_cut_by_the_time_limit() -> None:
    device = Device()
    device.wake_word()
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.audio = True
    device.limit = False
    device.tick()
    assert device.limit  # counted anew from here, so it cannot run out while audio plays
    assert device.turn

    # The gateway hangs in the middle of its answer.
    device.audio = False
    device.limit = False
    device.tick()
    assert not device.limit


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


# SPK-AC9, AC 1
def test_the_wake_word_silences_an_answer_first() -> None:
    log = interrupted().log
    assert log[0] == ("script.execute", "interrupt")
    assert log[1] == ("switch.turn_off", "amplifier")
    assert set(log[2:4]) == {("speech_playing", False), ("stream_open", False)}


# SPK-AC9
def test_the_wake_word_leaves_an_answer_to_a_muted_speaker() -> None:
    assert interrupted(muted=True).log == []


# SPK-AC38, AC 2
def test_one_wake_word_with_one_cutoff_serves_every_reaction() -> None:
    (model,) = speaker()["micro_wake_word"]["models"]  # the only one there is
    assert model["probability_cutoff"] == 0.9

    ready = Device()
    ready.wake_word()
    assert ready.starts() == ["Hey Jarvis"]  # starts a voice turn
    assert interrupted().log[0] == ("script.execute", "interrupt")  # silences speech
    follow_up = follow_up_turn()
    follow_up.log.clear()
    follow_up.wake_word()  # takes over a follow-up turn
    fired = {"id": "barge_in", "event_type": "wake_word_in_follow_up"}
    assert ("event.trigger", fired) in follow_up.log


# SPK-AC10
def test_an_interruption_fires_barge_in() -> None:
    device = interrupted()
    (event,) = device.config["event"]
    assert event["name"] == "barge_in"
    assert event["event_types"] == ["wake_word", "wake_word_in_follow_up"]
    assert "internal" not in event
    assert ("event.trigger", {"id": event["id"], "event_type": "wake_word"}) in device.log


# SPK-AC11, AC 4
def test_one_new_turn_starts_when_the_gateway_ends_the_old_one() -> None:
    device = interrupted()
    assert ("switch.turn_off", "amplifier") in device.log  # the playback stops
    (script,) = [s for s in device.config["script"] if s["id"] == "interrupt"]
    assert script["mode"] == "single"
    assert [value for kind, value in device.log if kind == "wait"] == ["1800ms"]
    # Audio on its way would hold up the end of the old turn: it is dropped meanwhile.
    wait = device.log.index(("wait", "1800ms"))
    assert device.log[wait + 1 : wait + 3] == [("speaker.stop", "loudspeaker"), ("delay", "10ms")]
    assert "on_event" not in str(device.log)  # the gateway ended it
    assert device.starts() == ["Hey Jarvis"]


# SPK-AC11
def test_a_silent_gateway_is_not_waited_for() -> None:
    device = interrupted(gateway_ends_turn=False)
    kinds = [kind for kind, _ in device.log]
    first_wait = kinds.index("wait")
    # The rest of the 2 seconds is for what follows.
    assert device.log[first_wait] == ("wait", "1800ms")
    # Audio that still arrives is dropped, or the old turn would not end.
    drop = ["speaker.stop", "delay"]
    assert kinds[first_wait + 1 : first_wait + 6] == [*drop, "lambda", *drop]
    code = str(device.log[first_wait + 3][1])
    assert "VOICE_ASSISTANT_TTS_STREAM_END" in code
    assert "VOICE_ASSISTANT_RUN_END" in code
    assert "on_event" in code
    assert device.starts() == ["Hey Jarvis"]


# SPK-AC11
def test_an_interruption_without_a_gateway_starts_nothing() -> None:
    device = Device(connected=False, turn=True)
    device.script("interrupt")
    assert device.starts() == []


# SPK-AC23
def test_mute_pressed_during_an_interruption_starts_no_turn() -> None:
    device = Device(turn=True, muted=True, flags=("stream_open", "speech_playing"))
    device.script("interrupt")
    assert device.starts() == []


# SPK-AC29
@pytest.mark.parametrize("gateway_ends_turn", [True, False])
def test_the_amplifier_stays_off_until_the_next_answer(gateway_ends_turn: bool) -> None:
    device = interrupted(gateway_ends_turn=gateway_ends_turn)
    # Off before the first wait, or the old turn's speech is heard while waiting.
    off = device.log.index(("switch.turn_off", "amplifier"))
    assert off < device.log.index(("wait", "1800ms"))
    assert device.starts() == ["Hey Jarvis"]
    assert ("switch.turn_on", "amplifier") not in device.log

    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    assert ("switch.turn_on", "amplifier") in device.log


# SPK-AC5: ESPHome would take the new answer's stream for ended and cut it at a gap.
@pytest.mark.parametrize("start", ["wake_word", "speak", "follow_up"])
def test_every_turn_forgets_the_stream_of_an_earlier_one(start: str) -> None:
    device = Device()
    if start == "follow_up":
        device = follow_up_turn()
        device.log = device.log[device.log.index(("script.execute", "follow_up")) + 1 :]
    else:
        getattr(device, start)()
    before = device.log[: [kind for kind, _ in device.log].index("start")]
    assert before[-1] == ("lambda", "homespeaker::forget_stream(*id(assistant));")
    assert "forget_stream.h" in device.config["esphome"]["includes"]


# A commit, not a branch, so that a build does not change by itself.
def test_the_echo_canceller_is_pinned_to_a_commit() -> None:
    (source,) = speaker()["external_components"]
    assert "aec_speexdsp" in source["components"]
    assert re.fullmatch(r"[0-9a-f]{40}", source["source"]["ref"])


# SPK-AC9: the ES7210 sends its inputs in the order 1, 3, 2, 4.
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
    assert not device.limit  # `turn_limit` is not in the log, and must not start either


# The follow-up turn


def answer_plays(device: Device) -> Device:
    """A turn of the wake word whose recording has ended and whose answer plays."""
    device.wake_word()
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.audio = True
    device.tick()
    return device


def turn_over(device: Device) -> None:
    """The gateway has ended the turn, and its speech has played."""
    device.turn = False
    device.audio = False
    device.tick()


def follow_up_turn() -> Device:
    """A follow-up turn that has just started."""
    device = answer_plays(Device())
    device.listen()
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis", "follow-up"]
    return device


# SPK-AC30, AC 2
@pytest.mark.parametrize("calls", [1, 2])
def test_a_follow_up_turn_starts_after_the_answer_and_the_pause(calls: int) -> None:
    device = answer_plays(Device())
    for _ in range(calls):
        device.listen(450)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis"]  # the answer still plays

    turn_over(device)
    assert device.starts() == ["Hey Jarvis"]  # the pause is not over
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis", "follow-up"]
    assert device.log.index(("delay", "450ms")) < device.log.index(("start", "follow-up"))
    (script,) = [s for s in device.config["script"] if s["id"] == "follow_up"]
    assert script["mode"] == "restart"

    # The follow-up turn earns no further one by itself.
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis", "follow-up"]


# SPK-AC30: the tick may not yet have seen the answer play
def test_listen_counts_before_the_answer_is_seen_to_play() -> None:
    device = Device()
    device.wake_word()
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.listen()
    device.audio = True
    device.tick()
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis", "follow-up"]


# SPK-AC30, AC 2
def test_no_follow_up_turn_starts_without_a_call_of_listen() -> None:
    device = answer_plays(Device())
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis"]


# SPK-AC31, AC 2
def test_listen_outside_a_voice_turn_starts_nothing() -> None:
    device = Device()
    device.listen()
    device.tick()
    device.pause_passes()
    assert device.starts() == []


# SPK-AC31
def test_listen_in_a_say_turn_starts_nothing() -> None:
    device = Device()
    device.speak()
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.audio = True
    device.tick()
    device.listen()
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["say"]


# SPK-AC31
@pytest.mark.parametrize("stream_opens", [False, True])
def test_listen_in_a_turn_that_plays_no_speech_starts_nothing(stream_opens: bool) -> None:
    device = Device()
    device.wake_word()
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    if stream_opens:
        device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.listen()
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis"]

    # Nor after a later turn that plays an answer and does not ask.
    answer_plays(device)
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis", "Hey Jarvis"]


# A speaker that is interrupting, muted or without its gateway when `listen` is called
# does not note the call (SPK-B28, SPK-B30)
@pytest.mark.parametrize("state", ["interrupting", "muted", "lost"])
def test_listen_is_not_noted_on_a_speaker_that_cannot_listen(state: str) -> None:
    device = answer_plays(Device())
    device.interrupting = state == "interrupting"
    device.muted = state == "muted"
    device.connected = state != "lost"
    device.listen()
    device.interrupting, device.muted, device.connected = False, False, True
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis"]


def press_mute_twice(device: Device) -> None:
    device.press(9)
    device.press(9)


def lose_the_gateway(device: Device) -> None:
    """The device stays `connected`, as if the gateway were back at once: only the
    loss itself can then have dropped the follow-up turn."""
    device.run(device.config["voice_assistant"]["on_client_disconnected"])


DROPS = {
    "mute": lambda device: device.press(9),
    "mute_undone": press_mute_twice,
    "lost_gateway": lose_the_gateway,
}


# SPK-AC32, AC 2, AC 9
@pytest.mark.parametrize("moment", ["answer", "pause"])
@pytest.mark.parametrize("drop", DROPS)
def test_a_due_follow_up_turn_is_dropped(drop: str, moment: str) -> None:
    device = answer_plays(Device())
    device.listen()
    if moment == "answer":
        DROPS[drop](device)
        turn_over(device)
    else:
        turn_over(device)
        DROPS[drop](device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis"]


# SPK-AC32, AC 9: the gateway calls `listen` only once its answer is sent, so a press
# and release during the turn comes before the call
@pytest.mark.parametrize("moment", ["recording", "answer"])
@pytest.mark.parametrize("turn", ["wake_word", "follow_up"])
def test_mute_undone_before_listen_is_called_is_not_forgotten(turn: str, moment: str) -> None:
    if turn == "follow_up":
        device = follow_up_turn()
    else:
        device = Device()
        device.wake_word()
    if moment == "recording":
        press_mute_twice(device)
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.audio = True
    device.tick()
    if moment == "answer":
        press_mute_twice(device)
    device.listen()
    turn_over(device)
    started = device.starts()
    device.pause_passes()
    assert device.starts() == started

    # The next turn of the wake word is listened after again.
    answer_plays(device)
    device.listen()
    turn_over(device)
    device.pause_passes()
    assert device.starts() == [*started, "Hey Jarvis", "follow-up"]


# SPK-AC32
def test_an_interruption_drops_the_follow_up_turn() -> None:
    device = answer_plays(Device())
    device.listen()
    device.wake_word()
    assert device.starts() == ["Hey Jarvis", "Hey Jarvis"]
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis", "Hey Jarvis"]


# SPK-AC32
@pytest.mark.parametrize(("start", "phrase"), [("wake_word", "Hey Jarvis"), ("speak", "say")])
def test_another_turn_in_the_pause_drops_the_follow_up_turn(start: str, phrase: str) -> None:
    device = answer_plays(Device())
    device.listen()
    turn_over(device)
    getattr(device, start)()
    turn_over(device)
    device.pause_passes()
    assert device.starts() == ["Hey Jarvis", phrase]


# SPK-AC3, AC 11
def test_a_follow_up_turn_sends_what_is_then_said() -> None:
    device = answer_plays(Device())
    device.listen()
    turn_over(device)
    assert device.starts() == ["Hey Jarvis"]  # the call and the answer alone send nothing
    device.mic_muted = True
    device.limit = False
    device.pause_passes()
    assert device.turn
    assert device.flags["turn_recording"]
    assert not device.mic_muted
    assert device.limit
    assert turn_ends(device)  # SPK-B8


# SPK-AC8: only a follow-up turn that still records is given 40 seconds
def test_a_follow_up_turn_that_records_is_given_40_seconds() -> None:
    device = follow_up_turn()
    assert device.limit_seconds == 40
    assert turn_ends(device)

    # Once its recording has ended it is 30 seconds, from the last speech too.
    device = follow_up_turn()
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    assert device.limit_seconds == 30
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.audio = True
    device.limit_seconds = 0
    device.tick()
    assert device.limit_seconds == 30

    # And the next turn of the wake word has 30.
    turn_over(device)
    device.wake_word()
    assert device.limit_seconds == 30


# SPK-AC8: at the longest wait that may be set, the speaker still outwaits the gateway
def test_a_follow_up_turn_outlasts_the_gateways_longest_recording() -> None:
    wait = Settings.model_json_schema()["properties"]["SPEAKER_FOLLOW_UP_SECONDS"]
    # The gateway's wall-clock guard for a whole recording (`voice/detector.py`).
    gateway_guard = wait["maximum"] + MAX_SPEECH_SECONDS + TOTAL_GUARD_MARGIN_SECONDS
    assert follow_up_turn().limit_seconds > gateway_guard


# SPK-AC33, SPK-AC8, AC 8
def test_the_wake_word_takes_over_a_follow_up_turn() -> None:
    device = follow_up_turn()
    device.limit = False
    device.log.clear()
    device.wake_word()
    fired = {"id": "barge_in", "event_type": "wake_word_in_follow_up"}
    assert ("event.trigger", fired) in device.log
    assert device.starts() == []
    assert device.turn
    assert device.limit  # the 30 seconds start at the wake word
    assert device.limit_seconds == 30
    # From now on it is a turn of the wake word, so a second one does nothing.
    device.log.clear()
    device.wake_word()
    assert device.log == []
    assert turn_ends(device)


# SPK-AC33
def test_the_wake_word_does_nothing_once_a_follow_up_recording_has_ended() -> None:
    device = follow_up_turn()
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    device.log.clear()
    device.wake_word()
    assert device.log == []


# SPK-AC33, SPK-AC35
@pytest.mark.parametrize("presses", [1, 2])
def test_the_wake_word_leaves_a_silenced_follow_up_turn(presses: int) -> None:
    device = follow_up_turn()
    for _ in range(presses):
        device.press(9)
    device.log.clear()
    device.wake_word()
    assert device.log == []


# SPK-AC10: in a follow-up turn too, the wake word over an answer is an interruption
def test_the_wake_word_interrupts_a_follow_up_answer() -> None:
    device = follow_up_turn()
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    device.run(device.config["voice_assistant"]["on_tts_stream_start"])
    device.audio = True
    device.tick()
    device.log.clear()
    device.wake_word()
    fired = {"id": "barge_in", "event_type": "wake_word"}
    assert ("event.trigger", fired) in device.log
    assert device.starts() == ["Hey Jarvis"]


# SPK-AC35, AC 9
def test_mute_silences_a_follow_up_turn_to_the_end_of_its_recording() -> None:
    device = follow_up_turn()
    device.press(9)
    assert device.mic_muted
    device.press(9)
    assert not device.muted
    assert device.mic_muted  # nothing more of this turn is sent

    device.log.clear()
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    assert ("microphone.unmute", "mic") in device.log  # the wake word can stop the answer
    turn_over(device)
    device.log.clear()
    device.wake_word()
    assert device.starts() == ["Hey Jarvis"]
    assert ("microphone.mute", "mic") not in device.log  # the new turn sends again


# The ring

STATES = (
    "speaking",
    "no_wifi",
    "no_gateway",
    "muted",
    "listening",
    "follow_up",
    "thinking",
    "ready",
)
# The colour (red, green, blue) and the effect of each state.
LOOKS = {
    "speaking": (("0%", "100%", "0%"), "none"),
    "no_wifi": (("100%", "0%", "0%"), "Slow pulse"),
    "no_gateway": (("100%", "40%", "0%"), "Slow pulse"),
    "muted": (("100%", "0%", "0%"), "none"),
    "listening": (("0%", "0%", "100%"), "none"),
    "follow_up": (("0%", "0%", "100%"), "Slow pulse"),
    "thinking": (("60%", "0%", "100%"), "Fast pulse"),
    "ready": (("100%", "100%", "100%"), "none"),
}


def look(turn_on: Node) -> tuple[tuple[str, str, str], str]:
    return (turn_on["red"], turn_on["green"], turn_on["blue"]), turn_on["effect"]


# SPK-AC14, AC 5, AC 10
def test_the_eight_states_each_have_a_look_of_their_own() -> None:
    shown = set()
    for state in STATES:
        device = Device()
        device.ring["ring_state"] = state
        device.script("show_state")
        assert [look(turn_on) for turn_on in device.looks] == [LOOKS[state]]
        shown.add(look(device.looks[0]))
    assert len(shown) == len(STATES)


ANSWER = ("stream_open", "speech_playing")
RECORDING = ("turn_recording",)
FOLLOW_UP = ("turn_recording", "turn_is_follow_up")


# A speaker's situation, and the one state the ring then shows.
RING_CASES: list[tuple[dict[str, Any], str]] = [
    # SPK-AC15: speaking comes first
    ({"turn": True, "flags": ANSWER}, "speaking"),
    ({"turn": True, "flags": ANSWER, "muted": True, "wifi": False}, "speaking"),
    # SPK-AC16
    ({"wifi": False, "connected": False, "muted": True}, "no_wifi"),
    # SPK-AC17: a log reader is not a gateway, so `connected` stays false
    ({"connected": False, "muted": True}, "no_gateway"),
    # SPK-AC18
    ({"muted": True}, "muted"),
    ({"muted": True, "turn": True, "flags": RECORDING}, "muted"),
    ({"muted": True, "turn": True}, "muted"),  # ahead of thinking too
    # SPK-AC19
    ({"turn": True, "flags": RECORDING}, "listening"),
    # SPK-AC20: recording over, a `say` turn, or after an interruption
    ({"turn": True}, "thinking"),
    ({"turn": True, "flags": ("turn_recording", "turn_is_say")}, "thinking"),
    ({"turn": True, "flags": RECORDING, "interrupting": True}, "thinking"),
    # SPK-AC21
    ({}, "ready"),
    # SPK-AC34, AC 10: only while a follow-up turn sends sound
    ({"turn": True, "flags": FOLLOW_UP}, "follow_up"),
    ({"turn": True, "flags": FOLLOW_UP, "muted": True}, "muted"),
    ({"turn": True, "flags": (*FOLLOW_UP, "follow_up_silenced")}, "thinking"),
    ({"turn": True, "flags": ("turn_is_follow_up",)}, "thinking"),
    ({"turn": True, "flags": FOLLOW_UP, "interrupting": True}, "thinking"),
    ({"flags": ("turn_is_follow_up",)}, "ready"),
]


# SPK-AC15, SPK-AC16, SPK-AC17, SPK-AC18, SPK-AC19, SPK-AC20, SPK-AC21, AC 5
@pytest.mark.parametrize(("state", "expected"), RING_CASES)
def test_the_ring_shows_the_first_state_that_holds(state: dict[str, Any], expected: str) -> None:
    device = Device(**state)
    device.tick()
    assert [look(turn_on) for turn_on in device.looks] == [LOOKS[expected]]


# SPK-AC34, SPK-AC19, AC 10
def test_the_ring_follows_a_follow_up_turn() -> None:
    def shown(device: Device) -> tuple[tuple[str, str, str], str]:
        device.tick()
        return look(device.looks[-1])

    device = answer_plays(Device())
    device.listen()
    turn_over(device)
    assert shown(device) == LOOKS["ready"]  # the pause
    device.pause_passes()
    assert shown(device) == LOOKS["follow_up"]
    device.wake_word()
    assert shown(device) == LOOKS["listening"]
    device.run(device.config["voice_assistant"]["on_stt_vad_end"])
    assert shown(device) == LOOKS["thinking"]


# SPK-AC21
def test_the_ring_is_updated_only_on_a_change_of_state() -> None:
    device = Device()
    device.tick()
    device.tick()
    device.wifi = False
    device.tick()
    assert [look(turn_on) for turn_on in device.looks] == [LOOKS["ready"], LOOKS["no_wifi"]]
    assert float(device.looks[0]["brightness"].removesuffix("%")) < 50  # dim
    (interval,) = device.config["interval"]
    assert interval["interval"] == "100ms"
    (ring,) = device.config["light"]
    assert (ring["platform"], ring["pin"], ring["num_leds"]) == (
        "esp32_rmt_led_strip",
        "GPIO38",
        7,
    )


# The buttons


def button(pin: int) -> dict[str, Any]:
    (found,) = [b for b in speaker()["binary_sensor"] if b["pin"]["number"] == pin]
    return dict(found)


@pytest.mark.parametrize("pin", [9, 10, 11])
def test_the_buttons_are_read_from_the_io_expander(pin: int) -> None:
    found = button(pin)
    assert found["pin"]["tca9555"] == "expander"
    assert found["pin"]["inverted"] is True
    assert found["filters"] == [{"delayed_on": "20ms"}]


# SPK-AC22, SPK-AC23, SPK-AC24, AC 6
def test_the_mute_button_switches_between_muted_and_unmuted() -> None:
    device = Device()
    device.press(9)
    assert (device.muted, device.mic_muted) == (True, True)
    device.tick()
    assert look(device.looks[-1]) == LOOKS["muted"]  # the ring shows it
    device.wake_word()
    assert device.starts() == []
    device.press(9)
    assert (device.muted, device.mic_muted) == (False, False)


# SPK-AC24
def test_only_apply_mute_unmutes_the_microphone() -> None:
    device = Device(turn=True, flags=RECORDING)
    device.press(9)
    assert device.mic_muted
    config = speaker()
    config["script"] = [s for s in config["script"] if s["id"] != "apply_mute"]
    assert "microphone.unmute" not in keys(config)


# SPK-AC26
def test_a_muted_speaker_is_muted_again_after_a_restart() -> None:
    config = speaker()
    (mute_switch,) = [s for s in config["switch"] if s.get("id") == "mic_muted"]
    assert mute_switch["restore_mode"] == "RESTORE_DEFAULT_OFF"
    assert config["preferences"]["flash_write_interval"] == "0s"
    assert config["esphome"]["on_boot"]["priority"] == -100
    device = Device(muted=True)
    device.boot()
    kinds = [kind for kind, _ in device.log]
    assert device.mic_muted
    assert kinds.index("microphone.mute") < kinds.index("micro_wake_word.start")


# SPK-AC26
def test_a_muted_speaker_stays_muted_after_a_say_turn() -> None:
    device = Device(muted=True)
    device.speak()
    device.turn = False
    device.tick()
    assert device.mic_muted


# The volume


# SPK-AC27, AC 6
@pytest.mark.parametrize(
    ("step", "pin", "expected"),
    [(6, 11, 7), (6, 10, 5), (10, 11, 10), (1, 10, 1)],
)
def test_a_volume_button_moves_the_volume_one_step(step: int, pin: int, expected: int) -> None:
    (number,) = speaker()["number"]
    assert (number["min_value"], number["max_value"], number["step"]) == (1, 10, 1)
    assert number["initial_value"] == 6
    device = Device(step=step)
    device.press(pin)
    assert device.step == expected
    assert device.volume == pytest.approx(0.50 + 0.03 * expected)


# SPK-AC28, AC 6
def test_the_volume_is_kept_over_a_restart() -> None:
    config = speaker()
    (number,) = config["number"]
    assert number["restore_value"] is True
    assert config["preferences"]["flash_write_interval"] == "0s"
    device = Device(step=3)
    device.boot()
    assert device.volume == pytest.approx(0.59)

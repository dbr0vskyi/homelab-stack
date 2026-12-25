"""What the history command prints (feedback-recording.spec.md).

For each version of a prompt that the answers carried: the share of passes of the
answers chosen at random, and the thumbs and findings. An answer is counted once,
by its latest line; the history is in the order written.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import datetime

from homespeaker.evaluation.judge import QUALITIES
from homespeaker.feedback.history import Line
from homespeaker.judging.waiting import ChosenFor

# A share of fewer results says too little.
ENOUGH = 20


def lines(found: Iterable[Line], first: datetime, end: datetime) -> list[str]:
    """The report of the answers asked from `first` to before `end`."""
    # A later line of the same answer and name, and judge, replaces the earlier one.
    latest: dict[tuple[object, ...], Line] = {}
    for line in found:
        if first <= line.asked_at < end:
            key = (line.asked_at, line.way_in, line.name, line.judge_model, line.prompt_version)
            latest[key] = line
    by_prompt: dict[str, list[Line]] = {}
    for line in latest.values():
        prompts = [f"{name}@{version}" for name, version in line.prompts.items()]
        for prompt in prompts or ["unknown prompt"]:
            by_prompt.setdefault(prompt, []).append(line)
    report = []
    for prompt, of_prompt in sorted(by_prompt.items()):
        report.append(prompt)
        report += _shares(of_prompt)
        report.append(_count("thumbs", of_prompt, "thumb"))
        report.append(_count("findings", of_prompt, "reaction"))
    return report or ["No feedback for this time."]


def _shares(of_prompt: Sequence[Line]) -> list[str]:
    """A line for each quality and judge, of the random answers alone."""
    judged: dict[tuple[str, str, str], list[Line]] = {}
    for line in of_prompt:
        if line.name in QUALITIES and line.chosen_for is ChosenFor.RANDOM:
            judge = (line.name, line.judge_model or "", line.prompt_version or "")
            judged.setdefault(judge, []).append(line)
    report = []
    for (quality, model, version), results in sorted(judged.items()):
        verdicts = Counter(line.verdict for line in results)
        decided = [line for line in results if line.verdict in ("pass", "fail")]
        share = "not enough yet"
        if len(decided) >= ENOUGH:
            fewer = sum(line.fewer_earlier for line in decided)
            share = (
                f"{verdicts['pass'] / len(decided):.0%} pass of {len(decided)},"
                f" {fewer} with fewer earlier exchanges"
            )
        report.append(
            f"  {quality}, {model} (prompt {version}): {share};"
            f" unknown {verdicts['unknown']}, error {verdicts['error']}"
        )
    return report


def _count(title: str, of_prompt: Sequence[Line], name: str) -> str:
    """The `good` and `bad` of the thumbs or the findings, one for each answer."""
    verdicts = Counter(line.verdict for line in of_prompt if line.name == name)
    return f"  {title}: {verdicts['good']} good, {verdicts['bad']} bad"

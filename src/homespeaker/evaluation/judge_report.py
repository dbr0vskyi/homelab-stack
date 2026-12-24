"""The judge's view of a saved report, and the safe write (model-judge.spec.md).

A report is read into the models of `report.py`. Here each answered run becomes
what the judge is asked about, and the judge's scores are put back into the run.
"""

from __future__ import annotations

import os
import stat
import tempfile
from collections.abc import Sequence
from pathlib import Path

from homespeaker.conversation import Exchange
from homespeaker.evaluation.interface import ToolCall
from homespeaker.evaluation.judge import QUALITIES, ToJudge
from homespeaker.evaluation.report import CaseResult, Report, RunResult, Score


def is_answered(run: RunResult) -> bool:
    """Whether there is something to judge: an answer with more than white space."""
    return run.answer is not None and run.answer.strip() != ""


def to_judge(report: Report, case: CaseResult, run: RunResult) -> ToJudge:
    """What the judge may be told about one answered run: nothing of any score."""
    # An older report lacks `earlier` and `tool_calls`, and pydantic then fills in an
    # empty list. `model_fields_set` names the fields the file really had, so that
    # "not known" is not told to the judge as "there were none".
    earlier = None
    if "earlier" in run.model_fields_set:
        earlier = [Exchange(one.question, one.answer) for one in run.earlier]
    tool_calls = None
    if "tool_calls" in run.model_fields_set:
        tool_calls = [ToolCall(one.name, one.arguments, one.result) for one in run.tool_calls]
    # The words to judge, and whether they are read aloud (None: not known).
    spoken: bool | None
    if run.spoken is not None and run.spoken.strip():
        # The part that is read aloud stands apart from the longer written answer.
        answer, spoken = run.spoken, True
    else:
        answer = run.answer or ""
        if "voice-agent" in report.prompts:
            spoken = True
        elif "chat-agent" in report.prompts or "background-task" in report.prompts:
            spoken = False
        else:
            spoken = None
    return ToJudge(
        question=run.question,
        answer=answer,
        spoken=spoken,
        earlier=earlier,
        asked_at=run.asked_at,
        tool_calls=tool_calls,
        notes=case.judge,
    )


def set_judge_scores(run: RunResult, added: Sequence[Score]) -> None:
    """Replace the judge's scores of a run, keeping those of code, people and others."""
    kept = [
        score
        for score in run.scores
        if not (score.annotator_kind == "LLM" and score.name in QUALITIES)
    ]
    scores = [*kept, *added]
    # Assigned, not appended to: pydantic then counts `scores` among the fields that
    # are set, so it is written. A run with nothing to change is left as it was.
    if scores != run.scores:
        run.scores = scores


def replace_file(path: Path, text: str) -> None:
    """Write `text` to `path` so that the file there is never half written.

    The text goes to a new file in the same folder, which then takes the place of
    the old one in one step. A stop or a full disk leaves the old file.
    """
    target = path.resolve()  # a link stays a link: the file it names is replaced
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=f"{target.name}.", suffix=".tmp")
    os.close(handle)
    temporary = Path(name)
    try:
        temporary.write_text(text, encoding="utf-8")
        # `mkstemp` makes a file that only its owner may read, and `replace` keeps the
        # mode of the new file. So the old file's mode is copied to it first.
        if target.exists():
            temporary.chmod(stat.S_IMODE(target.stat().st_mode))
        temporary.replace(target)
    finally:
        # After `replace` there is nothing left to remove.
        temporary.unlink(missing_ok=True)

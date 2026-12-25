"""The `homespeaker` command line."""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Callable, Collection, Sequence
from contextlib import AbstractContextManager, nullcontext
from datetime import date, datetime, time, timedelta
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import ValidationError

from homespeaker.logs import configure_logging
from homespeaker.records import FailedTurn, TurnResult
from homespeaker.redaction import redacted_logs
from homespeaker.settings import Settings, describe
from homespeaker.trams import TimetableUnavailableError, UnknownStopError, next_departures

if TYPE_CHECKING:  # for the types alone: `eval` imports these when it runs (TRAM-B31)
    from homespeaker.evaluation.interface import AnswerFunction, WithBefore
    from homespeaker.evaluation.report import Report

EXIT_OK = 0
EXIT_MODEL_FAILED = 1
EXIT_EVALUATION_FAILED = 1
EXIT_NOT_ACCEPTED = 1  # a report that may not become a score
EXIT_NOT_SENT = 1  # Phoenix did not take a report
EXIT_NO_TIMETABLE = 1
EXIT_SAY_FAILED = 1
EXIT_THINK_FAILED = 1
EXIT_UNREADABLE_PROMPT = 1
EXIT_BAD_SETTINGS = 2  # also wrong arguments, as argparse uses 2 for those
EXIT_UNKNOWN_STOP = 2
EXIT_UNKNOWN_CASE = 2  # no group or no case of that name
EXIT_UNKNOWN_ANSWER = 2  # no marked answer has that id


def _load_settings() -> Settings | None:
    """Read the settings, or name the variables that are not valid and return `None`."""
    try:
        settings = Settings()
    except ValidationError as error:
        # CFG-B4 and CFG-B5: name each bad variable, never echo its value.
        # `error.errors()` holds the input value, so only `loc` and `msg` are used.
        print("Invalid settings:", file=sys.stderr)
        for problem in error.errors(include_input=False, include_url=False):
            variable = ".".join(str(part) for part in problem["loc"])
            print(f"  {variable}: {problem['msg']}", file=sys.stderr)
        return None
    configure_logging(settings.log_level)
    return settings


def _config(_: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    for line in describe(settings):
        print(line)
    return EXIT_OK


def _prompts(_: argparse.Namespace) -> int:
    """`homespeaker prompts`: list each prompt with its version and model."""
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker import prompts

    # No key is checked: nothing is asked of a model (PRM-B16).
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    # The model that each setting of a model holds now, by the variable's name.
    models: dict[str, str] = {
        info.alias: getattr(settings, name)
        for name, info in Settings.model_fields.items()
        if info.alias in prompts.MODEL_SETTINGS
    }
    exit_code = EXIT_OK
    for name in prompts.FILES:
        print(name)
        try:
            prompt = prompts.load(name)
        except OSError, UnicodeDecodeError:
            print("  cannot be read")
            exit_code = EXIT_UNREADABLE_PROMPT
            continue
        facts = prompt.metadata
        print(f"  version: {prompt.version}")
        print(f"  purpose: {facts.purpose or 'not set'}")
        print(f"  used_by: {facts.used_by or 'not set'}")
        print(f"  model: {models.get(facts.model_setting or '', 'not set')}")
    return exit_code


def _ask(args: argparse.Namespace) -> int:
    # Imported here: the Claude SDK and OpenTelemetry take about 0.6 seconds to load,
    # and `trams next` has to end within half a second (TRAM-B31).
    from homespeaker.agent import ModelCallError, default_tools, make_client, run_turn
    from homespeaker.tracing import send_trace

    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    if settings.anthropic_api_key is None:
        print("Missing setting: ANTHROPIC_API_KEY", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    question: str = args.question
    if not question.strip():
        print("The question is empty.", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    # CFG-B5: a library or a tool may log a line that holds a key.
    with redacted_logs(settings):
        turn: TurnResult | FailedTurn
        try:
            turn = run_turn(
                question,
                settings=settings,
                client=make_client(settings),
                tools=default_tools(settings),
            )
        except ModelCallError as error:
            turn = error.turn
            print(f"Model call failed: {error}", file=sys.stderr, flush=True)
            exit_code = EXIT_MODEL_FAILED
        else:
            # Without `flush`, text for a pipe stays in a buffer until the program ends.
            print(turn.answer, flush=True)
            exit_code = EXIT_OK
        # AGT-B24: last, because sending may take seconds and nobody should wait for it.
        send_trace(question, turn, settings)
    return exit_code


def _eval(args: argparse.Namespace) -> int:
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent import make_client, read_instructions
    from homespeaker.agent_evaluation import (
        PRICES,
        REPORT_PATH,
        SUITES_PATH,
        answer_function,
        brain_part,
        comparison_to_text,
        measured,
        suite_report_path,
        unmeasured_prompt,
    )
    from homespeaker.evaluation.report import compare, passes, read_report, to_text, write_report
    from homespeaker.evaluation.runner import run_cases
    from homespeaker.evaluation.scores import (
        ScoreFileError,
        accepted_shares,
        read_score,
        score_path,
    )
    from homespeaker.evaluation.suites import SuiteError, find_suites

    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    if settings.anthropic_api_key is None:
        print("Missing setting: ANTHROPIC_API_KEY", file=sys.stderr)
        return EXIT_BAD_SETTINGS

    # Read before anything is run or written: the path may name the report file
    # that this evaluation writes over.
    earlier_path: Path | None = args.compare
    earlier = None
    if earlier_path is not None:
        try:
            earlier = read_report(earlier_path)
        except ValidationError as error:
            # Without the input: the path may name a file that holds a key.
            cause = error.errors(include_input=False, include_url=False)[0]["msg"]
            print(f"Cannot read the report {earlier_path}: {cause}", file=sys.stderr)
            return EXIT_BAD_SETTINGS
        except (OSError, UnicodeDecodeError) as error:
            print(f"Cannot read the report {earlier_path}: {error}", file=sys.stderr)
            return EXIT_BAD_SETTINGS
    try:
        suites = find_suites(SUITES_PATH)
    except SuiteError as error:
        print(f"Cannot load the suites: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    problem = unmeasured_prompt(suites)
    if problem is not None:
        print(problem, file=sys.stderr)
        return EXIT_BAD_SETTINGS
    name: str = args.suite
    if name not in suites:
        _unknown_suite(name, suites)
        return EXIT_BAD_SETTINGS
    suite = suites[name]
    part = brain_part(suite)  # None for a suite of the text agent
    limit: float | None = None if args.no_limit else args.limit
    if part is None:
        model = settings.llm_model
        # Without a price no cost can be counted, so the limit would never be reached.
        if model not in PRICES and limit is not None:
            print(
                f"The price of {model} is not known, so the cost cannot be limited."
                " Use --no-limit to run without a limit.",
                file=sys.stderr,
            )
            return EXIT_BAD_SETTINGS
    else:
        # The smart agent never asks a model without a price, also without a limit (BEV-B15).
        for used in (settings.brain_model, settings.researcher_model):
            if used not in PRICES:
                print(
                    f"The price of {used} is not known, so the smart agent is not run.",
                    file=sys.stderr,
                )
                return EXIT_BAD_SETTINGS
    run_suite: partial[Report]  # `run_cases` with all but what is read below
    answering: Callable[[], AbstractContextManager[AnswerFunction | WithBefore]]
    try:
        score = read_score(score_path(name))
    except ScoreFileError as error:
        print(f"{error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    # Before the earlier report is removed: with no prompt, nothing is run (PRM-B9).
    try:
        if part is None:
            measure = measured(suite, settings)
            run_suite = partial(
                run_cases,
                suite.cases,
                model=settings.llm_model,
                instructions=read_instructions(measure.lines),
                price=PRICES.get(settings.llm_model),
                prompts=measure.prompts,
                models=measure.models,
                tools=measure.tools,
            )
            # A lambda, so that the client is made where the logs are redacted.
            answering = lambda: nullcontext(  # noqa: E731
                answer_function(settings, make_client(settings), measure.lines)
            )
        else:
            # Imported here: only a suite of the brain loads LangChain and Deep Agents.
            from homespeaker.brain import evaluation

            brain_measure = evaluation.measured(part, suite, settings)
            [model] = brain_measure.models.values()
            run_suite = partial(
                run_cases,
                suite.cases,
                model=model,
                instructions=brain_measure.instructions,
                price=PRICES[model],
                prices=PRICES,
                checks=evaluation.answer_checks(part),
                prompts=brain_measure.prompts,
                models=brain_measure.models,
                tools=brain_measure.tools,
            )
            answering = partial(evaluation.answer_function, part, settings)
    except (OSError, UnicodeDecodeError) as error:
        _unreadable_prompt(error, suite.prompts if part else ["voice-agent"])
        return EXIT_BAD_SETTINGS
    suite_path = suite_report_path(name)
    try:
        suite_path.parent.mkdir(parents=True, exist_ok=True)
        # Now, so that a run that breaks off leaves no earlier report to be accepted.
        suite_path.unlink(missing_ok=True)
    except OSError as error:
        print(f"Cannot prepare the report {suite_path}: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS

    with redacted_logs(settings), answering() as answer:
        report = run_suite(
            answer,
            suite=name,
            accepted=None if score is None else accepted_shares(score),
            limit_dollars=limit,
        )
    print(to_text(report), end="")
    comparison = None
    if earlier is not None and earlier_path is not None:
        comparison = compare(earlier, report)
        print(comparison_to_text(comparison, earlier_path), end="")
    # So that the report is out before a message about the file (stderr).
    sys.stdout.flush()
    # Each on its own, so that one that fails does not lose the other.
    unwritten: set[Path] = set()
    for path in (REPORT_PATH, suite_path):
        try:
            write_report(report, path)
        except OSError as error:
            print(f"Cannot write the report {path}: {error}", file=sys.stderr)
            unwritten.add(path)
    if args.send:
        # The result is ignored: the exit code is the verdict's (AEV-B40).
        if suite_path in unwritten:
            print("Not sent to Phoenix: the report was not written.", file=sys.stderr)
        else:
            _send_to_phoenix(name, suite_path, settings)
    # AEV-B10: every case has to pass.
    passed = passes(report, threshold=1, comparison=comparison)
    return EXIT_OK if passed else EXIT_EVALUATION_FAILED


def _send_to_phoenix(name: str, path: Path, settings: Settings) -> int:
    """Send the report at `path` of the suite `name`, or say in one line why not."""
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent_evaluation import SUITES_PATH
    from homespeaker.evaluation.suites import SuiteError, find_suite_files
    from homespeaker.evaluation_in_phoenix import NotSentError, PhoenixError, send_report

    # Read here and not handed over by `eval`: a case file that was edited during
    # the evaluation no longer fits its report.
    try:
        suites = find_suite_files(SUITES_PATH)
    except SuiteError as error:
        print(f"Cannot load the suites: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    if name not in suites:
        _unknown_suite(name, suites)
        return EXIT_BAD_SETTINGS
    suite_file, suite = suites[name]
    with redacted_logs(settings):
        try:
            send_report(name, suite, suite_file, path, settings)
        except NotSentError as error:
            print(f"Not sent to Phoenix: {error}", file=sys.stderr)
            return EXIT_BAD_SETTINGS
        except PhoenixError as error:
            print(f"Not sent to Phoenix: {error}", file=sys.stderr)
            return EXIT_NOT_SENT
    return EXIT_OK


def _eval_send(args: argparse.Namespace) -> int:
    """`homespeaker eval-send`: send a saved report of a suite to Phoenix."""
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent_evaluation import suite_report_path

    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    name: str = args.suite
    path: Path = args.report or suite_report_path(name)
    return _send_to_phoenix(name, path, settings)


def _eval_accept(args: argparse.Namespace) -> int:
    """`homespeaker eval-accept`: take the latest report of a suite as its score."""
    # Imported here for the same reason as in `_ask` (TRAM-B31). No setting is read,
    # from `.env` or the environment: all that a score holds is in the report.
    from homespeaker.agent_evaluation import SUITES_PATH, suite_report_path
    from homespeaker.evaluation.scores import CannotReadError, NotAcceptedError, accept
    from homespeaker.evaluation.suites import SuiteError, find_suites

    try:
        suites = find_suites(SUITES_PATH)
    except SuiteError as error:
        print(f"Cannot load the suites: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    name: str = args.suite
    if name not in suites:
        _unknown_suite(name, suites)
        return EXIT_BAD_SETTINGS
    try:
        path = accept(name, suite_report_path(name), base=args.base, reason=args.reason)
    except NotAcceptedError as error:
        print(f"{error}", file=sys.stderr)
        return EXIT_NOT_ACCEPTED
    except CannotReadError as error:
        print(f"{error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    print(f"Score written: {path}")
    return EXIT_OK


def _eval_check(args: argparse.Namespace) -> int:
    """`homespeaker eval-check`: the merge check of the score files. It writes nothing."""
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent_evaluation import (
        SUITES_PATH,
        brain_part,
        measured,
        unmeasured_prompt,
    )
    from homespeaker.evaluation.merge_check import Measurement, check_gone_suites, check_suite
    from homespeaker.evaluation.scores import CannotReadError
    from homespeaker.evaluation.suites import SuiteError, find_suites

    # `model_construct` gives every setting its default and reads neither `.env` nor the
    # environment: the verdict is the same on every computer, and no key is needed.
    settings = Settings.model_construct()
    try:
        suites = find_suites(SUITES_PATH)
    except SuiteError as error:
        print(f"Cannot load the suites: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    problem = unmeasured_prompt(suites)
    if problem is not None:
        print(problem, file=sys.stderr)
        return EXIT_BAD_SETTINGS
    if not suites:
        # Started in another folder, `evals/` is not found: nothing would be judged, and
        # that must not look like a pass. The scores of gone suites are still listed below.
        print(
            "Found no suite in evals/. The check has to be started in the root of the repository.",
            file=sys.stderr,
        )
    failed = False
    for name, suite in suites.items():
        part = brain_part(suite)
        measure: Measurement
        try:
            if part is None:
                measure = measured(suite, settings)
            else:
                # Imported here: only a suite of the brain loads LangChain and Deep Agents.
                from homespeaker.brain import evaluation

                measure = evaluation.measured(part, suite, settings)
        except (OSError, UnicodeDecodeError) as error:
            _unreadable_prompt(error, suite.prompts if part else ["voice-agent"])
            return EXIT_BAD_SETTINGS
        try:
            verdict = check_suite(name, suite, measure, base=args.base)
        except CannotReadError as error:
            print(f"{error}", file=sys.stderr)
            return EXIT_BAD_SETTINGS
        for line in verdict.lines:
            print(line, flush=True)
        failed = failed or verdict.failed
    try:
        gone = check_gone_suites(suites, base=args.base)
    except CannotReadError as error:
        print(f"{error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    for line in gone.lines:
        print(line, flush=True)
    if not suites:
        return EXIT_BAD_SETTINGS
    failed = failed or gone.failed
    return EXIT_EVALUATION_FAILED if failed else EXIT_OK


def _unknown_suite(name: str, suites: Collection[str]) -> None:
    """Say that there is no such suite, with the names of those there are."""
    known = ", ".join(suites) or "none"
    print(f"Unknown suite: {name}. The suites are: {known}", file=sys.stderr)


def _unreadable_prompt(error: Exception, names: Sequence[str]) -> None:
    """Say that a suite cannot be measured. Prompts are the only files that measuring reads."""
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker import prompts

    listed = ", ".join(f"{name} ({prompts.FILES[name]})" for name in names)
    word = "prompt" if len(names) == 1 else "prompts"
    print(f"Cannot read the {word} {listed}: {error}", file=sys.stderr)


def _case_eval(_: argparse.Namespace) -> int:
    """`homespeaker case-eval`: measure the check of unanswered questions."""
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent import make_client
    from homespeaker.unanswered.evaluation import CASES_PATH, CaseFileError, evaluate, load_cases

    settings = _load_settings()
    if settings is None or _missing(ANTHROPIC_API_KEY=settings.anthropic_api_key):
        return EXIT_BAD_SETTINGS
    try:
        cases = load_cases(CASES_PATH)
    except CaseFileError as error:
        print(f"Cannot load the case file {CASES_PATH}: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    with redacted_logs(settings):
        report = evaluate(make_client(settings), settings, cases)
    for line in report.lines():
        print(line)
    return EXIT_OK if report.passed else EXIT_EVALUATION_FAILED


def _reading_eval(_: argparse.Namespace) -> int:
    """`homespeaker reading-eval`: measure the reading of finished conversations."""
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent import make_client
    from homespeaker.reading.evaluation import CASES_PATH, CaseFileError, evaluate, load_cases

    settings = _load_settings()
    if settings is None or _missing(ANTHROPIC_API_KEY=settings.anthropic_api_key):
        return EXIT_BAD_SETTINGS
    try:
        cases = load_cases(CASES_PATH)
    except CaseFileError as error:
        print(f"Cannot load the case file {CASES_PATH}: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    with redacted_logs(settings):
        report = evaluate(make_client(settings), settings, cases)
    for line in report.lines():
        print(line)
    return EXIT_OK if report.passed else EXIT_EVALUATION_FAILED


def _judge(args: argparse.Namespace) -> int:
    """`homespeaker judge`: add a model's scores to a saved report."""
    settings = _load_settings()
    if settings is None or _missing(ANTHROPIC_API_KEY=settings.anthropic_api_key):
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent import make_client
    from homespeaker.evaluation.judge_command import judge_file

    with redacted_logs(settings):
        return judge_file(settings, make_client(settings), args.report)


def _judge_check(args: argparse.Namespace) -> int:
    """`homespeaker judge-check`: measure the judge against the ratings and the cases."""
    settings = _load_settings()
    if settings is None or _missing(ANTHROPIC_API_KEY=settings.anthropic_api_key):
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent import make_client
    from homespeaker.evaluation.judge_command import check_judge

    with redacted_logs(settings):
        return check_judge(
            settings, make_client(settings), kept_aside=args.kept_aside, twice=args.twice
        )


def _voice_check(args: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    if settings.anthropic_api_key is None:
        print("Missing setting: ANTHROPIC_API_KEY", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31). Pipecat logs with
    # loguru as soon as it is imported, so loguru is redirected first.
    from homespeaker.logs import forward_loguru

    forward_loguru()
    from homespeaker.voice.audio import AudioFileError
    from homespeaker.voice.check import Outcome, check_recording

    with redacted_logs(settings):
        try:
            outcome = check_recording(args.file, settings)
        except AudioFileError as error:
            print(f"{error}", file=sys.stderr)
            return EXIT_BAD_SETTINGS
    return EXIT_OK if outcome is Outcome.ANSWERED else EXIT_MODEL_FAILED


def _think(args: argparse.Namespace) -> int:
    # No key is needed: the running service has it.
    if _load_settings() is None:
        return EXIT_BAD_SETTINGS
    question: str = args.question
    if not question.strip():
        print("The question is empty.", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    import asyncio

    from homespeaker.brain.client import ask_from_terminal

    reply = asyncio.run(ask_from_terminal(question))
    if reply.failure is not None:
        print(reply.text, file=sys.stderr)
        return EXIT_THINK_FAILED
    print(reply.text)
    return EXIT_OK


def _brain(_: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None or _missing(ANTHROPIC_API_KEY=settings.anthropic_api_key):
        return EXIT_BAD_SETTINGS
    # Imported here: only this command loads LangChain and Deep Agents (BSVC-B9).
    import asyncio

    from homespeaker.brain.service import run

    with redacted_logs(settings):
        return asyncio.run(run(settings))


def _missing(**settings: object) -> bool:
    """Name each of these settings that is not set, and say whether any is."""
    names = [name for name, value in settings.items() if value is None]
    for name in names:
        print(f"Missing setting: {name}", file=sys.stderr)
    return bool(names)


def _gateway(_: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None or _missing(
        SPEAKER_HOST=settings.speaker_host,
        SPEAKER_API_KEY=settings.speaker_api_key,
        ANTHROPIC_API_KEY=settings.anthropic_api_key,
    ):
        return EXIT_BAD_SETTINGS
    # As in `_voice_check`: loguru is redirected before Pipecat is imported.
    import asyncio

    from homespeaker.logs import forward_loguru

    forward_loguru()
    from homespeaker.gateway.service import run

    with redacted_logs(settings):
        return asyncio.run(run(settings))


def _telegram(args: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    needed: dict[str, object] = {"TELEGRAM_BOT_TOKEN": settings.telegram_bot_token}
    if not args.list_accounts:
        needed["TELEGRAM_ACCOUNTS"] = settings.telegram_accounts or None
        needed["ANTHROPIC_API_KEY"] = settings.anthropic_api_key
    if _missing(**needed):
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.telegram import bot

    with redacted_logs(settings):
        return bot.list_accounts(settings) if args.list_accounts else bot.run(settings)


def _say(args: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    text: str = args.text
    if not text.strip():
        print("The text is empty.", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    import asyncio

    from homespeaker.logs import forward_loguru

    forward_loguru()
    from homespeaker.gateway.control import NoGatewayError
    from homespeaker.gateway.say import ask_gateway, say_directly

    with redacted_logs(settings):
        try:
            failure = asyncio.run(ask_gateway(text))
        except NoGatewayError:
            # Only now are the device's settings needed.
            if _missing(
                SPEAKER_HOST=settings.speaker_host, SPEAKER_API_KEY=settings.speaker_api_key
            ):
                return EXIT_BAD_SETTINGS
            failure = asyncio.run(say_directly(settings, text))
    if failure is None:
        return EXIT_OK
    print(failure, file=sys.stderr)
    return EXIT_SAY_FAILED


def _unanswered(args: argparse.Namespace) -> int:
    """`homespeaker unanswered`: list, show and delete cases and feature requests."""
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from zoneinfo import ZoneInfo

    from homespeaker.unanswered.requests import RequestStore
    from homespeaker.unanswered.store import CaseStore
    from homespeaker.unanswered.text import in_full, listing

    store = CaseStore(settings)
    store.tidy()  # STORE-B5: with 0 days every form deletes every case first
    zone = ZoneInfo(settings.timezone)
    action: str | None = args.action
    if action == "requests":
        requests = RequestStore(settings)
        if args.request_action == "delete":
            if args.all:
                requests.delete_all()
            elif not requests.delete(args.id):
                print(f"No feature request has the id {args.id}.", file=sys.stderr)
                return EXIT_UNKNOWN_CASE
            return EXIT_OK
        for line in in_full(requests.kept(), zone) or ["No feature requests."]:
            print(line)
        return EXIT_OK
    if action == "delete":
        if args.all:
            store.delete_all()
        elif not store.delete(args.id):
            print(f"No case has the id {args.id}.", file=sys.stderr)
            return EXIT_UNKNOWN_CASE
        return EXIT_OK
    cases = store.kept()
    if action == "show":
        group = [case for case in cases if case.group == args.group]
        if not group:
            print(f"No case is in the group {args.group}.", file=sys.stderr)
            return EXIT_UNKNOWN_CASE
        lines = in_full(group, zone)
    else:
        lines = listing(cases, zone) or ["No cases."]
    for line in lines:
        print(line)
    return EXIT_OK


def _marked(args: argparse.Namespace) -> int:
    """`homespeaker marked`: list, show and delete the marked answers."""
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    import json
    from zoneinfo import ZoneInfo

    from homespeaker.marked.store import AnswerStore
    from homespeaker.marked.text import in_full, listing

    # No tidying first: age never deletes what is marked, and only that is shown.
    store = AnswerStore(settings)
    zone = ZoneInfo(settings.timezone)
    action: str | None = args.action
    if action is None:
        for line in listing(store.marked(), zone) or ["No marked answers."]:
            print(line)
        return EXIT_OK
    if action == "delete" and args.all:
        store.delete_all_marked()
        return EXIT_OK
    if action == "show" and args.all:
        answers = store.marked()
        if args.json:
            print(json.dumps([answer.shown() for answer in answers], ensure_ascii=False, indent=2))
        else:
            for line in in_full(answers, zone):
                print(line)
        return EXIT_OK
    if action == "delete":
        if store.delete_marked(args.id):
            return EXIT_OK
    else:
        answer = store.get(args.id)
        if answer is not None and answer.verdict is not None:
            if args.json:
                print(json.dumps(answer.shown(), ensure_ascii=False, indent=2))
            else:
                for line in in_full([answer], zone):
                    print(line)
            return EXIT_OK
    print(f"No marked answer has the id {args.id}.", file=sys.stderr)
    return EXIT_UNKNOWN_ANSWER


def _findings(args: argparse.Namespace) -> int:
    """`homespeaker findings`: list, show and delete the findings."""
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from zoneinfo import ZoneInfo

    from homespeaker.marked.store import AnswerStore
    from homespeaker.marked.text import findings_in_full, findings_listing

    store = AnswerStore(settings)
    zone = ZoneInfo(settings.timezone)
    action: str | None = args.action
    if action is None:
        for line in findings_listing(store.with_findings(), zone) or ["No findings."]:
            print(line)
        return EXIT_OK
    if action == "delete":
        if args.all:
            store.delete_all_findings()
            return EXIT_OK
        if store.delete_finding(args.id):
            return EXIT_OK
    else:
        answer = store.get(args.id)
        if answer is not None and answer.finding is not None:
            for line in findings_in_full(answer, zone):
                print(line)
            return EXIT_OK
    print(f"No finding has the id {args.id}.", file=sys.stderr)
    return EXIT_UNKNOWN_ANSWER


def _feedback(args: argparse.Namespace) -> int:
    """`homespeaker feedback`: print what the history holds for a time."""
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.feedback import history, report

    first, end = _days(settings, args.since, args.until)
    with redacted_logs(settings):
        for line in report.lines(history.read(settings), first, end):
            print(line)
    return EXIT_OK


def _rejudge(args: argparse.Namespace) -> int:
    """`homespeaker rejudge`: judge the answers of a time that Phoenix holds."""
    settings = _load_settings()
    if settings is None or _missing(
        ANTHROPIC_API_KEY=settings.anthropic_api_key, PHOENIX_API_KEY=settings.phoenix_api_key
    ):
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent import make_client
    from homespeaker.judging import rejudge

    first, end = _days(settings, args.since, args.until)
    with redacted_logs(settings):
        return rejudge.run(settings, make_client(settings), first, end, yes=args.yes)


def _days(settings: Settings, since: date | None, until: date | None) -> tuple[datetime, datetime]:
    """Where the days from `since` to `until`, both included, begin and end.

    `until` is today unless given, and `since` 29 days before it.
    """
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from zoneinfo import ZoneInfo

    zone = ZoneInfo(settings.timezone)
    last = until or datetime.now(zone).date()
    first = since or last - timedelta(days=29)
    return (
        datetime.combine(first, time(), zone),
        datetime.combine(last + timedelta(days=1), time(), zone),
    )


def _trams_next(args: argparse.Namespace) -> int:
    # Report a bad setting here, before the function reads the settings itself.
    if _load_settings() is None:
        return EXIT_BAD_SETTINGS
    try:
        board = next_departures(args.stop, args.line)
    except UnknownStopError as error:
        if not error.stop_names:
            print(f"Unknown stop: {error.asked}. No stop has a similar name.", file=sys.stderr)
            return EXIT_UNKNOWN_STOP
        print(
            f"Unknown stop: {error.asked}. Stop names that match or are closest:",
            file=sys.stderr,
        )
        for name in error.stop_names:
            print(f"  {name}", file=sys.stderr)
        return EXIT_UNKNOWN_STOP
    except TimetableUnavailableError:
        print("The timetable is not available.", file=sys.stderr)
        return EXIT_NO_TIMETABLE

    for departure in board.departures:
        source = "live" if departure.live else "scheduled"
        print(
            f"{departure.line:>3}  {departure.headsign}  {departure.minutes_from_now} min  {source}"
        )
    if not board.departures:
        print("No departure in the next 60 minutes.")
    if board.live_data_unavailable:
        print("Live data is unavailable.")
    if board.timetable_may_be_out_of_date:
        print("The timetable may be out of date.")
    return EXIT_OK


def _finite_number(text: str) -> float:
    """An argument that is a number: not `nan` or `inf`, which no cost would ever reach."""
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        msg = f"not a number: {text!r}"
        raise argparse.ArgumentTypeError(msg)
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="homespeaker", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    config = commands.add_parser("config", help="show the settings, secrets masked")
    config.set_defaults(handler=_config)
    listing = commands.add_parser("prompts", help="list the prompts and their versions")
    listing.set_defaults(handler=_prompts)
    ask = commands.add_parser("ask", help="answer a question with the text agent")
    ask.add_argument("question", help="the question, in quotes")
    ask.set_defaults(handler=_ask)
    brain = commands.add_parser("brain", help="serve the smart agent until stopped")
    brain.set_defaults(handler=_brain)
    think = commands.add_parser("think", help="ask the running smart agent")
    think.add_argument("question", help="the question, in quotes")
    think.set_defaults(handler=_think)
    evaluate = commands.add_parser("eval", help="measure one of the agents on a suite of cases")
    evaluate.add_argument(
        "suite", nargs="?", default="voice-agent", help="name of the suite (default: voice-agent)"
    )
    spending = evaluate.add_mutually_exclusive_group()
    spending.add_argument(
        "--limit",
        type=_finite_number,
        default=2.0,
        metavar="DOLLARS",
        help="start no run once the runs made have cost this much (default: 2)",
    )
    spending.add_argument("--no-limit", action="store_true", help="run without a cost limit")
    evaluate.add_argument(
        "--compare", type=Path, metavar="PATH", help="also compare with an earlier JSON report"
    )
    evaluate.add_argument(
        "--send", action="store_true", help="also send the report to Phoenix once it is written"
    )
    evaluate.set_defaults(handler=_eval)
    sending = commands.add_parser("eval-send", help="send a saved report of a suite to Phoenix")
    sending.add_argument("suite", help="name of the suite")
    sending.add_argument(
        "--report",
        type=Path,
        metavar="PATH",
        help="a saved report of the suite (default: its latest one)",
    )
    sending.set_defaults(handler=_eval_send)
    accepting = commands.add_parser(
        "eval-accept", help="keep the latest report of a suite as its accepted score"
    )
    accepting.add_argument("suite", help="name of the suite")
    accepting.add_argument(
        "--reason",
        metavar="TEXT",
        help="why a clear drop is accepted; it is committed, so put no question, answer,"
        " name or place in it",
    )
    accepting.add_argument(
        "--base",
        default="origin/main",
        metavar="BRANCH",
        help="the branch whose score a drop is measured from (default: origin/main)",
    )
    accepting.set_defaults(handler=_eval_accept)
    checking = commands.add_parser(
        "eval-check", help="check the committed scores, with no key and no request"
    )
    checking.add_argument(
        "--base",
        default="origin/main",
        metavar="BRANCH",
        help="the branch whose scores are compared (default: origin/main)",
    )
    checking.set_defaults(handler=_eval_check)
    case_eval = commands.add_parser(
        "case-eval", help="measure the check of unanswered questions on the check cases"
    )
    case_eval.set_defaults(handler=_case_eval)
    reading_eval = commands.add_parser(
        "reading-eval", help="measure the reading of finished conversations on made-up ones"
    )
    reading_eval.set_defaults(handler=_reading_eval)
    judging = commands.add_parser("judge", help="add a model's scores to a saved report")
    judging.add_argument("report", type=Path, help="the JSON report; it is written back")
    judging.set_defaults(handler=_judge)
    judge_checking = commands.add_parser(
        "judge-check", help="measure the model judge against ratings and made-up cases"
    )
    judge_checking.add_argument(
        "--kept-aside",
        action="store_true",
        help="judge the answers kept aside, not the tuning ones",
    )
    judge_checking.add_argument("--twice", action="store_true", help="ask for every verdict twice")
    judge_checking.set_defaults(handler=_judge_check)
    voice_check = commands.add_parser(
        "voice-check", help="run a recording through speech-to-text, the agent and speech"
    )
    voice_check.add_argument("file", type=Path, help="a 16-bit PCM WAV file of a question")
    voice_check.set_defaults(handler=_voice_check)

    gateway = commands.add_parser("gateway", help="serve the home speaker until stopped")
    gateway.set_defaults(handler=_gateway)
    say = commands.add_parser("say", help="speak a text on the home speaker")
    say.add_argument("text", help="the text, in quotes")
    say.set_defaults(handler=_say)

    telegram = commands.add_parser("telegram", help="run the Telegram bot until stopped")
    telegram.add_argument(
        "--list-accounts",
        action="store_true",
        help="only print the number of each account that wrote to the bot in the last day",
    )
    telegram.set_defaults(handler=_telegram)

    unanswered = commands.add_parser(
        "unanswered",
        help="list, show and delete the questions without a useful answer and the feature requests",
    )
    unanswered.set_defaults(handler=_unanswered, action=None)
    actions = unanswered.add_subparsers(dest="action")
    show = actions.add_parser("show", help="print the cases of one group in full")
    show.add_argument("group", help='group as listed; quote a name with spaces, as "shopping list"')
    delete = actions.add_parser("delete", help="delete one case or all of them")
    which = delete.add_mutually_exclusive_group(required=True)
    which.add_argument("id", nargs="?", help="the id of one case, as listed")
    which.add_argument("--all", action="store_true", help="delete every case")
    requests = actions.add_parser("requests", help="list and delete the feature requests")
    requests.set_defaults(request_action=None)
    request_actions = requests.add_subparsers(dest="request_action")
    delete_request = request_actions.add_parser(
        "delete", help="delete one feature request or all of them"
    )
    which_request = delete_request.add_mutually_exclusive_group(required=True)
    which_request.add_argument("id", nargs="?", help="the id of one feature request, as listed")
    which_request.add_argument("--all", action="store_true", help="delete every feature request")

    marked = commands.add_parser("marked", help="list, show and delete the marked answers")
    marked.set_defaults(handler=_marked, action=None)
    marked_actions = marked.add_subparsers(dest="action")
    show_marked = marked_actions.add_parser("show", help="print one marked answer or all in full")
    which_shown = show_marked.add_mutually_exclusive_group(required=True)
    which_shown.add_argument("id", nargs="?", help="the id of one answer, as listed")
    which_shown.add_argument("--all", action="store_true", help="print every marked answer")
    show_marked.add_argument("--json", action="store_true", help="print as JSON")
    delete_marked = marked_actions.add_parser("delete", help="delete one marked answer or all")
    which_deleted = delete_marked.add_mutually_exclusive_group(required=True)
    which_deleted.add_argument("id", nargs="?", help="the id of one answer, as listed")
    which_deleted.add_argument("--all", action="store_true", help="delete every marked answer")

    findings = commands.add_parser(
        "findings", help="list, show and delete what readings of conversations found"
    )
    findings.set_defaults(handler=_findings, action=None)
    finding_actions = findings.add_subparsers(dest="action")
    show_finding = finding_actions.add_parser("show", help="print one answer and its finding")
    show_finding.add_argument("id", help="the id of one answer, as listed")
    delete_finding = finding_actions.add_parser("delete", help="delete one finding or all")
    which_finding = delete_finding.add_mutually_exclusive_group(required=True)
    which_finding.add_argument("id", nargs="?", help="the id of one answer, as listed")
    which_finding.add_argument("--all", action="store_true", help="delete every finding")

    feedback = commands.add_parser(
        "feedback", help="print the verdicts, thumbs and findings of real answers"
    )
    feedback.add_argument(
        "--since",
        type=date.fromisoformat,
        metavar="YYYY-MM-DD",
        help="the first day (default: 29 days before the last)",
    )
    feedback.add_argument(
        "--until",
        type=date.fromisoformat,
        metavar="YYYY-MM-DD",
        help="the last day (default: today)",
    )
    feedback.set_defaults(handler=_feedback)

    rejudging = commands.add_parser(
        "rejudge", help="judge the real answers that Phoenix holds, after saying the cost"
    )
    rejudging.add_argument(
        "--since",
        type=date.fromisoformat,
        required=True,
        metavar="YYYY-MM-DD",
        help="the first day",
    )
    rejudging.add_argument(
        "--until",
        type=date.fromisoformat,
        metavar="YYYY-MM-DD",
        help="the last day (default: today)",
    )
    rejudging.add_argument("--yes", action="store_true", help="do not ask before judging")
    rejudging.set_defaults(handler=_rejudge)

    trams = commands.add_parser("trams", help="Kraków tram departures")
    tram_commands = trams.add_subparsers(dest="trams_command", required=True)
    upcoming = tram_commands.add_parser("next", help="the next trams from a stop")
    upcoming.add_argument("stop", help='stop name; quote a name with spaces, as "Rondo Mogilskie"')
    upcoming.add_argument("--line", help="list only this line")
    upcoming.set_defaults(handler=_trams_next)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.handler(args)
    return result


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

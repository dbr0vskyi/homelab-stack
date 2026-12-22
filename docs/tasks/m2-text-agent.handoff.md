# Hand-off: m2-text-agent

## Problem

`homespeaker` has settings and a `config` command but no agent. The task adds a turn in which Claude may call typed Python tools (one of them the current date and time), a result record, instructions kept in a file, Langfuse tracing that may be absent or fail, and `homespeaker ask`.

## Gaps closed

- G1: `docs/specs/text-agent.spec.md` (AGT-B5, AGT-B6, AGT-B7, AGT-B10, AGT-B11, AGT-B12, AGT-B13, AGT-B14)
- G2: `docs/specs/text-agent.spec.md` (AGT-B8, AGT-B9, AGT-B20)
- G3: `docs/specs/text-agent.spec.md` (AGT-B15, AGT-B16, AGT-B17, AGT-B18, AGT-B19)
- G4: `docs/specs/text-agent.spec.md` (AGT-B1, AGT-B2, AGT-B3); `docs/specs/settings.spec.md` (CFG-B4) for an invalid setting
- G5: `docs/specs/settings.spec.md` (CFG-B2) for the default; `docs/specs/text-agent.spec.md` (AGT-B4) for its effect
- G6: `docs/specs/settings.spec.md` (CFG-B5, CFG-AC5)

## Uncertainties closed

- U1: Assumed: one model reply that asks for tools is one round, however many calls it holds (option a, the default; no owner answer). If wrong: the limit is reached too late or too early, and AGT-B10, AGT-B12 and AGT-B13 are rewritten
- U2: Assumed: a failed model call makes `ask` print one line naming the cause, never the key, and exit 1 (option a, the default; no owner answer). If wrong: scripts reading the exit code misread the failure, and AGT-B3 and its test change

## Changed documents

- `docs/specs/text-agent.spec.md`: new, AGT-B1 to AGT-B20
- `docs/specs/settings.spec.md`: CFG-B2 lists `SPEAKER_LLM_MODEL`; CFG-B4 holds for every command that reads the settings; CFG-B5 covers logs, errors and traces; CFG-AC4 and CFG-AC5 follow
- `docs/specs/overview.spec.md`: the Purpose names the text agent spec

## Decisions

- U1: default taken a (the run made no pause)
- U2: default taken a (the run made no pause)
- Criterion 5 is read as: the results of the fifth round go back to the model, which may answer; only a further request for tools ends the turn (AGT-B13)
- The date and time tool uses `SPEAKER_TIMEZONE` (triage assumption A3); one Langfuse key alone counts as none (triage assumption A4)

## Inferred behaviours

- CFG-B4, now for every command: read in `src/homespeaker/cli.py` (lines 17-27) and tested in `tests/test_cli.py` (lines 15-26) for `config`; no criterion asks it of `ask`
- AGT-B3: no criterion asks for it; it is the default of owner decision U2 (`docs/tasks/m2-text-agent.triage.md`, lines 70-73)
- AGT-B20: the task asks for the tool in prose (`docs/tasks/m2-text-agent.task.md`, line 5) and in no criterion; its time zone is the one CFG-B2 lists

## Open questions

- None

## Left to the plan

- Tokens used: one total, or input and output apart, summed over the model calls of a turn (U3, AGT-B14)
- The argument form of `ask`, and the names of the trace and its entries (U4)
- Which client libraries are added, and whether the Langfuse one fits Python 3.14 and `mypy --strict` (U5)
- A bound on how long an unreachable Langfuse delays the exit, and how a test sees that a trace holds no key (U6, AGT-B19, CFG-B5)
- An empty question, and sending the trace before the program exits (U7, AGT-B15)
- Name and place of the instructions file, found whatever the working directory is (U8, AGT-B5)
- Wording of the answer at the round limit; it is heard like any answer (U9, AGT-B6)
- A tool name the model asks for that no registered tool has: criterion 4 and AGT-B12 name only unfit arguments and a raising tool
- Two registered tools with one name; a tool function without a docstring; an argument with a default; whether the text `"3"` fits an `int` argument
- Whether a tool may run at all when its arguments do not fit (a tool may have effects)
- How a returned value that is not text becomes a tool result: the tram departures function returns records (`docs/tasks/m2-tram-departures.task.md`, line 25)
- A tool that never returns: no criterion gives a time limit
- A model reply that is empty, cut off at the output limit or a refusal; retries and time limit of a model call (AGT-B3)
- A wrong name in `SPEAKER_LLM_MODEL` is not checked when the settings are read; it would surface as a failed model call (AGT-B3)
- What a calling program gets when a model call fails, and whether that turn is traced (AGT-B15 covers turns that end with an answer)
- Whether calls asked for after the limit appear in the result record and the trace (AGT-B13, AGT-B14, AGT-B17)
- Which stream the error line of AGT-B3 goes to (`config` uses standard error, `src/homespeaker/cli.py`, lines 23-26)
- Whether an undelivered trace, or a single Langfuse key, is mentioned to the user or a log (AGT-B18, AGT-B19)
- Ways a key could reach a log or trace (CFG-B5): debug logs of the client libraries with request headers, a question or tool value that holds a key, a key the tracing library attaches to what it sends (not checked here)
- Name of the date and time tool (evaluation cases expect calls by name) and the form of what it returns, weekday included (AGT-B20)
- Two turns at once in one calling program: their records and traces stay apart
- `.env.example` lacks `SPEAKER_LLM_MODEL`; `README.md` (line 18) and `docs/setup-guide.md` (lines 43, 78) mention only `config`
- The tram departures task adds a setting on its own branch, so CFG-B2 and `src/homespeaker/settings.py` may conflict at merge

## Reach

- `src/homespeaker/cli.py` (lines 13-44): `ask` joins `config` and the exit codes; the handling of invalid settings sits inside `_config`, and CFG-B4 asks it of every command
- `src/homespeaker/__main__.py` (lines 5-7): calls `main`
- `src/homespeaker/settings.py` (lines 49-91): holds what a turn reads and gets the model setting; `describe` prints every field
- `tests/conftest.py` (lines 14-25): clears the variable of every settings field
- `tests/test_settings.py` (lines 38-47): checks the defaults one field at a time
- `tests/test_cli.py` (lines 15-49): CFG-AC4 to CFG-AC6, the first of which covers every command
- `pyproject.toml` (lines 7-12): one runtime dependency and the `homespeaker` script
- `scripts/lib/environment.sh` (lines 46-47): names the keys in the setup output

## Reading list

- `docs/specs/text-agent.spec.md` (AGT-B1 to AGT-B20, AGT-AC1 to AGT-AC20): the behaviours to build
- `docs/specs/settings.spec.md` (CFG-B2, CFG-B4, CFG-B5, CFG-B6): the model's default, exit 2 for every command, no key written out
- `docs/tasks/m2-text-agent.triage.md` (lines 9-22, 43-53): the acceptance criteria and the detail rows
- `docs/specs/dev-checks.spec.md` (DEV-B2, DEV-B7): annotations everywhere, and no network in tests, so model and Langfuse are replaced
- `src/homespeaker/cli.py` (lines 13-48): the parser and exit codes `ask` joins
- `src/homespeaker/settings.py` (lines 49-91): where the model setting goes and how secrets are held
- `tests/test_cli.py` (lines 15-49): how command tests are written
- `tests/conftest.py` (lines 14-25): the clean environment fixture
- `tests/test_settings.py` (lines 38-47): the default test to extend
- `pyproject.toml` (lines 7-27, 51-67): dependencies, mypy and pytest options
- `docs/adr/mypy-strict-for-type-checking.adr.md` (lines 15, 45): tool schemas use pydantic; a package without types needs an override
- `docs/adr/python-project-at-the-repository-root.adr.md` (lines 37-45): the package the agent's modules go into
- `docs/tasks/m2-eval-harness.task.md` (line 5): what the evaluation takes from a turn
- `docs/tasks/m2-tram-departures.task.md` (line 25): a coming tool that returns records
- `.env.example` (lines 40-52): where the new variable is listed

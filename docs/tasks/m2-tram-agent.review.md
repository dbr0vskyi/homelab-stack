# Review: m2-tram-agent

## Findings

1. `src/homespeaker/trams/web.py:53` not blocking: the 5-second limit holds for each wait, not for the whole time without data. `urlopen` applies `timeout` to each address it tries to connect to, so a server name with two unreachable addresses is given up after about 10 seconds. `urlopen` also looks the name up a second time, and only the 30-second limit bounds that lookup. Whether criterion 5 is exceeded in practice depends on the DNS records of the timetable server, which this review could not check.
2. `src/homespeaker/trams/tool.py:46` not blocking: when a line was asked for, the message "No tram leaves in the next 60 minutes." does not name the line, although other lines may leave the stop in that time. The model could pass it on as "no tram leaves at all".
3. `tests/test_golden_cases.py:140` not blocking: the test of the eleven situations checks only that the listed case ids exist. No test in this file or in `tests/test_agent_evaluation.py` checks that the fixed data still produces what the cases rely on: no departure at `Kopiec Wandy`, unavailable live data at `Czerwone Maki P+R`, and the minute values in the `matches` patterns. A change to `fixed_trams.py` could make a case measure something else and pass these tests.
4. `evals/golden.yaml:116` not blocking: the pattern of the unknown-stop cases accepts any answer holding "not" or "which". An invented departure such as "Line 4, which leaves in 5 minutes" would pass the case, provided the tool was called.

## Examined


1. `src/homespeaker/agent.py:71` the default tools are the date and time tool and the tram departures tool, and a tool's output goes back to the model as the call's result; `tests/test_trams_tool.py:95` runs `ask` with a scripted model and reads both tools and the result.
2. `src/homespeaker/trams/tool.py:41` each departure carries line, headsign, time, minutes and live or scheduled, and the result carries both notices; `tests/test_trams_tool.py:117` and `tests/test_trams_tool.py:145` read them.
3. `src/homespeaker/trams/tool.py:31` an unknown or ambiguous name gives a normal result with the suggested stop names; `tests/test_trams_tool.py:166` compares them with what `trams next` prints.
4. `src/homespeaker/trams/tool.py:37` no timetable and an empty board each give a result in words; `tests/test_trams_tool.py:180` and `tests/test_trams_tool.py:195` show the turn going on to an answer.
5. `src/homespeaker/trams/timetable.py:179` a recorded failure less than 10 minutes old stops the request, and line 182 passes the 5-second limit only when a copy exists (see finding 1 on the limit); `tests/test_trams_web.py:153` and `tests/test_trams_timetable.py:346` cover both.
6. `src/homespeaker/cli.py:153` the command runs the cases with the fixed tools, prints the text report, writes the JSON report and takes the exit code from the verdict with threshold 1; `tests/test_agent_evaluation.py:85` reads the output, the file and the code.
7. `src/homespeaker/cli.py:144` the earlier report is read before the run and compared after it, and a newly failing case fails the verdict; `tests/test_agent_evaluation.py:253` and `tests/test_agent_evaluation.py:273` show it.
8. `src/homespeaker/cli.py:104` a missing key is named and the command returns 2 before cases are loaded or run; `tests/test_agent_evaluation.py:162` checks that no model call is made.
9. `evals/golden.yaml:9` the case list holds 20 cases, and each listed situation has at least one when read against the data in `src/homespeaker/fixed_trams.py`; `tests/test_golden_cases.py:135` checks the count (see finding 3).
10. `tests/test_golden_cases.py:164` each departure case expects the tram call with its arguments, and line 180 checks that every case has `max_words`; the cases in `evals/golden.yaml` agree.
11. `src/homespeaker/evaluation/report.py:80` the fingerprint is the SHA-256 of the instructions and the report records the model; `tests/test_agent_evaluation.py:308` changes the instructions and reads both fields.
12. `src/homespeaker/tracing.py:97` an evaluation's trace gets the resource attribute `langfuse.environment` with the value `evaluation`; `tests/test_agent_evaluation.py:326` reads it on every run, including a failed one. That Langfuse shows the attribute as the environment was not checked against Langfuse.
13. `README.md:37` the section on tram departures shows a tram question to `ask`, a run of `eval` and a run with `--compare`; `tests/test_readme.py:20` checks this.

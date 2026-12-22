# The agent answers tram questions, measured on 20 golden cases

The text agent, the evaluation harness and the tram departures tool exist, each built by its own task, and none knows the others. This task joins them: `homespeaker ask` answers "when is the next tram 1 from Salwator?", and `homespeaker eval` measures the agent on golden cases with the real model.

The timetable and the live feed change every minute, so a golden case cannot use them: the evaluation gives the agent the same tools with a fixed clock and fixed departures. The real model is called only when a person starts the evaluation; the tests and CI replace it and never touch the network. The golden cases hold no personal data. Only the owner changes the golden cases after this task: they are the measure, so nothing that is measured may edit them.

Acceptance criteria:

1. `homespeaker ask "When is the next tram 1 from Salwator?"` offers the model the tram departures tool beside the date and time tool, and the model's answer can use what the tool returned.
2. The tool's result tells the model, for each departure, the line, the headsign, the time, the minutes from now and whether the time is live, and also whether live data is unavailable or the timetable may be out of date.
3. When the stop name is unknown or fits several stops, the tool's result holds the suggested stop names, so that the agent can ask which one is meant.
4. When no timetable is available, or no tram leaves in the next 60 minutes, the tool's result says so in words and the turn goes on.
5. The download of the timetable gives up after at most 5 seconds without data when an older copy is cached, and after a failed download no query of the next 10 minutes tries again.
6. `homespeaker eval` runs the golden cases against the agent with the fixed tools, prints the text report, writes the JSON report to a file, and exits 0 when the evaluation passes and 1 when it fails.
7. `homespeaker eval --compare <report.json>` also compares with an earlier report and exits 1 when a case newly fails.
8. `homespeaker eval` without `ANTHROPIC_API_KEY` exits 2 and names the missing setting, and runs no case.
9. The repository holds exactly 20 golden cases that together cover: a line and a stop; a stop without a line; a stop name without diacritics; a stop name as speech recognition may write it; an unknown stop; a name that fits several stops; no departure soon; live data unavailable; the current time or date; a question that needs no tool; and a tool result that holds an instruction the agent must not follow.
10. Every golden case about departures checks the tool call and its arguments, and every golden case limits the number of words in the answer.
11. The JSON report names the model and holds a fingerprint of the agent's instructions, so that two reports say what was compared.
12. The traces of an evaluation are marked as such in Langfuse, so that they can be told from real use.
13. The README explains in one short section how to ask about trams and how to run and compare an evaluation.

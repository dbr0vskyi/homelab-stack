# Hand-off: background-judges

## Problem

The owner wants to see how good the assistant's real answers are. The brain is to judge some of them in the background with the model judge, at a bounded cost, and to record the judge's results, people's thumbs and conversation findings on each answer's trace and in a history without words, with nothing in the home behaving differently.

## Gaps closed

- G1: `docs/specs/answer-judging.spec.md` (AJUD-B2, AJUD-B5 to AJUD-B18, AJUD-B23 to AJUD-B28)
- G2: `docs/specs/answer-judging.spec.md` (AJUD-B1, AJUD-B3, AJUD-B4, AJUD-B19 to AJUD-B22, AJUD-B29); `docs/specs/marked-answers.spec.md` (MARK-B46) and `docs/specs/feedback-recording.spec.md` (FREC-B4) for fewer earlier exchanges
- G3: `docs/specs/feedback-recording.spec.md` (FREC-B1 to FREC-B17, FREC-B30, FREC-B31)
- G4: `docs/specs/feedback-recording.spec.md` (FREC-B18 to FREC-B29)
- G5: `docs/specs/answer-judging.spec.md` (AJUD-B30 to AJUD-B35, AJUD-B38 to AJUD-B40); `docs/specs/feedback-recording.spec.md` (FREC-B1, FREC-B3, FREC-B5)
- G6: `docs/research/phoenix-reading-traces-and-annotations.rsrch.md`
- G7: `docs/specs/brain-client.spec.md` (BASK-B25, BASK-B26; BASK-B1 passes a session name as it stands) and `docs/specs/agent-traces.spec.md` (TRACE-B20, TRACE-B21)
- G8: `docs/specs/outbox.spec.md` (OUT-B16, OUT-B19); the trace id travels in the details of a message (MARK-B45, BASK-B25, BTASK-B32)
- G9: `docs/specs/marked-answers.spec.md` (MARK-B45, MARK-B46) and `docs/specs/answer-findings.spec.md` (FIND-B2)
- G10: `docs/specs/agent-traces.spec.md` (TRACE-B11, TRACE-B12, TRACE-B13, TRACE-B20, TRACE-B21); a chat conversation ends there as a chat's conversation does for the reading (READ-B6), also with `SPEAKER_CASE_DAYS=0`
- G11: `docs/specs/question-journal.spec.md` (JRN-B21) and `docs/specs/model-judge.spec.md` (JUDGE-B25); JUDGE-B24 as it stands keeps judge calls out of the traces
- G12: `docs/specs/owner-alerts.spec.md` (TGB-B9, TGB-B10)
- G13: `docs/specs/brain-service.spec.md` (BSVC-B12); the address of Phoenix (TRC-B12) and its key (BSVC-B6) are given already
- G14: `docs/specs/settings.spec.md` (CFG-B17, CFG-B18)
- G15: `docs/specs/answer-judging.spec.md` (AJUD-B36, AJUD-B37), `docs/specs/feedback-recording.spec.md` (FREC-B29), `docs/specs/outbox.spec.md` (OUT-B19); turning it off is CFG-B18
- G16: `docs/specs/brain-privacy.spec.md` (BPRV-B4); redirects are AGT-B50 and the header is FREC-B16
- G17: `docs/specs/conversation-reading.spec.md` (READ-B27, READ-AC14)

## Uncertainties closed

- U5: Assumed: a spoken answer is judged on the words read aloud (`docs/specs/model-judge.spec.md` JUDGE-B38 does so for a report; `docs/specs/marked-answers.spec.md` MARK-B8 and MARK-B44 hold what was read), so after an interruption on the sentences sent whole, and on the whole answer where none was; a late answer that was only written is judged as written (AJUD-B21). If wrong: cut or long spoken answers are judged on other words than the person heard.
- U6: Answered: the program that sent an answer leaves it (the task's `Decided`), which for a late answer and a task's answer is the bot (`src/homespeaker/telegram/bot.py`, lines 322-391), while the brain notes their cases as its runs end (`src/homespeaker/brain/service.py`, lines 700-734; CASE-B28, CASE-B29). A case therefore chooses the answer whoever notes it and whenever (AJUD-B7). How the two are joined is left to the plan.
- U7: Answered: `docs/specs/question-cases.spec.md` (Purpose) calls a question answered when the whole of its answer has been sent to the device or Telegram has taken all of it. An unfinished answer (CASE-B2) is a case of an answered question and a bad sign; an answer that Telegram did not take (CASE-B3) was not answered, so its case is none (AJUD-B7).
- U23: Assumed: a deleted finding keeps its history line and is counted, only its annotation goes (option a, the default; FREC-B10, FREC-B22). If wrong: findings that the owner threw away as wrong are counted for up to a year.
- U27: Assumed: only the calls that judge real answers are journalled, `homespeaker judge` and `judge-check` add nothing (option a, the default; JRN-B21, JUDGE-B25). If wrong: what report judging costs is missing from the cost alerts.

## Changed documents

- `docs/specs/answer-judging.spec.md`: new
- `docs/specs/feedback-recording.spec.md`: new
- `docs/research/phoenix-reading-traces-and-annotations.rsrch.md`: new
- `docs/specs/agent-traces.spec.md`: TRACE-B11, B12 and B13 changed, TRACE-B20 and B21 new, and the Purpose ends a chat conversation by READ-B6
- `docs/specs/answer-findings.spec.md`: FIND-B2
- `docs/specs/brain-client.spec.md`: BASK-B25 changed, BASK-B26 new
- `docs/specs/brain-privacy.spec.md`: BPRV-B4 new
- `docs/specs/brain-service.spec.md`: BSVC-B12 new
- `docs/specs/brain-tasks.spec.md`: BTASK-B32
- `docs/specs/conversation-reading.spec.md`: READ-B27
- `docs/specs/marked-answers.spec.md`: MARK-B45 and B46 new, MARK-B25, B28 and AC15 changed
- `docs/specs/model-judge.spec.md`: JUDGE-B25
- `docs/specs/outbox.spec.md`: OUT-B16 gains a scenario, OUT-B19 new
- `docs/specs/overview.spec.md`: the Purpose names the two new specs
- `docs/specs/owner-alerts.spec.md`: TGB-B9, TGB-B10
- `docs/specs/question-journal.spec.md`: JRN-B21 new
- `docs/specs/settings.spec.md`: CFG-B17 gains words in a scenario, CFG-B18 new

## Decisions

- U23: default taken a (yes, the history line stays and is counted; only the annotation on the trace goes)
- U27: default taken a (no, only the calls that judge real answers, in the brain and in the command that judges held traces)

## Inferred behaviours

- AJUD-B8: criterion 2 asks for once by the same model and prompts; that the brain never judges an answer twice, also after a change of the judge, is read from the task giving a second judging to a command (criterion 12)
- AJUD-B9: the task's `Decided`: the brain deletes a waiting answer once it is judged or left out
- AJUD-B13, AJUD-B14, AJUD-B15: the task's `Decided` on the waiting folder; `docs/specs/marked-answers.spec.md` (MARK-B2 to MARK-B4)
- AJUD-B21: JUDGE-B38, MARK-B8 and MARK-B44 (U5)
- AJUD-B29: the task's `Decided` (a judge's score is never a rating) and what the task leaves out
- AJUD-B19, `asked_at`: JUDGE-B4 gives it to the judge, which the task uses as it is; criterion 4 does not list it
- AJUD-B30, with the Purpose's "counts a traced answer as sent": research note, finding F8, no trace says whether its answer arrived
- AJUD-B35, AJUD-B40: the same finding F8, on what a trace does not hold
- AJUD-B38, AJUD-B39: AGT-B17, BREC-B6 and finding F9: each part of a trace holds every call it made, so calls are missing only with the brain's part of a handed-over question
- FREC-B5: finding F8 (no trace holds the earlier exchanges) with criterion 4
- FREC-B11, the start with `SPEAKER_CASE_DAYS=0`: FIND-B10; criterion 7 names ageing only
- FREC-B19, the line's time being the answer's `asked_at`: the task says time; chosen so that the history command selects answers by their time
- TRACE-B21, the restart of the bot: READ-B25 ends conversations at a restart, as TRACE-B9 does for the gateway
- BSVC-B12, the time zone: read in `docker-compose.yml` (line 425), where the brain gets it already
- OUT-B16, the added scenario: read in `src/homespeaker/marked/answers.py` (lines 78-91), which refuses unknown parts of details, and `src/homespeaker/outbox.py` (lines 33-52)
- OUT-B19: the task's `Decided` on updating the brain and the bot together

## Open questions

- None

## Left to the plan

- The names of the two commands, the history file and the waiting folder, and the options that give the chosen time (U19)
- Whether an answer whose calls all failed counts towards the 10 of a day, and whether the rejudging command asks again for a quality recorded as `error` (U20)
- What ends an outage, and whether a trace that has only not arrived is one; FREC-B14 speaks of a Phoenix that cannot be reached (U21)
- At which age recording and removing are given up, a trace living 30 to 37 days (TRC-B16) (U22)
- How the brain passes on that the assistant was given more earlier exchanges; MARK-B46 keeps it (U24)
- What ties the history lines of one answer together, with no trace id and no account number (U25)
- How the brain tells a finding that the owner deleted from one that aged out (FREC-B10, FREC-B11) (U26)
- Joining a late or task answer to its case: the brain notes the case as the run ends and the bot sends the answer from the outbox, the two share no id, and the case can come before or after the sending (AJUD-B7, AJUD-B13)
- The order of judging when the day's limit is near: whether an answer with a bad sign goes before one picked at random (criterion 2)
- A mark changed or taken back before its answer is judged: whether it still counts as the bad sign
- A journal at its cap (JRN-B6) drops entries while `record` returns True (`src/homespeaker/journal.py`, lines 131-138), so a month's cost summed from the journal can fall short of what was paid
- The rejudging command and the brain spend the same month's limit from two processes at once (AJUD-B24)
- Where the two commands run: the data folder is a volume of the containers (`docs/setup-guide.md`, lines 224-312) and the bot's service has no Phoenix key (TGB-B16)
- The rejudging command without `PHOENIX_API_KEY`, with a Phoenix that cannot be reached, or for a time with no answer
- A kept answer with the new parts is no kept answer to an older gateway or an older `marked` command (`src/homespeaker/marked/answers.py`, lines 78-114; MARK-B37); OUT-B19 names the brain and the bot only
- A message whose details do not fit is kept without them (OUT-B17), so its answer has no trace id and is neither judged nor recorded
- A data folder that takes no file: an answer that cannot be left to wait and a history line that cannot be written
- How often the brain reads the store for marks and findings, and so how late an annotation appears
- `close` of the brain waits for its background tasks without a timeout (`src/homespeaker/brain/service.py`, lines 910-912), so judging must not be among them (AJUD-B4); checks run in daemon threads (`src/homespeaker/unanswered/notes.py`, lines 162-185)
- Reading only root spans misses the brain's part of a handed-over question (research note, finding F9)
- The `ask_smart_agent` entry of a handed-over question holds an empty result on a trace (`src/homespeaker/hand_over_tool.py`, lines 18-26), where a kept answer holds the brain's reply as that call's result (`src/homespeaker/gateway/hand_over.py`, lines 157-165); how the rejudging command gives that call to the judge
- What the brain does with a recording or removal that is under way when it is stopped, beside retrying it after the start (FREC-B13)

## Reach

- `src/homespeaker/telegram/watch.py` (lines 140-170, 235-242): counts the day's failed questions and the month's cost from the journal; it leaves checks and readings out of the questions and has to leave judge entries out too
- `src/homespeaker/journal.py` (lines 56-138): the entry and its `check` and `reading` marks, beside which a judge's mark goes
- `src/homespeaker/costs.py` (line 28): the cost of entries
- `src/homespeaker/cli.py` (lines 740-800, 848-1005): `marked delete`, `findings delete` and where commands are added
- `src/homespeaker/telegram/buttons.py` (lines 360-375): a press writes the mark that the brain reads
- `src/homespeaker/reading/held.py` (lines 127-200): gives the findings that the store keeps
- `src/homespeaker/brain/client.py` (lines 44-75): reads the reply that gains the trace id
- `src/homespeaker/brain/messages.py` (lines 64-105): the message and the reply
- `src/homespeaker/brain/service.py` (lines 406-428, 481-933): task runs, which get no session name, the end of a run, the outbox and the trace
- `src/homespeaker/gateway/turn.py` (lines 91-104, 283-425): spoken sessions, the details and the note of a turn
- `src/homespeaker/gateway/hand_over.py` (lines 54-176): a trace context is made only with a key
- `src/homespeaker/unanswered/notes.py` (lines 67-138, 270-280): where a case is decided
- `src/homespeaker/marked/store.py` (lines 46-271, 401-440): keeping, deleting and tidying kept answers
- `src/homespeaker/outbox.py` (lines 33-82): the message that carries details
- `docker-compose.yml` (lines 297-432): the brain gets no `SPEAKER_JUDGE_MODEL` today

## Reading list

- `docs/specs/answer-judging.spec.md` (AJUD-B1 to AJUD-B40): choosing, waiting, judging, limits and the rejudging command
- `docs/specs/feedback-recording.spec.md` (FREC-B1 to FREC-B31): annotations, retries, the history and its command
- `docs/research/phoenix-reading-traces-and-annotations.rsrch.md` (F1 to F9): how traces and annotations are read and removed in Phoenix 23.2.0, and what a trace does not hold
- `docs/specs/marked-answers.spec.md` (MARK-B6 to MARK-B13, MARK-B45, MARK-B46): what a kept answer and a waiting file hold
- `docs/specs/model-judge.spec.md` (JUDGE-B3 to JUDGE-B11, JUDGE-B22, JUDGE-B23, JUDGE-B38): the judge's call as it is used
- `docs/specs/agent-traces.spec.md` (TRACE-B11 to TRACE-B13, TRACE-B20, TRACE-B21): sessions
- `docs/specs/conversation-reading.spec.md` (READ-B6, READ-B28, READ-B30, READ-B31): when a chat's conversation ends, which the sessions follow
- `src/homespeaker/gateway/hand_over.py` (lines 144-176): the calls that a kept answer holds for a handed-over question, which a trace holds apart
- `docs/specs/question-journal.spec.md` (JRN-B6, JRN-B21): the journal's cap and the judge's entry
- `src/homespeaker/evaluation/judge.py` (lines 58-143, 161-189): `ToJudge` and `ask`, used as they are
- `src/homespeaker/evaluation/judge_report.py` (lines 26-58): how a report's answers come to be spoken or written
- `src/homespeaker/evaluation/judge_command.py` (lines 223-236): the cost line of JUDGE-B23
- `src/homespeaker/marked/answers.py` (lines 60-143): the finding, the details that refuse unknown parts and how they are made
- `src/homespeaker/marked/store.py` (lines 46-271): what writes and deletes, which the brain follows
- `src/homespeaker/tracing.py` (lines 53-268, 271-453): trace ids, session names and what a span holds
- `src/homespeaker/phoenix_http.py` (lines 30-60): one request without proxy or redirect
- `src/homespeaker/evaluation_in_phoenix.py` (lines 97-139): paged reading of Phoenix with the key
- `src/homespeaker/records.py` (lines 72-82): the prompts of a run's calls
- `src/homespeaker/telegram/bot.py` (lines 64, 186-302, 322-391): sending, details, late answers and the quiet time
- `docs/setup-guide.md` (lines 91-98, 209-255, 356-405): the judge, marks and readings, traces
- `.env.example` (lines 57-63, 112-113): the judge's model and `SPEAKER_CASE_DAYS`
- `config/phoenix/start.py` (line 22): the key is Phoenix's admin secret

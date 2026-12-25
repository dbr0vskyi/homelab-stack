# Triage: background-judges

## Task

`docs/tasks/background-judges.task.md`: the brain judges some real answers in the background and records the judge's scores, thumbs and conversation findings on each answer's trace in Phoenix and in a history without words. Its sections `Builds on` and `Decided` name the code to build on and the design choices already made.

## Acceptance criteria

1. An answer is judged only after it was sent, and no answer, spoken turn or button press waits for a judge or for Phoenix. A stop of the brain does not wait for a judge under way.
2. Every answer with a bad sign is chosen while the limits allow it, and each other answer with a chance of 1 in 10. An answer is judged at most once by the same judge model and prompt versions, also after a restart. Failed questions, reminders, alerts and greetings are not judged.
3. When 10 answers have been judged on a day, or the judge's calls of a calendar month have cost 7.50 dollars, no further one is judged until the next day or month. Both limits hold across restarts, and what was left out is counted.
4. The judge gets the question, the answer, the earlier exchanges that a kept answer holds (MARK-B7), whether it was spoken, and the tool calls, null when they are not all known. The result of a call that was cut is given as not known. It gets nothing of a thumb, a finding or a check. Where the assistant was given more earlier exchanges than the judge, the annotation and the history line of each verdict say so, without words, because such a `fail` may be the judge's gap.
5. Each of the three qualities is recorded on the answer's trace, of kind `LLM`, with verdict, explanation, judge model, prompt version and `chosen_for` (`bad_sign`, `random`, or `rejudged` for an answer that only the command of criterion 12 chose). A call that failed or ran out of time is recorded as `error`, never as a pass.
6. A thumb is recorded on the trace as `thumb`, of kind `HUMAN`, with its verdict and reasons. A changed one replaces it. When a mark is taken back or deleted, its annotation goes too.
7. A finding of a conversation is recorded on the trace of its answer as `reaction`, of kind `LLM`, with its verdict, kind of sign and the sentence on the conversation. When the owner deletes the finding, its annotation goes too. When the finding only ages out, the annotation stays until its trace is deleted.
8. When Phoenix cannot be reached or does not have the trace yet, recording and removing are tried again with growing pauses, also after a restart, until they succeed or the trace would have been deleted by age. One warning without words is logged for each outage.
9. Without `PHOENIX_API_KEY` nothing is sent to Phoenix, and judging and the history work as before.
10. The history gets one line for each judged quality, thumb and finding: time, way in, name, verdict, reasons or kind of sign, `chosen_for`, judge model and prompt version, and the prompt versions and models of the answer. It holds no word of a question, answer or explanation, no account number and no trace id. Lines older than a year are deleted.
11. A command prints from the history, for a chosen time and for each prompt version, the share of passes of the random answers with its count and how many of them were judged without all earlier exchanges, the thumbs and the findings. Under 20 answers it prints "not enough yet" in place of a share.
12. A command judges the answers of the traces that Phoenix still holds with the present judge, for a chosen time. It first says how many and what they cost at most, and asks. Old scores stay beside the new ones. It takes answers that were never judged as well, and an answer judged before keeps its `chosen_for`. Its cost counts towards the 7.50 dollars of the month, and it judges nothing beyond them and says so. Its answers do not count towards the 10 a day.
13. The messages of a Telegram conversation share a random session name in Phoenix, and a new one begins after 30 quiet minutes. No trace or annotation holds an account or chat number.
14. Each judge call adds an entry to the journal that is marked as a judge's, so that it counts in the owner's cost alerts, and has no trace among those of the questions.
15. No word of a question, an answer or an explanation is in a log line above DEBUG, an issue or the daily message. The Phoenix key is sent in the header only and redirects are not followed.
16. With `SPEAKER_CASE_DAYS=0` no answer is chosen or judged, and a start of the brain deletes what waits. A file in the waiting folder is gone within a day after its 48 hours, also while the brain does not run, as long as the bot or the gateway does, and it is readable by its user only.
17. The setup guide says which real answers go to the judge's model, tool results and guests' words included, what is recorded where and for how long, the limits, and how to turn it off.

## Intent

- Goal: the owner can see how good the assistant's real answers are, and compare prompt versions, by looking at the judge's scores, people's thumbs and conversation signs together, at a bounded cost and without anything in the home behaving differently
- In scope: choosing real answers and judging them in the brain; the waiting folder, which the bot and the gateway also clear of old files; recording scores, thumbs and findings on traces and removing annotations; the history and the command that prints it; the command that judges held traces again; the trace id in replies and outbox messages; a session for Telegram conversations; the judge's journal entries; saying that the judge got fewer earlier exchanges than the assistant; keeping words out of logs, issues and the daily message; the setup guide
- Out of scope: blocking, changing or retrying an answer because of a score; turning a judge's score into a rating or a test case; changes to the rubrics or to `evaluation/judge.py`; storing more words of earlier exchanges than are stored today; sending scores to a chat, an issue or the daily message; a new secret for the bot; a trace context sent by the bot; Phoenix datasets or experiments of real answers
- Assumptions:
  - A1: (settled by the project's assistant, for the owner to confirm) the real answers are those that the bot or the gateway sends to a person (the text agent's, the brain's, late answers and background tasks' answers), not those of `homespeaker ask`, `think`, `voice-check` or `eval`. If wrong: the terminal's commands need a way to leave answers to be judged
  - A2: (settled by the project's assistant, for the owner to confirm) `SPEAKER_CASE_DAYS=0` stops choosing and judging only; a mark or finding that still exists is recorded on its trace and in the history. If wrong: the recording behaviours also stop at 0 days
  - A3: (settled by the project's assistant, for the owner to confirm) a day and a calendar month of the limits are those of `SPEAKER_TIMEZONE`, as for the spending alerts. If wrong: the limits reset at another moment
  - A4: (settled by the project's assistant, for the owner to confirm) a background task's trace stays without a session, since it is no message of the conversation. If wrong: the task keeps the chat's session name and TRACE-B11 changes further
  - A5: "all answers" of the command of criterion 12 is read within criterion 2: an answer that the present judge model and prompt versions have already scored is not judged again. If wrong: such answers are paid again, their scores are overwritten and criterion 2 needs an exception for the command
  - A6: (settled by the project's assistant, for the owner to confirm) an answer keeps the `chosen_for` it was chosen with: a random draw stays `random` whatever bad sign comes later. If wrong: the share of good answers from random ones is biased
  - A7: (settled by the project's assistant, for the owner to confirm) the command of criterion 11 groups by the prompt versions of the answer and shows the judge's model and prompt versions, so that different judges are not mixed. If wrong: the command's output is rewritten
  - A8: (settled by the project's assistant, for the owner to confirm) `unknown` and `error` verdicts are left out of the share of passes and of its 20 answers, and counted apart. If wrong: the share means something else than the owner expects
  - A9: (settled by the project's assistant, for the owner to confirm) a changed or removed thumb adds a new history line, and the command counts only the latest of each answer. If wrong: earlier lines must be rewritten instead
  - A10: (settled by the project's assistant, for the owner to confirm) an answer whose judging a stop cut off is judged again after the next start, within the limits. If wrong: up to three calls are paid twice
  - A11: (settled by the project's assistant, for the owner to confirm) when the judge's model has no held price, nothing is judged and one warning is logged. If wrong: nothing is judged until a price is added
  - A12: (settled by the project's assistant, for the owner to confirm) the count of answers left out by the limits is shown in a log line without words. If wrong: the history command has to print it too
  - A13: (settled by the project's assistant, for the owner to confirm) marks and findings kept before this change are neither judged nor recorded; what is kept after it is judged and written to the history also when it has no trace id. If wrong: earlier feedback is missing from the history

## Existing documents

- `docs/specs/model-judge.spec.md`: the three qualities, what a call holds (JUDGE-B4), failed calls; says judge calls are not traced and add nothing to the journal, written for `homespeaker judge` on a report
- `docs/specs/judge-check.spec.md`: how far the judge is trusted; `unknown` and `error` counted apart
- `docs/specs/marked-answers.spec.md`: what a kept answer holds, its earlier exchanges (MARK-B7), marks, take-backs and deletion; holds no trace id
- `docs/specs/answer-findings.spec.md`: findings, spoken answers kept only with one, their deletion by command and by age
- `docs/specs/answer-buttons.spec.md`: thumbs and presses
- `docs/specs/conversation-memory.spec.md`: the latest exchanges a conversation gives (CONV-B2)
- `docs/specs/conversation-reading.spec.md`: when a conversation ends (30 quiet minutes in a chat), and that Phoenix gets nothing of a reading (READ-B27, READ-AC14)
- `docs/specs/agent-traces.spec.md`: session names for spoken conversations only (TRACE-B11, TRACE-B12), trace contexts of a hand-over
- `docs/specs/brain-client.spec.md`: what a message and a reply hold, late answers
- `docs/specs/brain-records.spec.md`: the calls a reply holds, the trace of a run and its journal entry
- `docs/specs/brain-privacy.spec.md`: what the brain never writes or sends; leaves words out of log lines to `telegram-bot.spec.md`
- `docs/specs/brain-service.spec.md`: the keys and settings that the brain's service gets
- `docs/specs/brain.spec.md`: the chat's memory (BRAIN-B3) and the reply's previous exchange (BRAIN-B35)
- `docs/specs/outbox.spec.md`: messages left for the bot
- `docs/specs/question-cases.spec.md`: cases by rule, the check of answered questions, late results noted by the brain
- `docs/specs/question-journal.spec.md`: journal entries of questions, checks and readings, prices
- `docs/specs/owner-alerts.spec.md`: which journal calls count towards the cost alerts (TGB-B10)
- `docs/specs/telegram-bot.spec.md`: the bot's secrets (TGB-B16), no words in log lines of the bot or gateway handling a question
- `docs/specs/voice-gateway.spec.md`: the gateway runs without the brain (GATE-B25)
- `docs/specs/voice-turn.spec.md`: the earlier exchanges a spoken question comes with
- `docs/specs/text-agent.spec.md`: a turn's trace, how it is sent to Phoenix, no redirect followed (AGT-B50)
- `docs/specs/trace-store.spec.md`: traces older than 30 days are deleted weekly (TRC-B16)
- `docs/specs/settings.spec.md`: `SPEAKER_CASE_DAYS`, `SPEAKER_JUDGE_MODEL`, what the documents say of the judge (CFG-B17)
- `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md`: the judge calls the model itself and its calls are not traced; no criterion contradicts it

## Uncertainties

- U5 data: for a spoken answer, does the judge get the whole text, the spoken part (JUDGE-B38) or, after an interruption, the sentences sent (MARK-B44)? Shapes what is judged. Route: docs
- U6 actors: the brain itself notes the case of a late answer and of a background task (CASE-B28, CASE-B29), while the bot sends them. Which program leaves such an answer to be judged, and how is its case joined to it? Shapes who writes the waiting folder. Route: code
- U7 terms: does "a case of an answered question" include the cases by rule of an unfinished answer (CASE-B2) and of an answer that Telegram did not take (CASE-B3)? Shapes which answers have a bad sign. Route: docs
- U19 names: what are the two new commands, the history file and the waiting folder called, and what options give the chosen time? Detail of the interface. Route: plan
- U20 limits: does an answer whose calls all failed count towards the 10 of a day, and does the command of criterion 12 ask again for a quality recorded as `error`? Detail of the counting. Route: plan
- U21 failures: what ends an outage of criterion 8, and does a trace that has only not arrived yet count as one? Detail of the warning. Route: plan
- U22 dependencies: the trace store deletes weekly, so a trace lives 30 to 37 days (TRC-B16). After which age are recording and removing given up? Detail of the retry. Route: plan
- U23 data: when the owner deletes a finding, does the command of criterion 11 still count it from the history? Shapes the count of findings and whether a deletion writes to the history. Route: owner
- U24 data: how does the brain pass on that the assistant was given more earlier exchanges than the judge gets (the owner left this to the plan)? Detail of the data passed. Route: plan
- U25 data: what ties the history lines of one answer together, for "the latest of each answer" (A9), when a line holds no trace id and no account number? Detail of the history's format. Route: plan
- U26 side effects: how does the brain tell a finding that the owner deleted from one that aged out, since it finds changes by reading the store? Detail of the mechanism for criterion 7. Route: plan
- U27 scope: does "each judge call" of criterion 14 include the calls of `homespeaker judge` on a saved report, which add nothing to the journal today (JUDGE-B25), or only the calls that judge real answers? Shapes whether report judging changes. Route: owner

## Gaps

- G1 spec gap: choosing real answers (bad signs, 1 in 10, daily and monthly limits, once only, the count of what was left out, `SPEAKER_CASE_DAYS=0`) and the waiting folder (its rights and masking, deletion by the brain, and by the bot and the gateway after 48 hours), owned by a new capability for judging real answers; no spec owns it yet. Searched `docs/specs/` and the capability list for "judge", "waiting", "1 in 10": only report judging and the judge check. Findable
- G2 spec gap: judging a chosen answer in the background (what the judge is given of a real answer, saying that it got fewer earlier exchanges than the assistant, after sending, no waiting, stop), owned by the same new capability, using `model-judge.spec.md` for the call itself. Searched `docs/specs/model-judge.spec.md`: it judges saved reports only. Findable
- G3 spec gap: recording scores, thumbs and findings as annotations on traces, removing them (a taken-back or deleted mark, a finding the owner deletes, not one that ages out), retrying, one warning per outage, the key in the header only, owned by a new capability for recording feedback; no spec owns it yet. Searched `docs/specs/` for "annotation": only the report's `annotator_kind`. Findable
- G4 spec gap: the history of feedback without words, its year of keeping and the command that prints shares and how many answers were judged without all earlier exchanges, owned by the recording capability. Searched `docs/specs/` for "history", "share of passes": nothing on real answers. Findable
- G5 spec gap: judging the traces that Phoenix holds again (all answers of the chosen time, a cost told first and a question, `rejudged`, the month's limit and not the day's), owned by the judging capability. Searched `docs/specs/` for "Phoenix" with "judge": nothing. Findable
- G6 research needed: how the traces of a chosen time are read from Phoenix 23.2.0 and what can be read back from them for criteria 10 and 12 (the earlier exchanges a kept answer would hold and whether there were more, the spoken mark, the tool calls, way in, prompt versions and models), how earlier annotations and their `chosen_for` are read, and how an annotation is removed. The task gives only the posting of annotations; searched `docs/research/` file names for annotations or reading traces: none covers them. Findable
- G7 spec update: a run's trace id in the reply and in the outbox message, null without tracing, and a session name with a Telegram message, owned by `brain-client.spec.md`; `brain-records.spec.md` also says what a reply holds and is read with it. The first states the trace context and session name of a message and neither states a trace id in a reply. Findable
- G8 spec update: an outbox message holds the trace id, and an older bot sends it without buttons, owned by `outbox.spec.md`. OUT-B16 and OUT-B17 cover unreadable details, not a trace id. Findable
- G9 spec update: a kept answer holds the trace id and the facts that the judging and recording need (such as that the assistant was given more earlier exchanges than it holds), also a spoken one kept for a finding, owned by `marked-answers.spec.md`. MARK-B6 to MARK-B13 name no trace id. Findable
- G10 spec update: Telegram conversations get a random session name, a new one after 30 quiet minutes, never made from a number and never logged, owned by `agent-traces.spec.md`. TRACE-B11, TRACE-AC10, TRACE-B12 and TRACE-B13 say otherwise or name only the gateway. To read with it: whether the quiet time is the one that ends a conversation for a reading (READ-B6), also with `SPEAKER_CASE_DAYS=0`, where none is held (READ-B28). Findable
- G11 spec update: each call that judges a real answer, in the service and in the command of criterion 12, adds a journal entry marked as a judge's and sends no trace, owned by `question-journal.spec.md` for the entry and `model-judge.spec.md` for JUDGE-B25, which says judging adds nothing. Findable
- G12 spec update: the judge's calls count towards the cost alerts, owned by `owner-alerts.spec.md`. TGB-B10 names the journal calls of questions, checks and readings only. Findable
- G13 spec update: the brain's service gets the settings that judging and recording use (such as `SPEAKER_JUDGE_MODEL`, `PHOENIX_URL`, the time zone), owned by `brain-service.spec.md`. BSVC-B10 and BSVC-B11 name other settings. Findable
- G14 spec update: what `.env.example` and the setup guide say the judge's model does, and that 0 case days turns judging off, owned by `settings.spec.md`. CFG-B17 says it scores saved answers. Findable
- G15 spec update: the setup guide on real answers sent to the judge, what is recorded and for how long, the limits, turning it off, and updating brain and bot together, owned by the new judging capability. Searched `docs/specs/` for "setup guide" with "judge": only CFG-B17. Findable
- G16 spec update: no word of a judged or recorded question, answer or explanation in a log line above DEBUG, an issue or the daily message, owned by `brain-privacy.spec.md`, which the judging and recording capabilities link. Searched `docs/specs/` for "above DEBUG", "daily message": `telegram-bot.spec.md` covers the bot or gateway handling a question or press, `question-cases.spec.md` the check and note of a question, `conversation-reading.spec.md` a reading; none covers judging or recording. The redirects of criterion 15 are stated by AGT-B50, the key in the header is in G3. Findable
- G17 spec update: a finding and its sentence on the conversation, which a reading yields, are recorded on the answer's trace, owned by `conversation-reading.spec.md`. READ-B27 says nothing about the reading is sent to Phoenix and READ-AC14 that Phoenix gets nothing of a reading; both must allow this record of a finding (criterion 7). Findable

## Owner decisions

- U23: When the owner deletes a finding, does the history command still count it?
  - Options: a) yes, its history line stays and is counted; only the annotation on the trace goes; b) no, the deletion adds a line to the history and the command leaves the finding out
  - Default: a
  - If wrong: findings that the owner threw away as wrong are counted for up to a year
- U27: Should the calls of `homespeaker judge` on a saved report also be written to the journal and count in your cost alerts?
  - Options: a) no, only the calls that judge real answers, in the brain and in the command that judges held traces; b) yes, every judge call, those on saved reports included
  - Default: a
  - If wrong: what report judging costs is missing from your cost alerts

## Route

- Deliver: code
- Route: discovery

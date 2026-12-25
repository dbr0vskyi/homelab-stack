# Triage: background-judges

## Task

`docs/tasks/background-judges.task.md`: the brain judges some real answers in the background and records the judge's scores, thumbs and conversation findings on each answer's trace in Phoenix and in a history without words.

## Acceptance criteria

1. An answer is judged only after it was sent, and no answer, spoken turn or button press waits for a judge or for Phoenix. A stop of the brain does not wait for a judge under way.
2. Every answer with a bad sign is chosen while the limits allow it, and each other answer with a chance of 1 in 10. An answer is judged at most once by the same judge model and prompt versions, also after a restart. Failed questions, reminders, alerts and greetings are not judged.
3. When 10 answers have been judged on a day, or the judge's calls of a calendar month have cost 7.50 dollars, no further one is judged until the next day or month. Both limits hold across restarts, and what was left out is counted.
4. The judge gets the question, the answer, all exchanges that the assistant was given, whether it was spoken, and the tool calls, null when they are not all known. The result of a call that was cut is given as not known. It gets nothing of a thumb, a finding or a check.
5. Each of the three qualities is recorded on the answer's trace, of kind `LLM`, with verdict, explanation, judge model, prompt version and `chosen_for` (`bad_sign` or `random`). A call that failed or ran out of time is recorded as `error`, never as a pass.
6. A thumb is recorded on the trace as `thumb`, of kind `HUMAN`, with its verdict and reasons. A changed one replaces it. When a mark is taken back or deleted, its annotation goes too.
7. A finding of a conversation is recorded on the trace of its answer as `reaction`, of kind `LLM`, with its verdict, kind of sign and the sentence on the conversation.
8. When Phoenix cannot be reached or does not have the trace yet, recording and removing are tried again with growing pauses, also after a restart, until they succeed or the trace would have been deleted by age. One warning without words is logged for each outage.
9. Without `PHOENIX_API_KEY` nothing is sent to Phoenix, and judging and the history work as before.
10. The history gets one line for each judged quality, thumb and finding: time, way in, name, verdict, reasons or kind of sign, `chosen_for`, judge model and prompt version, and the prompt versions and models of the answer. It holds no word of a question, answer or explanation, no account number and no trace id. Lines older than a year are deleted.
11. A command prints from the history, for a chosen time and for each prompt version, the share of passes of the random answers with its count, the thumbs and the findings. Under 20 answers it prints "not enough yet" in place of a share.
12. A command judges the answers of the traces that Phoenix still holds with the present judge, for a chosen time. It first says how many and what they cost at most, and asks. Old scores stay beside the new ones.
13. The messages of a Telegram conversation share a random session name in Phoenix, and a new one begins after 30 quiet minutes. No trace or annotation holds an account or chat number.
14. Each judge call adds an entry to the journal that is marked as a judge's, so that it counts in the owner's cost alerts, and has no trace among those of the questions.
15. No word of a question, an answer or an explanation is in a log line above DEBUG, an issue or the daily message. The Phoenix key is sent in the header only and redirects are not followed.
16. With `SPEAKER_CASE_DAYS=0` no answer is chosen or judged, and a start of the brain deletes what waits. A file in the waiting folder is gone within a day after its 48 hours, also when the brain was stopped meanwhile and runs again, and it is readable by its user only.
17. The setup guide says which real answers go to the judge's model, tool results and guests' words included, what is recorded where and for how long, the limits, and how to turn it off.

## Intent

- Goal: the owner can see how good the assistant's real answers are, and compare prompt versions, by looking at the judge's scores, people's thumbs and conversation signs together, at a bounded cost and without anything in the home behaving differently
- In scope: choosing real answers and judging them in the brain; the waiting folder; recording scores, thumbs and findings on traces and removing thumbs; the history and the command that prints it; the command that judges held traces again; the trace id in replies and outbox messages; a session for Telegram conversations; the judge's journal entries; keeping words out of logs, issues and the daily message; the setup guide
- Out of scope: blocking, changing or retrying an answer because of a score; turning a judge's score into a rating or a test case; new or changed rubrics and `ask`; sending scores to a chat, an issue or the daily message; a new secret for the bot; a trace context sent by the bot; Phoenix datasets or experiments of real answers
- Assumptions:
  - A1: the real answers are those that the bot or the gateway sends to a person (the text agent's, the brain's, late answers and background tasks' answers), not those of `homespeaker ask`, `think`, `voice-check` or `eval`. If wrong: the terminal's commands need a way to leave answers to be judged
  - A2: `SPEAKER_CASE_DAYS=0` stops choosing and judging only; a mark or finding that still exists is recorded on its trace and in the history. If wrong: the recording behaviours also stop at 0 days
  - A3: a day and a calendar month of the limits are those of `SPEAKER_TIMEZONE`, as for the spending alerts. If wrong: the limits reset at another moment
  - A4: a background task's trace stays without a session, since it is no message of the conversation. If wrong: the task keeps the chat's session name and TRACE-B11 changes further

## Existing documents

- `docs/specs/model-judge.spec.md`: the three qualities, what a call holds, failed calls; says judge calls are not traced and add nothing to the journal, written for `homespeaker judge` on a report
- `docs/specs/judge-check.spec.md`: how far the judge is trusted; `unknown` and `error` counted apart
- `docs/specs/marked-answers.spec.md`: what a kept answer holds, marks, take-backs and deletion; holds no trace id
- `docs/specs/answer-findings.spec.md`: findings, spoken answers kept only with one, their deletion
- `docs/specs/answer-buttons.spec.md`: thumbs and presses
- `docs/specs/conversation-reading.spec.md`: when a conversation ends (30 quiet minutes in a chat) and that a reading is not traced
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
- `docs/specs/text-agent.spec.md`: a turn's trace, how it is sent to Phoenix, no redirect followed (AGT-B50)
- `docs/specs/trace-store.spec.md`: traces older than 30 days are deleted weekly (TRC-B16)
- `docs/specs/settings.spec.md`: `SPEAKER_CASE_DAYS`, `SPEAKER_JUDGE_MODEL`, what the documents say of the judge (CFG-B17)
- `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md`: the judge calls the model itself and its calls are not traced; no criterion contradicts it

## Uncertainties

- U1 scope: for a chat, the brain's model is given the whole remembered conversation, while a kept answer holds only the previous exchange (MARK-B7, BRAIN-B35). Which does "all exchanges that the assistant was given" mean? Shapes what a reply and a waiting file hold. Route: owner
- U2 limits: do the answers that the command of criterion 12 judges count towards the 10 a day and 7.50 dollars a month? Shapes the command and the limits. Route: owner
- U3 scope: does the command of criterion 12 judge every answer of the chosen time or only those the choosing rules would take, and do its scores reach the history? Shapes the command and what `chosen_for` it records. Route: owner
- U4 data: which of the earlier exchanges, the spoken mark and the tool calls can be read back from a trace for criterion 12? Shapes what the judge is given there. Route: code
- U5 data: for a spoken answer, does the judge get the whole text, the spoken part (JUDGE-B38) or, after an interruption, the sentences sent (MARK-B44)? Shapes what is judged. Route: docs
- U6 actors: the brain itself notes the case of a late answer and of a background task (CASE-B28, CASE-B29), while the bot sends them. Which program leaves such an answer to be judged, and how is its case joined to it? Shapes who writes the waiting folder. Route: code
- U7 terms: does "a case of an answered question" include the cases by rule of an unfinished answer (CASE-B2) and of an answer that Telegram did not take (CASE-B3)? Shapes which answers have a bad sign. Route: docs
- U8 data: an answer chosen at random may get a bad sign before or after it is judged. Is it `random` or `bad_sign`? Shapes `chosen_for` and the share of criterion 11. Route: owner
- U9 data: is "for each prompt version" the prompt versions of the answer or the judge's prompt version? Shapes the output of criterion 11. Route: owner
- U10 data: do `unknown` and `error` verdicts count in the share of passes and towards the 20 answers? Shapes the share. Route: owner
- U11 data: when a thumb is changed, taken back or deleted, what happens to its earlier line of the history? Shapes the history and the count of thumbs. Route: owner
- U12 side effects: when a finding is deleted (`homespeaker findings delete`, or by age), does its `reaction` annotation go? Shapes whether removal covers findings. Route: owner
- U13 failures: a judging that a stop of the brain cuts off: is the answer judged again after the start? Shapes what "at most once" means. Route: owner
- U14 limits: with a `SPEAKER_JUDGE_MODEL` that has no held price, how does the money limit of criterion 3 hold? Shapes whether anything is judged then. Route: owner
- U15 limits: where can the count of what the limits left out be seen? Shapes an observable result of criterion 3. Route: owner
- U16 life cycle: at the first start, are the marks and findings that the store already holds, which have no trace id, judged or written to the history? Shapes the behaviour after the upgrade. Route: owner
- U17 life cycle: the gateway runs without the brain (GATE-B25). Who deletes its waiting files after 48 hours when no brain ever runs? Shapes who tidies the folder. Route: owner
- U18 existing behaviour: is the Telegram session's quiet time the one that ends a conversation for a reading (READ-B6), also with `SPEAKER_CASE_DAYS=0`, where none is held (READ-B28)? Shapes when a new session begins. Route: docs
- U19 names: what are the two new commands, the history file and the waiting folder called, and what options give the chosen time? Detail of the interface. Route: plan
- U20 limits: does an answer whose calls all failed count towards the 10 of a day? Detail of the counting. Route: plan
- U21 failures: what ends an outage of criterion 8, and does a trace that has only not arrived yet count as one? Detail of the warning. Route: plan
- U22 dependencies: the trace store deletes weekly, so a trace lives 30 to 37 days (TRC-B16). After which age are recording and removing given up? Detail of the retry. Route: plan

## Gaps

- G1 spec gap: choosing real answers (bad signs, 1 in 10, daily and monthly limits, once only, the waiting folder and its deletion, `SPEAKER_CASE_DAYS=0`), owned by a new capability for judging real answers; no spec owns it yet. Searched `docs/specs/` and the capability list for "judge", "waiting", "1 in 10": only report judging and the judge check. Findable
- G2 spec gap: judging a chosen answer in the background (what the judge is given of a real answer, after sending, no waiting, stop), owned by the same new capability, using `model-judge.spec.md` for the call itself. Searched `docs/specs/model-judge.spec.md`: it judges saved reports only. Findable
- G3 spec gap: recording scores, thumbs and findings as annotations on traces, removing them, retrying, one warning per outage, the key in the header only, owned by a new capability for recording feedback; no spec owns it yet. Searched `docs/specs/` for "annotation": only the report's `annotator_kind`. Findable
- G4 spec gap: the history of feedback without words, its year of keeping and the command that prints shares, owned by the recording capability. Searched `docs/specs/` for "history", "share of passes": nothing on real answers. Findable
- G5 spec gap: judging the traces that Phoenix holds again, with a cost told first and a question, owned by the judging capability. Searched `docs/specs/` for "Phoenix" with "judge": nothing. Findable
- G6 research needed: how the traces of a chosen time and their content are read from Phoenix 23.2.0, and how an annotation is removed. The task gives only the posting of annotations; searched `docs/research/` file names for annotations or reading traces: none covers them. Findable
- G7 spec update: a run's trace id in the reply and in the outbox message, null without tracing, and a session name with a Telegram message, owned by `brain-client.spec.md`; `brain-records.spec.md` also says what a reply holds and is read with it. The first states the trace context and session name of a message and neither states a trace id in a reply. Findable
- G8 spec update: an outbox message holds the trace id, and an older bot sends it without buttons, owned by `outbox.spec.md`. OUT-B16 and OUT-B17 cover unreadable details, not a trace id. Findable
- G9 spec update: a kept answer holds the trace id and prompt and model facts that the recording needs, also a spoken one kept for a finding, owned by `marked-answers.spec.md`. MARK-B6 to MARK-B13 name no trace id. Findable
- G10 spec update: Telegram conversations get a random session name, a new one after 30 quiet minutes, never made from a number and never logged, owned by `agent-traces.spec.md`. TRACE-B11, TRACE-AC10, TRACE-B12 and TRACE-B13 say otherwise or name only the gateway. Findable
- G11 spec update: a judging in the service adds a journal entry marked as a judge's and sends no trace, owned by `question-journal.spec.md` for the entry and `model-judge.spec.md` for JUDGE-B25, which says judging adds nothing. Findable
- G12 spec update: the judge's calls count towards the cost alerts, owned by `owner-alerts.spec.md`. TGB-B10 names the journal calls of questions, checks and readings only. Findable
- G13 spec update: the brain's service gets the settings that judging and recording use (such as `SPEAKER_JUDGE_MODEL`, `PHOENIX_URL`, the time zone), owned by `brain-service.spec.md`. BSVC-B10 and BSVC-B11 name other settings. Findable
- G14 spec update: what `.env.example` and the setup guide say the judge's model does, and that 0 case days turns judging off, owned by `settings.spec.md`. CFG-B17 says it scores saved answers. Findable
- G15 spec update: the setup guide on real answers sent to the judge, what is recorded and for how long, the limits, turning it off, and updating brain and bot together, owned by the new judging capability. Searched `docs/specs/` for "setup guide" with "judge": only CFG-B17. Findable
- G16 spec update: no word of a judged or recorded question, answer or explanation in a log line above DEBUG, an issue or the daily message, owned by `brain-privacy.spec.md`, which the judging and recording capabilities link. Searched `docs/specs/` for "above DEBUG", "daily message": TGB-B16's neighbours in `telegram-bot.spec.md` cover the bot or gateway handling a question or press, `question-cases.spec.md` the check and note of a question, `conversation-reading.spec.md` a reading; none covers judging or recording. The redirects of criterion 15 are stated by AGT-B50, the key in the header is in G3. Findable

## Owner decisions

- U1: Which earlier exchanges does the judge get for an answer in a chat?
  - Options: a) those a kept answer holds, the previous exchange for a written question; b) the whole conversation that the brain's model was given, which the reply and the waiting file then carry; c) the previous exchange, and "not known" for the earlier exchanges when the conversation held more
  - Default: a
  - If wrong: criterion 4 is not met for longer chats and `grounded` fails answers that rest on an older exchange
- U2: Do the answers judged by the command for held traces count towards the daily and monthly limits?
  - Options: a) no, the command has only its own cost question; b) yes, both limits apply to it; c) its cost counts towards the month, not its number towards the day
  - Default: a
  - If wrong: the month's spending passes 7.50 dollars after a large rerun
- U3: Which answers does that command judge, and do its scores reach the history?
  - Options: a) every answer in the chosen time, on the trace and in the history, each keeping its earlier `chosen_for` and otherwise none counted as random; b) only answers judged before, on the trace and in the history with their `chosen_for`; c) every answer, on the trace only
  - Default: b
  - If wrong: a new judge cannot be compared on unjudged answers, or the history lacks or skews the new scores
- U8: An answer chosen at random also has a bad sign. How is it marked?
  - Options: a) as it was when chosen: a random draw stays `random` whatever comes later; b) `bad_sign` whenever a bad sign is known at the time of judging
  - Default: a
  - If wrong: the share of good answers from random ones is biased
- U9: By which prompt version does the history command group?
  - Options: a) the prompt versions of the answer, with the judge's model and prompt versions shown so that different judges are not mixed; b) the judge's prompt version only
  - Default: a
  - If wrong: two versions of the assistant's prompts cannot be compared and the command's output is rewritten
- U10: How do `unknown` and `error` count in the share of passes?
  - Options: a) left out of the share and of the 20, and counted apart; b) counted as not passed
  - Default: a
  - If wrong: the share reads higher than the owner meant
- U11: What happens to the history when a thumb changes or is removed?
  - Options: a) a new line is added and the command counts only the latest of each answer; b) the earlier line is rewritten or deleted
  - Default: a
  - If wrong: lines of withdrawn thumbs are kept for a year
- U12: Does deleting a finding remove its `reaction` annotation?
  - Options: a) no, it stays with the trace; b) yes, when the owner deletes it, not when it ages out
  - Default: a
  - If wrong: a finding that the owner threw away stays on the trace until the trace is deleted
- U13: Is an answer whose judging a stop cut off judged again?
  - Options: a) yes, after the next start, within the limits; b) no, it is recorded as `error`
  - Default: a
  - If wrong: up to three calls are paid twice
- U14: What happens when the judge's model has no held price?
  - Options: a) nothing is judged and one warning is logged; b) answers are judged and only the daily limit holds
  - Default: a
  - If wrong: nothing is judged until a price is added
- U15: Where is the count of answers left out by the limits shown?
  - Options: a) in a log line without words; b) in the output of the history command as well
  - Default: a
  - If wrong: the owner cannot see from the command how much of the sample is missing
- U16: What happens to marks and findings kept before this change?
  - Options: a) nothing: what was kept before the change is neither judged nor recorded, and what is kept after it is judged and written to the history also when it has no trace id; b) the earlier ones are also written to the history, and the bad ones judged within the limits
  - Default: a
  - If wrong: earlier feedback is missing from the history
- U17: Who deletes the gateway's waiting files when no brain runs?
  - Options: a) the brain only, at its next run; b) the gateway and the bot also delete files older than 48 hours
  - Default: a
  - If wrong: on a home without the brain, files with words stay longer than 48 hours

## Route

- Deliver: code
- Route: discovery

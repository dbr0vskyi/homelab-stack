# Judge real answers in the background and record all feedback on their traces

Test cases check the assistant before a change goes live. This task looks at real answers afterwards: the model judge (`docs/specs/model-judge.spec.md`) scores some of them in the background, and its scores, a person's thumb and what a conversation showed are recorded on the answer's trace in Phoenix, so that they can be looked at together later. Nobody waits for it, and nothing is blocked or changed by a score. Change the specs first; the choosing and judging of real answers and the recording each get a spec of their own.

## Builds on

- `src/homespeaker/marked/`, the store of sent and marked answers, and the findings that `docs/tasks/conversation-feedback.task.md` adds to it. An answer of the speaker is there only when it got a finding.
- `src/homespeaker/evaluation/judge.py`: `ask`, `ToJudge`, `score_of`, `load_prompts` and `QUALITIES`. Use them as they are; the rubrics belong to the judge. `ask` blocks for up to 120 seconds and does not try again.
- `src/homespeaker/tracing.py`: `new_trace_context`, `new_session_name` and the rules for sending to Phoenix. The new sender is a module of its own that keeps those rules.
- Phoenix 23.2.0, tried by hand: `POST /v1/trace_annotations` takes a label, a score, an explanation and metadata. The same trace, name and identifier overwrites. With `sync=true` a trace that has not arrived gives 404; without it the answer is 200 and the annotation can be lost. An annotation is deleted with its trace.

## Decided

- **The brain does the judging and the recording.** It has the Phoenix key already and shares the data folder. The bot gets no new secret (TGB-B16), so the brain finds thumbs by reading the store.
- **Which answers are judged:** each with a bad sign (a thumbs-down, a finding `bad`, or a case of an answered question), and of the others 1 in 10 at random. At most 10 answers a day and 7.50 dollars a calendar month. Each score says why its answer was chosen, and a share of good answers is computed from the random ones only, because the others were chosen for being bad.
- **An answer reaches the brain in one of two ways.** A thumbs-down and a finding are read from the store. For a random choice or a case, the program that sent the answer, the bot or the gateway, leaves it in a waiting folder of the data folder with what a kept answer holds of it (MARK-B6 to MARK-B13). The brain deletes it there once it is judged or left out, and nothing stays there longer than 48 hours. The bot and the gateway delete older files too, so that none pile up where the brain does not run. The files have the rights and the masking of a kept answer.
- **The judge is not told how the person reacted**, so that the two stay independent.
- **A judge's score is never a rating.** Only a person's button press is.
- **The trace id comes from the brain**, as an optional field of `Reply` and of an outbox message, null when tracing is off. `Details` in `src/homespeaker/marked/answers.py` refuses unknown fields, so an older bot sends an answer with the new field without buttons: the setup guide says to update the brain and the bot together. For a handed-over spoken question it is that of the turn. The bot sends no trace context.
- **Conversations on Telegram get a random session name**, made by `new_session_name` and never from a chat or account number, not even as a hash. A new one begins after 30 quiet minutes, the end of a conversation. This changes TRACE-B11 and TRACE-AC10.
- **The history of scores holds no words** and is kept for a year. What has words goes with its trace or its store.
- `SPEAKER_CASE_DAYS=0` turns the judging off.

The repository is public: tests, examples and commits use made-up words, and no measured agreement with the owner's private ratings is written anywhere. Tests never touch the network. The owner is learning Python, so keep the code plain. `make check` has to pass at the end.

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

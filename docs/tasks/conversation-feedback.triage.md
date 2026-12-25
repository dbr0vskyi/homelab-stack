# Triage: conversation-feedback

## Task

Source: `docs/tasks/conversation-feedback.task.md`. Read each finished conversation once with one model call and keep, for each answer that got a sign from the person, whether it was good or bad and why, apart from the thumb's mark.

## Acceptance criteria

1. A conversation at the speaker is read once after 5 minutes without a further turn, and one in a Telegram chat once after 30 minutes without a further message or answer. A message that comes later begins a new conversation.
2. A conversation of a single question is not read. A background task, a reminder and an alert are not part of a conversation.
3. The reading is one model call that gets the exchanges in order, each with whether it was spoken and whether the person interrupted the answer. At most the latest 20 exchanges are given.
4. The result names, for each answer that got a sign, `good` or `bad`, the kind of sign from a closed list (`corrected`, `asked_again`, `interrupted`, `praised`, `complained`, `thanked`), the reasons of the thumbs task for a bad one, and the number of the exchange that holds the sign; and for the conversation one sentence on how it went.
5. A finding is dropped when it names an exchange that does not exist or does not come after the answer it judges, or a kind or reason on no list. `interrupted` is the exception to the order: it names the answer's own exchange, and is dropped where that answer was not interrupted.
6. A finding is kept in the kept answer that it is about, as `finding` with its verdict, kind of sign, reasons, the sentence on the conversation and the time of the reading. It changes nothing of a mark, and a later thumb changes or removes nothing but the mark. Where an answer has both, the mark is what counts. An answer of the speaker is kept only when it got a finding, with what a kept answer holds of a question (MARK-B6 to MARK-B13) and no chat. Files that were written before this task are read as before.
7. An answer with a finding and no mark is deleted within a day after 30 days from the reading, by the bot or by the gateway, whichever runs. `homespeaker marked` and its forms go on listing, showing and deleting marked answers only (MARK-B32). A form of its own lists the answers with a finding with id, time, way in, verdict and kind of sign, without words, shows one in full and deletes one or all.
8. A reading delays no answer and no turn, and a stop of the program does not wait for it. One that fails or exceeds its time limit keeps nothing and logs one warning without words. It is not tried again.
9. The model call of a reading adds one entry to the journal, marked as a reading's, with its tokens and without a word of anybody, so that its cost counts.
10. No word of a conversation or a finding is in a log line above DEBUG, an issue or the daily message. Putting a finding on the trace of its answer is `docs/tasks/background-judges.task.md`.
11. With `SPEAKER_CASE_DAYS=0` nothing is read, no conversation is held for reading, and answers with a finding and no mark are deleted when the bot or the gateway starts.
12. `homespeaker case-eval` or a command like it measures the reading on at least 40 made-up conversations of the repository. They include polite thanks after a bad answer, a change of topic, a joke, a complaint that is not about the answer, and a question that builds on a good answer. It reports the wrong `bad` verdicts and the missed ones apart, and calls the model only when a person starts it.
13. The setup guide says that a finished conversation is sent to Claude once more as a whole, guests' words included, what is kept of it and for how long, and how to turn it off.

## Intent

- Goal: the owner learns which answers were good or bad from how people went on talking, also when nobody pressed a thumb, without that hint passing for the owner's own rating.
- In scope: telling when a conversation at the speaker or in a Telegram chat has ended; one reading of it; keeping findings in the kept answers, their 30 days, and a command form for them; the journal entry; `SPEAKER_CASE_DAYS=0`; a measurement on made-up conversations; the setup guide; the specs, written first; `make check` passes.
- Out of scope: sending findings to a chat for confirmation; turning a confirmed answer into a test case; putting findings on traces and judging real answers (`docs/tasks/background-judges.task.md`); judging whether an answer was right (the check of unanswered questions does that); changing any prompt of an agent because of a finding; changing what the agent remembers (4 exchanges, 5 minutes); storing speaker conversations before the reading or reading one that a restart cut off.
- Assumptions:
  - A1: the gateway deletes by age only answers with a finding and no mark; unmarked answers without a finding stay the bot's to delete, after the presses that wait at Telegram (MARK-B35). If wrong: the gateway needs the bot's deletion rules and MARK-B18 and MARK-B35 are rewritten.
  - A2: the 30 days of a finding are fixed and do not follow `SPEAKER_CASE_DAYS` while it is above 0. If wrong: findings are kept longer or shorter than the owner wants and the deletion rule changes.
  - A3: a follow-up turn that does not count as meant for the speaker (FUP-B13, FUP-B17) is no part of a conversation and is not sent to the reading. If wrong: a sign is missed; the other way round, speech that was not for the speaker would be sent and could be kept.
  - A4: a reading is sent to no trace, as a check is not (CASE-B25). If wrong: a trace with the whole conversation has to be added.
  - A5: a finding is written beside the mark of a marked answer too; "a thumb wins" means only that verdict and reasons of the mark stay. If wrong: marked answers get no `finding` and the outputs of `homespeaker marked` never hold one.
  - A6: a journal entry is added when the call gets a reply, as for a check (JRN-B11), also when the reply cannot be used. If wrong: cost is counted differently.

## Existing documents

- `docs/specs/marked-answers.spec.md`: the kept answers, the mark, what a kept answer holds, deletion by age, `SPEAKER_CASE_DAYS=0`, `homespeaker marked`; says nothing of findings, of answers of the text agent or of the gateway writing or deleting them
- `docs/specs/answer-buttons.spec.md`: the thumbs, the take-back and the four reasons
- `docs/specs/voice-turn.spec.md`: the speaker's conversation with a quiet time of 5 minutes, which turns are remembered (TURN-B30 to TURN-B33)
- `docs/specs/follow-up-turn.spec.md`: follow-up turns, words of ending (FUP-B7), speech not meant for the speaker
- `docs/specs/conversation-memory.spec.md`: what an exchange is, the 4 exchanges, kept in memory only
- `docs/specs/telegram-bot.spec.md`: the bot's messages, its only Claude request being the check (TGB-B43), words kept out of the log (TGB-B12)
- `docs/specs/brain-tasks.spec.md`, `docs/specs/outbox.spec.md`, `docs/specs/reminders.spec.md`: what reaches a chat through the outbox
- `docs/specs/question-cases.spec.md`, `docs/specs/case-check.spec.md`: the check of one answer: one call, not traced, dropped at a stop, delays nothing
- `docs/specs/case-check-evaluation.spec.md`: the measurement of the check on made-up cases
- `docs/specs/question-journal.spec.md`: journal entries, the check's own entry (JRN-B11), costs
- `docs/specs/owner-alerts.spec.md`: the daily message of errors and the spending alerts, both made from the journal
- `docs/specs/prompts.spec.md`: the names and facts of the prompts
- `docs/specs/brain-evaluation.spec.md`: the check that every prompt is measured (BEV-B32)
- `docs/adr/cut-short-answers-are-remembered-whole.adr.md`: an answer cut short by a wake word is remembered whole
- `docs/tasks/telegram-thumbs.task.md`: names reading a conversation as a later task; the reasons of a thumb
- `docs/setup-guide.md`: its parts on marking answers and on unanswered questions tell what is kept

## Uncertainties

- U1 data: is a word of ending such as "thank you" in a follow-up turn, which ends the turn with no answer and no model call (FUP-B7), part of the conversation that is read? Shapes whether `thanked` can be seen at the speaker and whether one question with thanks is read. Route: owner
- U2 data: are questions that got no real answer (a failure, an apology, a turn that was not remembered) exchanges of the conversation? Shapes what is sent, what counts as a single question and whether a repeated question after a failure is seen. Route: owner
- U3 data: to which conversation does the late answer to a spoken question belong, which the owner gets in a Telegram chat? Shapes which answers either reading can judge. Route: owner
- U4 existing behaviour: a message of the outbox holds its text, its chat and the details of the answer, so can the bot tell the late answer to a message from the answer of a background task, which is no part of a conversation? Shapes whether late answers are read and whether the outbox message changes. Route: code
- U5 terms: what makes an answer interrupted: a wake word only, or also a stop request, and also one before any of the answer played? Shapes what is marked interrupted and which cut-off answers are read. Route: owner
- U6 limits: what restarts the quiet time: every turn and message, or only those that become part of the conversation (a failed turn, a `say` turn, speech not meant for the speaker, a photo or a command)? Shapes when a conversation ends (criterion 1). Route: owner
- U7 failures: what is kept when the result holds two findings for one answer? Shapes the result and `finding`, which holds one verdict and one kind. Route: owner
- U8 failures: what is done with a finding whose parts disagree, such as `good` with `corrected`, `bad` with `thanked`, `good` with reasons or `bad` with none? Shapes which findings are dropped beyond criterion 5. Route: owner
- U9 names: what is the form of its own for findings called? Shapes the behaviours of the command and the setup guide. Route: owner
- U10 side effects: for an answer with both a mark and a finding, what do the two deletes remove, and is it listed among the findings? Shapes MARK-B29, MARK-B30 and the new form. Route: owner
- U11 side effects: do `homespeaker marked show` and its JSON print the `finding` of a marked answer? Shapes MARK-B27 and MARK-B28 and what a reader of marked answers sees. Route: owner
- U12 life cycle: with `SPEAKER_CASE_DAYS=0`, does taking back the mark of an answer that has a finding delete the whole answer (MARK-B23) or only the mark (criterion 6)? Shapes MARK-B23. Route: owner
- U13 limits: how long may the model call of a reading take, and do readings run one after another? Detail of criterion 8. Route: plan
- U14 limits: is a very long question or answer shortened before it is given to the model? Detail of the request. Route: plan
- U15 names: which command measures the reading, and what counts besides wrong and missed `bad` verdicts (criterion 12)? Detail of the measurement. Route: plan
- U16 failures: what happens to a finding whose answer is not kept, could not be written or was deleted meanwhile, and to the writes of the bot and the gateway on one folder? Detail of the writing. Route: plan
- U17 dependencies: a program of an older version refuses a kept answer with an unknown field (`src/homespeaker/marked/answers.py`), so how are the services updated together? Detail of the rollout. Route: plan

## Gaps

- G1 spec gap: reading a finished conversation (when it has ended, what it holds, the one model call, its result, what is dropped, failures, stop, logs, `SPEAKER_CASE_DAYS=0`, what the setup guide says is sent); no spec owns it yet. Searched `.tempergraph/capabilities.md` and `docs/specs/` for "finding", "reading", "has ended", "quiet time": only the agent's memory (CONV-B3, TURN-B30) and traces' sessions. Findable
- G2 spec gap: measuring the reading on made-up conversations; no spec owns it yet. `docs/specs/case-check-evaluation.spec.md` covers the check of one answer only; searched `docs/specs/` for "conversation" beside "evaluat": no measurement of conversations. Findable
- G3 spec update: kept answers gain a finding, answers of the speaker with no chat, deletion after 30 days by bot or gateway, `SPEAKER_CASE_DAYS=0`, a command form for findings and the guide's words on what is kept; `docs/specs/marked-answers.spec.md` owns it and knows only marks and answers of the brain (MARK-B5, MARK-B6, MARK-B18 to MARK-B33). Findable
- G4 spec update: a journal entry marked as a reading's; `docs/specs/question-journal.spec.md` owns it and has one for checks only (JRN-B1, JRN-B11). Findable
- G5 spec update: a reading's entry is no question in the daily message and counts in the spending alerts; `docs/specs/owner-alerts.spec.md` owns it and names entries of checks only (TGB-B9, TGB-B10). Findable
- G6 spec update: the bot asks Claude for a reading too; `docs/specs/telegram-bot.spec.md` says the check is its only request (TGB-B43). Findable
- G7 spec update: a new prompt with its name and model setting; `docs/specs/prompts.spec.md` owns the list of the home's prompts (PRM-B2, PRM-AC2, PRM-AC3). Findable
- G8 spec update: how the new prompt is measured under the rule that every prompt is named by a suite of `evals/` or excepted; `docs/specs/brain-evaluation.spec.md` owns it (BEV-B32). Findable
- G9 existing behaviour: a file among the kept answers that cannot be read as one is never deleted by age and counts as not there, and what an interrupted write left is deleted; `src/homespeaker/marked/store.py` does it, `docs/specs/marked-answers.spec.md` owns it. Searched that spec for "read", "interrupted", "damaged": nothing. Findable
- G10 existing behaviour: sending a message of the outbox again writes its kept answer anew under the same id unless it is marked, which would drop a finding; `src/homespeaker/marked/store.py` (`keep`), owned by `docs/specs/marked-answers.spec.md`. Searched that spec and `docs/specs/outbox.spec.md` for "again", "same id": only the sending again (OUT-B7). Findable

## Owner decisions

- U1: When someone ends a talk at the speaker with "thank you" or another word of ending, should the reading see it?
  - Options: a) no, only questions that got an answer are read; b) yes, the words of ending are an exchange with no answer, so they can be a sign
  - Default: a
  - If wrong: thanks at the speaker are never counted, and one question followed by thanks is not read
- U2: Should questions that got no answer (a failure or an apology) be part of the conversation that is read?
  - Options: a) no, only answered questions are read and counted; b) yes, they are given with their failure text or no answer, so a repeated question can be a sign
  - Default: a
  - If wrong: a person asking again after a failure is missed, or a question with one failed try is not read
- U3: A spoken question's late answer arrives in your Telegram chat. Which conversation should it belong to?
  - Options: a) neither, it is not read; b) the Telegram chat's conversation; c) the speaker's conversation that asked
  - Default: a
  - If wrong: signs on late spoken answers are lost
- U5: What counts as the person interrupting a spoken answer?
  - Options: a) the wake word after part of the answer was sent, as the speaker's memory does; b) the wake word or a stop of the answer, also before any of it played
  - Default: a
  - If wrong: some interrupted answers are not judged
- U6: Which events restart the quiet time after which a conversation is read?
  - Options: a) only questions and answers that become part of the conversation; b) every turn of the speaker and every message of the chat, failed ones and photos included
  - Default: a
  - If wrong: a conversation is read a little early and a later sign falls into a new conversation
- U7: If the model gives two signs for the same answer, which should be kept?
  - Options: a) the one from the latest exchange; b) the one from the earliest exchange; c) neither
  - Default: a
  - If wrong: an answer carries the less telling of two verdicts
- U8: What should happen to a finding that contradicts itself, such as `good` with `corrected`?
  - Options: a) keep any finding whose kind and reasons are on the lists, but no reasons for a `good` one; b) also drop a finding whose kind does not fit its verdict
  - Default: a
  - If wrong: a few contradictory hints are kept
- U9: What should the command for findings be called?
  - Options: a) `homespeaker findings`, with `show` and `delete`; b) `homespeaker marked findings`, with `show` and `delete`
  - Default: a
  - If wrong: the command is renamed and the guide changed
- U10: For an answer that has both your mark and a finding, what should the delete commands remove?
  - Options: a) each command removes only its own part, and the file goes when neither is left; b) either command deletes the whole answer; c) the findings command leaves marked answers out altogether
  - Default: a
  - If wrong: a delete leaves words on disk that you expected gone, or removes more than meant
- U11: Should `homespeaker marked show`, also as JSON, print the finding of a marked answer?
  - Options: a) no, its output stays as it is; b) yes, as a separate field `finding`
  - Default: a
  - If wrong: the finding of a marked answer is seen only through the findings command
- U12: With `SPEAKER_CASE_DAYS=0`, you take back the mark of an answer that also has a finding. What is deleted?
  - Options: a) the mark only; the answer goes at the next start as other findings do (criteria 6 and 11); b) the whole answer at once, as a take-back does today
  - Default: a
  - If wrong: the words stay on disk until the next start

## Route

- Deliver: code
- Route: discovery

# Hand-off: conversation-feedback

## Problem

The owner learns which answers were good or bad only when somebody presses a thumb, and the speaker has no thumbs. Each finished conversation at the speaker and in a Telegram chat is to be read once, with one model call, for how the person reacted, and what is found is kept as a hint apart from the owner's marks.

## Gaps closed

- G1: `docs/specs/conversation-reading.spec.md` (READ-B1 to READ-B29)
- G2: `docs/specs/conversation-reading-evaluation.spec.md` (RDEV-B1 to RDEV-B6)
- G3: `docs/specs/answer-findings.spec.md` (FIND-B1 to FIND-B6, FIND-B8 to FIND-B16, FIND-B18), `docs/specs/marked-answers.spec.md` (MARK-B6, MARK-B7, MARK-B18, MARK-B19, MARK-B21, MARK-B23, MARK-B24, MARK-B26, MARK-B29, MARK-B30, MARK-B33, MARK-B35, MARK-B42, MARK-B43) and `docs/specs/answer-buttons.spec.md` (BTN-B19)
- G4: `docs/specs/question-journal.spec.md` (JRN-B20)
- G5: `docs/specs/owner-alerts.spec.md` (TGB-B9, TGB-B10)
- G6: `docs/specs/telegram-bot.spec.md` (TGB-B43)
- G7: `docs/specs/prompts.spec.md` (PRM-B2, PRM-B8, PRM-B9, PRM-AC25): the prompt is `conversation-reading`, its model setting `SPEAKER_LLM_MODEL`
- G8: `docs/specs/brain-evaluation.spec.md` (BEV-B32)
- G9: `docs/specs/marked-answers.spec.md` (MARK-B37 to MARK-B40)
- G10: `docs/specs/marked-answers.spec.md` (MARK-B41) and `docs/specs/answer-findings.spec.md` (FIND-B6)

## Uncertainties closed

- U1: Assumed: default a, only questions that got an answer are exchanges, and words of ending are not read (READ-B1). If wrong: thanks at the speaker are never counted, and one question followed by thanks is not read.
- U2: Assumed: default a, a failure, an apology and a turn that is not remembered are no exchange (READ-B1, READ-B2). If wrong: a person asking again after a failure is missed, or a question with one failed try is not read.
- U3: Assumed: default a, the late answer to a spoken question is in neither conversation (READ-B3). If wrong: signs on late spoken answers are lost.
- U4: Answered: not from anything that says it. A message of the outbox holds its text, chat and details (`src/homespeaker/outbox.py`, lines 33-70). A late answer to a message and a background task's answer both have `way_in` `Telegram`, and a task's stored calls lose their prompt names (`src/homespeaker/brain/tasks.py`, lines 213-225), so after a restart of the brain `background-task` in `prompts` is no sure sign; the text's first line, `Your request: ` (`src/homespeaker/brain/service.py`, lines 216-218), is what sets a task's answer apart. READ-B2 and READ-B3 say what is part of a conversation; how the bot tells them apart is left to the plan.
- U5: Assumed: default a, a wake word after part of the answer was sent, as TURN-B32 has it (READ-B4). If wrong: some interrupted answers are not judged.
- U6: Assumed: default a, only an exchange that joins restarts the quiet time, and a turn or text still under way holds off the end until the quiet time has passed since it began (READ-B5, READ-B6). If wrong: a conversation is read a little early and a later sign falls into a new conversation.
- U7: Assumed: default a, the finding whose sign is latest (READ-B20). If wrong: an answer carries the less telling of two verdicts.
- U8: Assumed: default a, any finding with listed words is kept, and a `good` one without reasons (READ-B15, READ-B19). If wrong: a few contradictory hints are kept.
- U9: Assumed: default a, `homespeaker findings` with `show` and `delete` (FIND-B12 to FIND-B18). If wrong: the command is renamed and the guide changed.
- U10: Assumed: default a, each delete removes its own part and the answer goes when neither is left; a marked answer with a finding is listed (FIND-B12, FIND-B14, FIND-B15, MARK-B42). If wrong: a delete leaves words on disk that were expected gone, or removes more than meant.
- U11: Assumed: default a, `homespeaker marked` prints no finding (MARK-B43). If wrong: the finding of a marked answer is seen only through `homespeaker findings`.
- U12: Assumed: default a, the take-back removes the mark and the answer goes at the next start (FIND-B11, FIND-B10, MARK-B23). If wrong: the words stay on disk until that start.

## Changed documents

- `docs/specs/conversation-reading.spec.md`: new
- `docs/specs/answer-findings.spec.md`: new
- `docs/specs/conversation-reading-evaluation.spec.md`: new
- `docs/specs/marked-answers.spec.md`
- `docs/specs/answer-buttons.spec.md` (BTN-B19, BTN-AC12, a scenario of BTN-B11, a `Depends on` row)
- `docs/specs/telegram-bot.spec.md`
- `docs/specs/question-journal.spec.md`
- `docs/specs/owner-alerts.spec.md`
- `docs/specs/prompts.spec.md`
- `docs/specs/brain-evaluation.spec.md`
- `docs/specs/overview.spec.md`

## Decisions

- U1: default taken a
- U2: default taken a
- U3: default taken a
- U5: default taken a
- U6: default taken a
- U7: default taken a
- U8: default taken a
- U9: default taken a
- U10: default taken a
- U11: default taken a
- U12: default taken a
- A take-back keeps an answer with a finding for at least 24 hours, also past its 30 days (FIND-B8). Criterion 7 names no take-back, and this leaves the time to mark anew that MARK-B19 gives.
- The exchanges go to the model in the order their questions were asked, so a late answer does not move its question (READ-B10).
- A chat's exchange joins once Telegram has taken the whole answer (READ-B2), so nothing is judged that the person did not get.
- The prompt of the reading is named `conversation-reading` (PRM-B2).
- BTN-B19 changed: the deletions that this task adds (FIND-B8, FIND-B10) can take an answer before a press that waited on it is done, so they join MARK-B21 and MARK-B36 as its exceptions.
- A file written without a finding stays a kept answer like any other (criterion 6, MARK-B26 to MARK-B28); no behaviour of its own states it.

## Inferred behaviours

- READ-B13, READ-B14: the task's `Decided` section (`docs/tasks/conversation-feedback.task.md`); no numbered criterion asks for them
- READ-B25: the task's `Decided` section and the triage note's `Out of scope`
- READ-B27: triage assumption A4 and CASE-B25
- READ-B24, READ-B26, the part on account numbers: TGB-B12
- FIND-B8, the 24 hours after a take-back: MARK-B19
- FIND-B9: triage assumption A1
- FIND-B13, the mark in what `show` prints: MARK-B27
- FIND-B18: MARK-B31
- RDEV-B3, RDEV-B5: CEV-B3 and CEV-B5
- MARK-B37: tested (`tests/test_marked_answers.py`, lines 390-401)
- MARK-B38, MARK-B39: tested (`tests/test_marked_answers.py`, lines 534-564)
- MARK-B40: tested (`tests/test_marked_answers.py`, lines 603-620)
- MARK-B41: tested (`tests/test_marked_answers.py`, lines 298-329)

## Open questions

- None

## Left to the plan

- How long the model call of a reading may take, and whether readings run one after another (U13, criterion 8)
- Whether a very long question or answer is shortened before the model gets it (U14); READ-B10 gives the whole, so shortening needs that behaviour changed
- The command that measures the reading and what it reports besides wrong and missed `bad` verdicts (U15)
- A finding whose answer is not kept, cannot be written or was deleted meanwhile, and the writes of the bot and the gateway on one folder (U16)
- A program of an older version refuses a kept answer with an unknown field and then keeps the file for good (MARK-B38), so the services are updated together (U17)
- How the bot tells the late answer to a message from a background task's answer, a reminder, a late spoken answer and a notice of failure (U4); a further part of the outbox message would change OUT-B1
- A chat text whose answer never comes holds off the end of its conversation only until the quiet time after its arrival (READ-B6); a run that a crash cuts off tells the bot nothing
- Two findings about one answer with their signs in the same exchange: which one is kept (READ-B20)
- Whether the bot waits for the presses that Telegram holds before it deletes an old answer with a finding, as MARK-B35 does for one without (BTN-B19 allows either)
- A kept answer's file without `finding` must load although the model forbids unknown fields (`src/homespeaker/marked/answers.py`, lines 55-82): a test for it
- What an unfinished write of the gateway left is deleted by the bot only (MARK-B39): without a running bot it stays
- The names of the fields inside `finding`, and whether `homespeaker findings show` also prints JSON
- The verdict that each hard conversation case expects (RDEV-B2)
- The setup guide: what it says of the 2 days (`docs/setup-guide.md`, lines 179-201) and of what the spending alerts count (line 301), and its part on the reading (READ-B29)
- The prompts guide: which prompts show in no trace and are measured apart (`docs/prompts-guide.md`, lines 42 and 67)
- `conversation-reading` joins the prompts measured elsewhere (`tests/test_brain_suites.py`, line 189; BEV-B32)

## Reach

- `src/homespeaker/marked/store.py` (lines 38-80, 150-283): keeps, lists, deletes and tidies kept answers; the gateway would be its second writer
- `src/homespeaker/marked/answers.py` (lines 55-100): the kept answer's model, which forbids unknown fields
- `src/homespeaker/telegram/bot.py` (lines 173-327, 387-440): sends a chat's answers, late ones included, and starts and stops the store's tidying
- `src/homespeaker/telegram/buttons.py` (lines 116-147): keeps an answer before it is sent
- `src/homespeaker/gateway/turn.py` (lines 102-115, 271-281): remembers a turn's exchange
- `src/homespeaker/gateway/service.py` (lines 63, 180-250, 314-350): the speaker's quiet time, the wake word over an answer, the close and the tidying at start
- `src/homespeaker/conversation.py` (lines 14-50): the agent's 4 exchanges, apart from which a conversation is held
- `src/homespeaker/journal.py` (lines 56-110): the entry and its mark of a check
- `src/homespeaker/telegram/watch.py` (lines 155-171, 236-248): the spending counts every entry; the daily summary leaves out checks only
- `src/homespeaker/brain/service.py` (lines 612-686): leaves a task's answer in the outbox with its details
- `src/homespeaker/prompts.py` (lines 23-36): the list of prompts
- `src/homespeaker/cli.py` (lines 697-741, 855-930): `marked`, `case-eval` and the registration of commands
- `docker-compose.yml` (lines 297-400): the environment and data volume of the `gateway` and `telegram` services

## Reading list

- `docs/specs/conversation-reading.spec.md` (READ-B1 to READ-B29): when a conversation ends, what is read and what is dropped
- `docs/specs/answer-findings.spec.md` (FIND-B1 to FIND-B6, FIND-B8 to FIND-B16, FIND-B18): keeping, showing and deleting findings
- `docs/specs/conversation-reading-evaluation.spec.md` (RDEV-B1 to RDEV-B6): the measurement
- `docs/specs/marked-answers.spec.md` (MARK-B6 to MARK-B13, MARK-B18 to MARK-B23, MARK-B26 to MARK-B33, MARK-B35, MARK-B37 to MARK-B43): the kept answers that findings go into
- `docs/specs/answer-buttons.spec.md` (BTN-B19, BTN-AC12): a press that waited, against the new deletions
- `docs/specs/question-journal.spec.md` (JRN-B8, JRN-B11, JRN-B20): the reading's entry
- `docs/specs/telegram-bot.spec.md` (TGB-B2, TGB-B43): the chat's answers and the bot's Claude requests
- `docs/specs/voice-turn.spec.md` (TURN-B30 to TURN-B33): which turns are remembered and when a wake word cuts one
- `docs/specs/prompts.spec.md` (PRM-B2, PRM-B9, PRM-AC2, PRM-AC25): the new prompt's name, setting and failure
- `src/homespeaker/marked/store.py` (lines 38-80, 150-283): the writing, listing and deleting to extend
- `src/homespeaker/marked/answers.py` (lines 40-100): the reasons and the kept answer's model
- `src/homespeaker/telegram/bot.py` (lines 100-327, 387-460): where a chat's exchanges arise, where the program starts and stops and where the start's deletion waits for the presses
- `src/homespeaker/gateway/turn.py` (lines 102-115, 271-330): where the speaker's exchanges arise
- `src/homespeaker/gateway/service.py` (lines 60-110, 180-250, 314-350): quiet time, barge-in, close and start
- `src/homespeaker/conversation.py` (lines 14-50): the exchange
- `src/homespeaker/unanswered/check.py` (lines 24-100): one model call with structured output and a time limit
- `src/homespeaker/unanswered/notes.py` (lines 127-225): a call that delays nothing, its warning and its journal entry
- `src/homespeaker/unanswered/evaluation.py` (lines 23-200): the measurement of the check, the pattern for the new one
- `src/homespeaker/journal.py` (lines 56-110): the entry to mark as a reading's
- `src/homespeaker/telegram/watch.py` (lines 155-248): the daily summary and the spending
- `src/homespeaker/outbox.py` (lines 33-80): what a message holds
- `src/homespeaker/brain/service.py` (lines 216-218, 612-686): what a task's message looks like
- `src/homespeaker/prompts.py` (lines 23-36): where a prompt is listed
- `src/homespeaker/cli.py` (lines 463-481, 697-741, 855-930): the commands to extend
- `tests/test_marked_answers.py` (lines 298-329, 534-564, 603-620): what the store does today
- `tests/test_brain_suites.py` (lines 188-216): the prompts measured elsewhere
- `evals/README.md` (lines 143-188): how check cases are described
- `docs/setup-guide.md` (lines 155-303): the parts on the bot, marking, unanswered questions and costs
- `docker-compose.yml` (lines 297-400): the two services

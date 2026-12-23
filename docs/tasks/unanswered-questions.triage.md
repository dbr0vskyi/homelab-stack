# Triage: unanswered-questions

## Task

Source: `docs/tasks/unanswered-questions.task.md`. Notice each question the home did not answer, sort it by what was missing, keep it on the home server, and open a GitHub issue for each missing ability.

## Acceptance criteria

1. A question whose turn failed, ran out of time or ended with the fixed sentence for an unfinished answer is kept as a case with its stage and kind of failure, without a model call. So are an answer that Telegram did not deliver, and a message that is not text (a voice message, a photo), kept as its kind only and never with its content.
2. A question that was answered is checked by one model call after the person has the answer; the check delays no answer and no following question, and a check that fails or takes too long changes nothing for anybody and is logged as one warning without any words.
3. A question that the check finds answered leaves nothing behind. For one that it finds not answered, the case holds the time, the way in, the question, the answer, the cause, the missing ability and the explanation.
4. Each question is noted at most once, whichever programs took part in answering it. A question whose answer is still pending is not noted by the program that asked; the function for late results notes it when the result is ready.
5. Cases are in the data folder, readable by their user only, and are deleted after 30 days. The number of days is a setting, and 0 turns the whole feature off: no check is made, nothing is kept and no issue is opened.
6. No words of a question, an answer or an explanation are in the journal or in a log line above DEBUG. Keys are masked in a case.
7. Each question leaves one INFO log line that holds no words: whether it was answered, the cause from the closed list if not, and the names of the tools used. `homespeaker unanswered` lists the cases of the kept days grouped by missing ability, can show one group in full, and can delete one case or all of them.
8. Once a day the Telegram bot opens one GitHub issue for each missing ability that has a new case and no issue yet. An ability with an open issue gets no second one; one whose issue was closed before the new case has that issue reopened. Technical failures of one stage and kind get an issue only after 3 cases within 7 days.
9. The title and text of an issue come from the code's closed lists alone. A test proves it with cases whose question, answer and explanation hold marker words, and none of them reaches the request to GitHub.
10. The issue is opened with a token of its own, a setting that is a secret, given to the `telegram` service only; the spec, the Compose file and its test that list that service's secrets say so. Without the token everything else works and the owner is still told. When GitHub cannot be reached, the next day's run tries again without opening a duplicate.
11. The owner gets at most one message a day in the private chat, and only when there are new cases: the abilities that were missing, how often, the links of issues opened or reopened, and for `other` the explanations.
12. The cost of the checks is in the journal, so that spending alerts count it, and an entry of a check can be told apart from one of a question, so that the daily summary skips it.
13. `evals/` has a set of at least 30 made-up questions with answers and the expected verdict, with honest "no" answers, refusals, half answers and misheard questions, with misheard stop names, among them, and a command runs the check over it and reports the misses, wrongly found cases and wrong abilities. The operator runs it with the real model; the run itself cannot.
14. The setup guide says that what people at home said is kept, guests included, and where, for how long, how to delete it and how to turn it off, and how to make the GitHub token with access to the issues of this one repository only.

## Intent

- Goal: the owner learns which questions at home get no useful answer, so that the next abilities of the agents are chosen from real needs, with no word anybody said becoming public
- In scope: finding cases by rule and by a model check; keeping them in the data folder; the `homespeaker unanswered` command; the GitHub issues; the owner's daily message about cases; the cost of checks in the journal; an evaluation set and its command; the setup guide; a function for late results
- Out of scope: building any missing ability; changing the golden cases; any change to what the agents answer; any change in `brain/`; running the evaluation with the real model during the run
- Assumptions:
  - A1: only the voice gateway, the Telegram bot and the late-result function note questions; `ask`, `eval`, `voice-check` and `say` note nothing, as they add nothing to the journal (JRN-B4). If wrong: more call sites and behaviours
  - A2: the smart agent is not on `main`, so no question is pending today and the gateway and bot change only by their one call. If wrong: the callers need a way to know that an answer is pending
  - A3: "keys" in criterion 6 are the values of the secret settings, as CFG-B5 masks them, the new GitHub token among them. If wrong: a pattern search for keys somebody typed is needed
  - A4: a command such as `/start` is not a question and is not a case. If wrong: greetings are noted as cases
  - A5: the check's time limit and the wording of the owner's message and of the issue are for the plan. If wrong: a behaviour states a number or a text that was not asked for

## Existing documents

- `docs/specs/question-journal.spec.md`: what a journal entry holds and when one is added; one entry per question, no notion of a check. It already states that a turn ended before its answer still lets the agent finish and is journalled (JRN-B2, TGB-AC15)
- `docs/specs/owner-alerts.spec.md`: speaker-down, daily error summary at 9:00 and spending alerts; nothing about cases
- `docs/specs/telegram-bot.spec.md`: apology (TGB-B5), hint for non-text messages (TGB-B6), no memory of a chat (TGB-B26), undelivered answers (TGB-B30), log without words (TGB-B12), the service's four secrets (TGB-B16), stop behaviour (TGB-B39 to TGB-B41)
- `docs/specs/voice-turn.spec.md`: failures and deadline (TURN-B12), interrupted turns (TURN-B14, TURN-B15), turns without words (TURN-B4), words at DEBUG only (TURN-B20)
- `docs/specs/voice-gateway.spec.md`: the gateway service's secrets (GATE-B20) and memory limit (GATE-B15)
- `docs/specs/text-agent.spec.md`: the answer that says it could not finish (AGT-B13, AGT-B35); what a turn gives its caller (AGT-B14: tool names and arguments, not results)
- `docs/specs/settings.spec.md`: the settings, their defaults and the masking of secrets (CFG-B2, CFG-B5, CFG-B6)
- `docs/specs/overview.spec.md`: `.env.example` (SYS-B4); setup already adds an empty line for every secret of the Compose file, the new token's included (SYS-B10, SYS-AC10)
- `docs/specs/evaluation.spec.md`, `docs/specs/agent-evaluation.spec.md`: golden cases for a function that answers questions; nothing about judging a verdict
- `docs/specs/outbox.spec.md`: files in the data folder readable by their user only (OUT-B4)
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`: journal files in the shared volume, no words in them; no criterion contradicts it
- `docs/adr/gateway-keys-as-compose-secrets.adr.md`: keys reach a service as Compose secrets; a missing variable stops the service that uses the secret

## Uncertainties

- U1 actors: a message that is not text never reaches `Chat.answer` or `Journal.record` (it goes to the fixed hint of TGB-B6), while the task says each case is noted where `Journal.record` is called and `bot.py` changes by one call in `Chat.answer`. Is a second call where the hint is sent allowed? Shapes where non-text cases are noted. Route: code
- U2 data: what are the stage, kind, cause and missing ability of a non-text message and of an undelivered answer, and do they count as technical failures (3 cases in 7 days) or as a missing ability (issue after the first)? Shapes which of them reach an issue and how they are grouped. Route: owner
- U3 data: what is the missing ability of a case found by rule, and how do `homespeaker unanswered`, the owner's message and the issues group technical failures, which have a stage and kind and no ability? Shapes the grouping behaviours of criteria 7, 8 and 11. Route: docs
- U5 terms: what are the values of the closed list of causes, and is the list of abilities exactly the task's examples? Shapes the verdict and the issue texts. Route: docs
- U6 actors: is a turn that was interrupted, but has an answer, checked by the model or dropped? The task says only that it is no case by rule. Shapes whether interrupted turns can leave cases. Route: owner
- U7 limits: with one check at a time, does a question answered while a check runs wait its turn or go unchecked, and does the same hold for the bot, whose chats answer at once? Shapes whether every answered question is checked (criterion 2). Route: owner
- U8 life cycle: does a stop of the bot drop a running check as the gateway does, or wait for it within its stop grace period (TGB-B39 to TGB-B41)? Shapes the stop behaviour. Route: docs
- U9 life cycle: when the number of days is set to 0 while cases exist, are they deleted or left, and are waiting owner messages and issues still sent? Shapes the off behaviour of criterion 5. Route: owner
- U10 limits: when is a case older than the kept days deleted: at once, when the next case is written, or by a daily run that also works when no case comes? Shapes what "deleted after 30 days" means. Route: docs
- U11 side effects: does a question have its INFO line of criterion 7 when the feature is off, when the check fails or is dropped, when it is pending, or when no words were heard? Shapes the log behaviour and how it meets the one warning of criterion 2. Route: owner
- U12 failures: an issue that could not be opened is opened by a later day's run: does the owner get its link then, when there are no new cases (criterion 11 allows a message only with new cases)? Shapes the message behaviour. Route: owner
- U13 dependencies: how does the bot know that an ability already has an issue, open or closed, also after its own state is lost or a reply from GitHub never arrived: by the state in the data folder, or by searching the repository's issues? Shapes the no-duplicate behaviour. Route: source
- U14 names: how does the pending or late result reach the module: which way-in name, and what besides the way in and the failure does the function take (question, answer, tool results, ability)? Shapes the behaviour of the late-result function. Route: docs
- U15 names: the names of the days setting and of the token setting, how the target repository is named, the subcommands of `homespeaker unanswered`, how one case is named for deletion, and the name of the evaluation command. Detail of names. Route: plan
- U16 limits: the check's time limit, the hour of the daily run and whether the owner's message about cases is the 9:00 summary's or its own. Detail for the plan. Route: plan
- U17 limits: a bound on the size of a case file and of the owner's message (Telegram's message limit). Detail for the plan. Route: plan
- U18 dependencies: do the gateway and telegram containers run as one user, so that the bot can read cases the gateway wrote with access for their user only? Detail of file access. Route: plan
- U19 existing behaviour: the bot keeps no memory of a chat (TGB-B26), so a question on Telegram has no exchange before it. Does the check get one? Shapes what the check is given and whether the bot keeps the last exchange. Route: owner

## Gaps

- G1 spec gap: finding cases (by rule, by one model call with its inputs and verdict, at most once, late results, closed lists) and the one INFO line per question without words; no spec owns it, a new capability for unanswered questions, within the log rules of `docs/specs/telegram-bot.spec.md` (TGB-B12) and `docs/specs/voice-turn.spec.md` (TURN-B20) and beside the one entry per question of `docs/specs/question-journal.spec.md`. One input, the result of each tool used, is existing behaviour no spec states: `docs/specs/text-agent.spec.md` AGT-B14 and AGT-AC14 give the caller each call's name and arguments only, while the code already keeps the redacted result (`src/homespeaker/agent.py` line 151, `ToolCall.output` in `src/homespeaker/records.py`), so AGT-B14 is the owner of that rule. The Telegram `Reply` carries no tool calls (`src/homespeaker/telegram/brain.py`), so the bot cannot hand them on today. Also for this row: how a speech-to-text failure (a failed turn, JRN-B2) sits between criterion 1 and the task's "no words were heard" rule, and whether the check's call is traced (AGT-B15 traces turns, not a check). Searched `docs/specs/` and `.tempergraph/capabilities.md` for "unanswered", "case", "verdict", "brain", "smart agent", and for a per-question log line: nothing states one; read AGT-B11 and AGT-B14 for tool results. Findable
- G2 spec gap: keeping, ageing, masking, listing, showing and deleting cases, the `homespeaker unanswered` command, and turning the feature off; owned by the new unanswered-questions capability (`docs/specs/settings.spec.md` CFG-B5 covers output, logs, errors and traces, not stored files; `docs/specs/outbox.spec.md` OUT-B4 covers only its own files). Searched `docs/specs/` for "30 days", "kept days", "delete" (only the journal and the outbox), and `docs/specs/` and `src/homespeaker/cli.py` for "unanswered": nothing. Findable
- G5 spec gap: opening and reopening GitHub issues from closed lists, once a day, with a threshold for technical failures and retry without duplicates; no spec owns it, the new unanswered-questions capability or a capability of its own. Searched for "GitHub", "issue": nothing. Findable
- G6 spec update: the owner's daily message about cases; `docs/specs/owner-alerts.spec.md` owns messages to the owner and has none (ALR-B3 and ALR-B4 name their alerts). Searched it for "ability", "case", "once a day": only the error summary. Findable
- G7 spec update: a journal entry for a check, told apart from a question's, which the daily summary skips while spending counts it; `docs/specs/question-journal.spec.md` (JRN-B1, JRN-B2, JRN-B3 state what an entry holds and one entry per question) and `docs/specs/owner-alerts.spec.md` (TGB-B9 counts "questions of the day", TGB-B10 the journal's model calls). Searched both for "check": no check entry. Findable
- G9 spec update: the `telegram` service's secrets; `docs/specs/telegram-bot.spec.md` (TGB-B16, TGB-AC4 say exactly four keys), with `tests/test_gateway_compose.py`. Searched the specs for "GitHub token": nothing. Findable
- G10 spec update: the new settings (days, token) and their defaults; `docs/specs/settings.spec.md` (CFG-B2 lists every setting). Searched it for "days", "GitHub": nothing. Findable
- G11 spec gap: evaluating the check against expected verdicts with its own command; `docs/specs/evaluation.spec.md` owns case files and reports of expectations on answers and tool calls, none on a verdict, so the rule belongs to the new unanswered-questions capability. Searched the evaluation specs for "verdict", "misheard": only the harness's pass or failure (EVAL-B27). Findable
- G12 spec gap: the setup guide's notice about what is kept and how to make the token; same new capability, beside TGB-B35. Searched the specs for "setup guide", "guest": only the bot and speaker guides. Findable
- G13 existing behaviour: the fixed sentence for an unfinished answer and an answer that Telegram does not take are both no failure today (no stage, no kind; the send failure is logged by its error type only). Which stage and kind does each case carry, and does the unfinished answer stay uncounted in the journal and the daily summary? `docs/specs/telegram-bot.spec.md` (TGB-B30), `docs/specs/question-journal.spec.md` (JRN-B3) and `docs/specs/text-agent.spec.md` (AGT-B13, AGT-B35) state none of it. Searched `src/homespeaker/telegram/bot.py` `Chat.answer` and those specs. Findable

## Owner decisions

- U2: How should a voice message or photo, and an answer Telegram did not deliver, count towards GitHub issues?
  - Options: a) the message as the ability "reading voice messages or photos" (issue after the first), the undelivered answer as a technical failure (3 in 7 days); b) both as technical failures; c) both kept as cases that never open an issue
  - Default: a
  - If wrong: an issue the owner did not want is opened and has to be closed
- U6: Should a turn that was interrupted after its answer was made be checked by the model?
  - Options: a) no, interrupted turns leave no case unless they failed; b) yes, check it as any answered question
  - Default: a
  - If wrong: misunderstandings that the person cut off are never noted
- U7: When a question is answered while another check is still running, what happens to its check?
  - Options: a) it waits and runs after the other, each with its own time limit; b) it is skipped, and the question is not checked
  - Default: a
  - If wrong: waiting checks pile up in a busy moment and cost model calls that could have been skipped
- U9: When the number of days is set to 0 while cases are already kept, what happens to them?
  - Options: a) they are deleted when a program starts, and no issue or message is made from them; b) they stay until deleted with `homespeaker unanswered`, and no issue or message is made from them
  - Default: a
  - If wrong: cases the owner still wanted to look at are lost
- U11: Which questions have the INFO line "answered or not"?
  - Options: a) only those with a known result (by rule or a finished check); a failed check has its warning alone; b) every question; one whose check failed or was dropped, or that is pending, says so with a word from a closed list
  - Default: b
  - If wrong: the log holds lines for questions without a result that nobody needed
- U12: When an issue is opened only on a later day because GitHub was unreachable, and there are no new cases that day, is the owner sent its link?
  - Options: a) no, the link goes with the next message that new cases cause; b) yes, a message with the link alone
  - Default: a
  - If wrong: the owner learns of the issue days later
- U19: Should the check of a Telegram question be given the chat's previous question and answer, which the bot does not keep today?
  - Options: a) no, Telegram questions are checked without an earlier exchange; b) yes, the bot keeps the last exchange of each chat in memory for the check only
  - Default: a
  - If wrong: a misunderstood follow-up on Telegram is judged without the question it followed

## Route

- Deliver: code
- Route: discovery

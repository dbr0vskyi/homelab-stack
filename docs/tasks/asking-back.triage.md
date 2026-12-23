# Triage: asking-back

## Task

Given in the run's prompt: the check of an answer is to know when asking back is right, and that a spoken question may be misheard. It builds on the change fair-answer-check (`docs/tasks/fair-answer-check.task.md`). The task asks to leave `src/homespeaker/brain/client.py`, `brain/assistant.py`, `brain/limits.py` and `telegram/bot.py` as they are (other people change them), tests never touch the network, and tests, examples and documents use made-up questions only. No criterion of fair-answer-check changes, and no existing expected verdict in `evals/case-checks.yaml` changes.

## Acceptance criteria

1. When the assistant asks back because the question leaves open what is meant, such as which of several stops, that counts as answered: it is the useful next step. It is still a case when it asks back about something the person had said clearly, or asks back because it lacks the ability. The check's instructions say so.
2. The check is told whether the question was spoken or written. For a spoken one its instructions say that words may be misheard: when the question sounds odd as it stands and a similar-sounding everyday request to a home assistant makes more sense, an answer that takes the odd words literally is not answered, `misunderstood`, with the ability of the likely request. A question that makes sense as it stands is judged as it stands. A late result of a spoken question is told as spoken too.
3. evals/case-checks.yaml gets at least 6 more made-up cases for asking back and spoken answers: asking which stop is meant by "the station" (answered), asking back although the stop was named clearly (not answered), three news headlines as a spoken answer handed over by the smart agent, with and without its tool results (answered), and a question about the weather in a city that was misheard as one about life in that city (not answered, `weather`, or `other` if the words alone do not show it).
4. evals/case-checks.yaml gets at least 4 more made-up cases for misheard questions, half of them questions that name a place, are a bit unusual, but make sense and were answered well (answered), so that the rule causes no new false alarms. A check case can say whether its question was spoken or written, and each existing case gets the one that fits it.
5. The operator measures the whole set with the real model, 3 times: no answered question is wrongly found, and no refusal is missed.
6. No question, answer or tool result reaches the journal or a log line above DEBUG, and nothing the person gets changes or waits.

## Intent

- Goal: the kept cases show real needs. A sensible question back is not counted as a failure, a misheard spoken question answered literally is not counted as a success, and neither rule makes new false alarms
- In scope: the check's instructions on asking back and on misheard spoken questions; telling the check whether a question was spoken or written, late results included; a way for a check case to say the same; the new and the marked existing check cases
- Out of scope: changing how the text agent or the smart agent asks back or deals with misheard words; better speech-to-text; new causes or abilities; the files the task says to leave as they are; checking again questions that were already checked; showing the person anything about the check
- Assumptions:
  - A1: a question is spoken exactly when its way in is `speaker`, and written when it is `Telegram`, so no program has to pass anything new (a voice message of the bot is no question, CASE-B5). If wrong: the programs that ask have to carry the mark, `telegram/bot.py` among them, which the task leaves to others
  - A2: "no criterion of it changes" means the seven criteria in `docs/tasks/fair-answer-check.task.md`; the behaviours and criteria of the specs may be reworded to add the new rules. If wrong: the new rules have to be new behaviours beside CASE-B8 and CASE-B7 with their criteria left word for word
  - A3: whether a question leaves open what is meant is judged from the words as the assistant heard them and the earlier exchange, so asking which thing is meant after a name that was heard garbled counts as answered. If wrong: the asking-back rule needs an exception for misheard words and its cases another verdict
  - A4: the cases of criterion 4 are others than those of criterion 3, so the set grows by at least 10. If wrong: a few more cases were written than asked
  - A5: criterion 5 is measured by the operator after the code is delivered and no test proves it. If wrong: the run cannot finish without a Claude API key

## Existing documents

- `docs/specs/case-check.spec.md`: what a check is given (CASE-B7, CHK-B1 to CHK-B5, CASE-B30) and what the model is told (CASE-B8, CHK-B6, CASE-B36, CASE-B37). Says nothing about asking back, or about whether a question was spoken
- `docs/specs/question-cases.spec.md`: ways in `speaker` and `Telegram`, the closed lists of causes and abilities (CASE-B11, B12), late results with their way in (CASE-B20, B28, B29), no waiting (CASE-B14, B31), words out of the log (CASE-B24)
- `docs/specs/case-check-evaluation.spec.md`: the made-up check cases and their kinds (CEV-B1, B2, B6), how the command checks each (CEV-B3) and its report (CEV-B4)
- `docs/specs/question-journal.spec.md`: a journal entry holds no words (JRN-B1)
- `docs/specs/tram-departures-tool.spec.md`: the agent is told to ask which stop is meant for a name that fits several (AGT-B31); about the agent, not the check
- `evals/README.md`: the fields of a check case
- `docs/tasks/fair-answer-check.task.md`: the criteria of the change this one builds on

## Uncertainties

- U1 names: what is the mark of spoken or written called, in what the model gets and in a check case, and what does a case without it mean? Detail, a field name and its default. Route: plan
- U2 data: which cause and which missing ability does a needless question back get, such as one about a stop that was named clearly? Detail, within the closed lists; it sets the expected ability of one check case. Route: plan
- U3 data: the weather question misheard as one about life in a city takes `weather` or `other`, and a check case holds one ability: which words does the case use, and so which is expected? Detail, the choice of one check case. Route: plan
- U4 scope: is the text about misheard words sent only with a spoken question, or always in the instructions and tied to the mark? Detail, either way only a spoken question is judged by it. Route: plan

## Gaps

- G1 spec update: asking back is answered when the question leaves open what is meant, and not answered when it was said clearly or the ability is lacking. The owner is `docs/specs/case-check.spec.md`, whose CASE-B8 lists what alone leaves a question unanswered and names no question back. Searched `docs/specs/` and `src/homespeaker/unanswered/` for "ask back", "asks back", "asking back", "clarif": nothing. Findable
- G2 spec update: a check is told whether the question was spoken or written, a late result of a spoken one included. The owner is `docs/specs/case-check.spec.md` (CASE-B7 does not give it); the way in that a late result brings is CASE-B20 of `docs/specs/question-cases.spec.md`. Searched `case-check.spec.md` for "spoken": only spoken exchanges, handed-over questions and spoken words. Findable
- G3 spec gap: a spoken question may be misheard, so a literal answer to odd words is `misunderstood` with the ability of the likely request, and a question that makes sense is judged as it stands. The owner is `docs/specs/case-check.spec.md`. Searched `docs/specs/` for "misheard": only check case kinds (CEV-B2) and a line that may be misheard (`tram-departures-tool.spec.md`). Findable
- G4 existing behaviour: the check's instructions already say to use tool results to see a misheard name, and that a cut-off result, or a search result that does not show what the answer says, contradicts nothing (`src/homespeaker/unanswered/instructions.md`, lines 29-33). The owner is `docs/specs/case-check.spec.md`, which states neither. Searched it for "misheard", "cut off", "titles": nothing. Findable
- G5 spec update: a check case says whether its question was spoken or written, and the command checks it so. The owner is `docs/specs/case-check-evaluation.spec.md` (CEV-B3 lists what a case brings, without it). Searched it for "spoken", "written": nothing about a case's question. Findable
- G6 spec update: the check cases hold questions back, spoken answers and unusual questions that make sense. The owner is `docs/specs/case-check-evaluation.spec.md` (CEV-B2 names misheard questions but none of these). Searched it for "ask", "spoken": nothing on these. Findable
- G7 spec update: no question or answer reaches the journal. `docs/specs/question-journal.spec.md` states it. Covered by JRN-B1 and JRN-AC1
- G8 spec update: no word of a question, answer or tool result is in a log line above DEBUG. `docs/specs/question-cases.spec.md` states it. Covered by CASE-B24 and CASE-AC21
- G9 spec update: a check delays no answer. `docs/specs/question-cases.spec.md` states it. Covered by CASE-B14 and CASE-AC13
- G10 spec update: noting a late result changes and delays nothing the person is sent. `docs/specs/question-cases.spec.md` states it. Covered by CASE-B31 and CASE-AC27

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery

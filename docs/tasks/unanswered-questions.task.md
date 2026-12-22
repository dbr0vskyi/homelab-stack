# Unanswered questions: notice them, sort them, turn them into issues

When the agent cannot help somebody at home, nobody finds out. The journal counts technical failures, but an answer such as "I can't check the weather" counts as a success. This task makes the home notice each question that was not answered, sort it by what was missing, and open a GitHub issue for it, so that the agent's next abilities are chosen from real needs.

A case is one question that got no useful answer: the turn failed or ran out of time, the agent said that it could not help or could not finish, it lacked a tool or data, or it misunderstood. A question that was answered with "no" or "there are none" is not a case.

Three programs answer questions: the voice gateway, the Telegram bot, and the smart agent (`homespeaker brain`) for work that nobody waits for any more. Each question already leads to exactly one `Journal.record` call in one of them. The case is noted at that same place, so no question is noted twice. The code that notes, checks and stores is a module of its own, `src/homespeaker/unanswered/`, and the change in `gateway/turn.py` (`Turn.settle`) and `telegram/bot.py` (`Chat.answer`) is one call each. The smart agent is not on `main` yet: this task gives the module a function that `brain/service.py` can call for a late result, with the way in and the failure, tests it without the smart agent, and changes nothing in `brain/`. The rules of the journal are in `docs/specs/question-journal.spec.md`, those of the owner's messages in `docs/specs/owner-alerts.spec.md`.

How a case is found, as a proposal:

- A turn with a failure, or with the fixed sentence for an unfinished answer, is a case by rule, without a model.
- Every other question is checked after its answer was given: one call to the light model (`SPEAKER_LLM_MODEL`) with the question, the answer, the exchange before it, and the name and result of each tool that was used. It returns a structured verdict: answered or not, the cause, the ability that was missing, and one sentence of explanation.
- The tool results matter: in the first day's use, a misheard question got the sure answer that a line does not run from a stop. The words alone looked like an answer. Seven of the 34 questions whose words were kept got no useful answer, all of them about trams, and the normal log showed none of the seven.
- Causes and abilities are closed lists in the code. Abilities are, for example, weather, timers, music, news, calendar, shopping list, control of devices, directions, reading voice messages or photos, facts from the web, memory about people, trams (stop not found, line not served), and `other`.

The repository is public, and a question can hold anything. So an issue is never written by a model: code builds its title and text from the closed lists only, with no words of a question, an answer or an explanation, no time and no count. `other` never becomes an issue; the owner is told about it in the private chat instead.

The real questions stay on the home server, in the data folder, so that they can be looked at while an ability is being built.

The check in the voice gateway runs apart from `Turn.settle`, which the service waits for when it closes: a task of its own with a time limit, one at a time, not on the event loop's thread, and dropped at shutdown. A turn that was interrupted, or in which no words were heard, is not a case by rule. A question that was handed to the smart agent and is still pending is noted by the smart agent, not by the gateway.

Out of scope: building the missing abilities, changing the golden cases, and any change to what the agents answer.

Tests never touch the network. Tests, examples and documents use made-up questions only.

Acceptance criteria:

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

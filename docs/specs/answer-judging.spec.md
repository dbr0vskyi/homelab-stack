# Answer judging

## Purpose

Answer judging has the model judge (`model-judge.spec.md`) score real answers in the background, so that the owner sees how good they are. A *real answer* is one that the bot or the gateway sent a person as the answer to a question or as the result of a background task: none of `homespeaker ask`, `think`, `voice-check` or `eval`, no failed or pending reply, and no reminder, alert, greeting or notice. An answer has a *bad sign* when it has a thumbs-down (MARK-B14), a finding with the verdict `bad` (FIND-B1) or a case of its question (`question-cases.spec.md`) other than one that only says that Telegram did not take it (CASE-B3). Why an answer was chosen for judging is its `chosen_for`: `random`, `bad_sign` or `rejudged`. The *rejudging command* judges answers of a chosen time from the traces that Phoenix holds; a trace does not say whether its answer arrived, so the command counts a traced answer as sent. A trace is *whole* unless its question was handed to the brain and it holds no run of the brain; the text of a trace that is not whole may be the answer or a pending reply (HAND-B14), and the trace does not say which. The *waiting folder* is where, in the data folder, answers wait for the brain to judge them. A day and a month are those of `SPEAKER_TIMEZONE`.

## Depends on

- `model-judge.spec.md`: the qualities, the calls, what a call holds and what a command says of its calls and their cost
- `marked-answers.spec.md`: what a kept answer holds of a question, its mark and how its file is written
- `answer-findings.spec.md`: a finding and its verdict
- `question-cases.spec.md`: a case and when a question is answered
- `question-journal.spec.md`: the held prices
- `trace-store.spec.md`: the traces that Phoenix holds and how long
- `voice-hand-over.spec.md`: a question handed to the brain
- `agent-traces.spec.md`: how the run of a handed-over question joins the turn's trace
- `settings.spec.md`: the data folder, `SPEAKER_CASE_DAYS`, `SPEAKER_JUDGE_MODEL` and `SPEAKER_TIMEZONE`
- Outside: the Claude API, which answers the judge's calls
- Outside: Phoenix, which holds the traces
- Outside: the system clock

## Does not own

- The qualities, the judge's prompts and what a call that fails gives: `model-judge.spec.md`
- What is recorded of a verdict, a mark and a finding, on the traces and in the history: `feedback-recording.spec.md`
- The journal's entry of a judge call: `question-journal.spec.md`
- That no word of a judged answer is in a log line above DEBUG, an issue or the daily message: `brain-privacy.spec.md`
- How long a kept answer stays: `marked-answers.spec.md`

## Behaviours

### AJUD-B1 Only an answer that was sent is judged

WHEN an answer is chosen for judging THE brain SHALL ask the judge about it only after it was sent to the person: Telegram took it or a button under it was pressed, or the speaker got its audio to the end or up to a wake word.

- GIVEN a chosen spoken answer that is being played WHEN the brain runs THEN no judge call is made about it
- GIVEN a chosen answer that Telegram has not taken WHEN the brain runs THEN no judge call is made about it

### AJUD-B2 Only real answers are judged

WHEN an answer is not a real answer THE program SHALL ask the judge nothing about it.

- GIVEN a question that failed WHEN the person has its reply THEN nothing of it is judged
- GIVEN a reminder, an alert or a greeting WHEN it is sent THEN nothing of it is judged
- GIVEN an answer of `homespeaker ask` WHEN it is printed THEN nothing of it is judged

### AJUD-B3 Judging holds nothing up

WHEN the brain is judging an answer THE programs SHALL answer questions, take spoken turns and handle button presses without waiting for the judge.

- GIVEN a judge call that takes 2 minutes WHEN a question is sent, a spoken turn is taken and a button is pressed meanwhile THEN each is handled before the call ends

### AJUD-B4 A stop waits for no judge

WHEN the brain is stopped while a judge call is under way THE brain SHALL end without waiting for its reply.

- GIVEN a call that has had no reply WHEN the brain gets SIGTERM THEN it ends before the reply arrives

### AJUD-B5 One answer in ten is chosen at random

WHEN the bot or the gateway sends a real answer while `SPEAKER_CASE_DAYS` (CFG-B14) is above 0 THE program SHALL choose it at random for judging with a chance of 1 in 10, whatever signs it has, with `chosen_for` `random`.

- GIVEN an answer that chance does not pick and that has no bad sign WHEN it is sent THEN it is not judged
- GIVEN an answer chosen at random and judged WHEN its thumbs-down is pressed later THEN its `chosen_for` stays `random`

### AJUD-B6 A thumbs-down or a bad finding chooses an answer

WHEN a real answer that is neither judged nor waiting to be judged gets a thumbs-down (MARK-B14) or a finding with the verdict `bad` (FIND-B1) while `SPEAKER_CASE_DAYS` is above 0 THE brain SHALL choose it for judging with `chosen_for` `bad_sign`.

- GIVEN an answer that was not picked WHEN its thumbs-down is pressed a day later THEN it is judged, with `bad_sign`
- GIVEN an answer that was not picked WHEN the reading of its conversation finds it `bad` THEN it is judged, with `bad_sign`
- GIVEN an answer that was not picked and is marked good, with no other sign, WHEN the brain runs THEN it is not judged

### AJUD-B7 A case chooses the answer of its question

WHEN the question of a real answer that is neither judged nor waiting to be judged is a case while `SPEAKER_CASE_DAYS` is above 0 THE brain SHALL choose that answer for judging with `chosen_for` `bad_sign`, unless the case only says that Telegram did not take it.

- GIVEN a late answer that the brain notes as not answering its question WHEN its check ends THEN the answer is judged, with `bad_sign`
- GIVEN the sentence that the agent could not finish, sent as an answer (CASE-B2) WHEN its case is kept THEN it is judged
- GIVEN an answer that Telegram did not take (CASE-B3) WHEN its case is kept THEN nothing of it is judged

### AJUD-B8 The brain judges an answer once

WHEN the brain has judged an answer THE brain SHALL make no further judge call about it, whatever signs reach it later and whichever judge is then set.

- GIVEN an answer chosen at random and judged WHEN its thumbs-down is pressed THEN no call is made about it
- GIVEN a judged answer WHEN `SPEAKER_JUDGE_MODEL` names another model and the brain starts THEN no call is made about it

### AJUD-B9 A left-out answer is not held over

WHEN a limit leaves a chosen answer out THE brain SHALL not hold it over to be judged on a later day or month.

- GIVEN an answer that the day's limit left out and that gets no further sign WHEN the next day begins THEN it is not judged
- GIVEN an answer picked at random that the day's limit left out WHEN its thumbs-down is pressed the next day THEN it is judged, with `bad_sign`

### AJUD-B10 A verdict is asked for once

WHEN a judge model and prompt version have given a verdict on a quality of an answer THE program SHALL ask them for no further verdict on it, also after a restart.

- GIVEN an answer judged by the present model and prompts WHEN the brain is restarted THEN no call is made about it
- GIVEN that answer WHEN the rejudging command chooses it THEN no call is made about it

### AJUD-B11 Judging that was cut short is finished

WHEN the brain starts after a stop, a crash or a power cut ended its judging of an answer THE brain SHALL ask the judge about each quality of that answer for which it has no result, within the limits.

- GIVEN a power cut after one of three qualities had its result WHEN the brain starts THEN the other two are asked and the first is not

### AJUD-B12 What was there before judging began is left out

WHEN the brain starts to judge on a data folder for the first time THE brain SHALL choose no answer for a mark or a finding that the folder holds by then.

- GIVEN a kept thumbs-down from before the brain first judged WHEN the brain starts THEN that answer is not judged
- GIVEN an answer kept before that start WHEN its thumbs-down is pressed afterwards THEN it is judged

### AJUD-B13 A chosen answer waits for the brain

WHEN an answer that the bot or the gateway sent is chosen at random, or its question is a case, while `SPEAKER_CASE_DAYS` is above 0 THE program that sent it SHALL leave in the waiting folder what a kept answer holds of it (MARK-B6 to MARK-B13, MARK-B44 to MARK-B46).

- GIVEN a spoken answer picked by chance WHEN its audio has been sent THEN the waiting folder holds its question, answer and tool calls
- GIVEN a written answer whose question is found not answered WHEN its case is kept THEN the waiting folder holds it
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN an answer is sent THEN nothing of it is left there

### AJUD-B14 A waiting file is written as a kept answer's is

WHEN the bot or the gateway leaves an answer in the waiting folder THE program SHALL write its file as the file of a kept answer is written (MARK-B2 to MARK-B4).

- GIVEN a waiting answer WHEN the permissions of its file are read THEN only its user may read or write it
- GIVEN an answer that quotes the value of `ANTHROPIC_API_KEY` WHEN it is left there THEN `**********` stands where the key was

### AJUD-B15 A finished answer leaves the waiting folder

WHEN the brain has judged a waiting answer, or left it out, THE brain SHALL delete it from the waiting folder.

- GIVEN a waiting answer WHEN its last quality has its result THEN it is gone from the folder
- GIVEN a waiting answer that the day's limit leaves out WHEN it is left out THEN it is gone from the folder

### AJUD-B16 Nothing waits longer than 48 hours

WHEN a file has been in the waiting folder for 48 hours THE programs SHALL delete it within the 24 hours that follow, as long as the brain, the bot or the gateway runs.

- GIVEN a stopped brain and a file that has waited 48 hours WHEN only the gateway runs THEN the file is gone within a day
- GIVEN a file that has waited 47 hours WHEN the bot runs THEN it is kept

### AJUD-B17 A start with keeping off empties the waiting folder

WHEN the brain starts while `SPEAKER_CASE_DAYS` is 0 THE brain SHALL delete every file of the waiting folder.

- GIVEN two waiting answers and `SPEAKER_CASE_DAYS=0` WHEN the brain starts THEN the folder is empty

### AJUD-B18 With keeping off no real answer is judged

WHEN `SPEAKER_CASE_DAYS` is 0 THE program SHALL judge no real answer.

- GIVEN `SPEAKER_CASE_DAYS=0` and a kept answer with a thumbs-down WHEN the brain starts THEN no judge call is made
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN the rejudging command runs THEN it makes no judge call

### AJUD-B19 The judge gets what a kept answer holds

WHEN the brain asks the judge about a real answer THE brain SHALL give it the question, the earlier exchanges that a kept answer holds (MARK-B7), when it was asked (MARK-B6), whether it was spoken, the answer and its tool calls, as JUDGE-B4 and JUDGE-B5 give them, and no notes (JUDGE-B6).

- GIVEN a written follow-up question WHEN its answer is judged THEN the calls hold the one earlier exchange that its kept answer holds
- GIVEN an answer whose tool calls are not all known (MARK-B10) WHEN `grounded` is asked THEN the tool calls are given as not known

### AJUD-B20 The judge is not told how the person reacted

WHEN the judge is asked about a real answer THE program SHALL give it nothing of the answer's mark, finding or case, nor its `chosen_for`.

- GIVEN an answer with a thumbs-down, a reason and a `bad` finding WHEN it is judged THEN no call holds any of them

### AJUD-B21 What was read aloud is judged

WHEN a real answer that was read aloud is judged THE brain SHALL give the judge, as spoken and in place of the answer, the words read aloud (MARK-B8, MARK-B44), or the whole answer where no sentence of it was sent whole.

- GIVEN an answer that a wake word cut short in its second sentence WHEN it is judged THEN the calls hold the first sentence as the answer, as spoken
- GIVEN an answer that a wake word cut short in its first sentence WHEN it is judged THEN the calls hold the whole answer, as spoken
- GIVEN the late answer to a spoken question, of which nothing was read aloud, WHEN it is judged THEN the calls hold its whole text, as written

### AJUD-B22 A shortened tool result is not known

WHEN a tool call of a judged answer holds a shortened result (MARK-B11) THE brain SHALL give that result to the judge as not known.

- GIVEN a kept call with `result_cut` true WHEN `grounded` is asked THEN the call's result is marked as not known
- GIVEN a kept call with a whole result WHEN `grounded` is asked THEN the result is given

### AJUD-B23 Ten answers a day

WHEN the brain has judged 10 answers on a day THE brain SHALL judge no further answer on that day.

- GIVEN 9 answers that the brain judged today WHEN two more are chosen THEN one of them is judged and the other is not
- GIVEN 30 answers that the rejudging command judged today WHEN the brain chooses one THEN it is judged
- GIVEN 10 answers that the brain judged today WHEN the rejudging command is confirmed THEN it judges its answers

### AJUD-B24 7.50 dollars a month

WHEN the judge's calls about real answers in a calendar month have cost 7.50 US dollars or more at the held prices (JRN-B9) THE programs SHALL judge no further answer until the next month.

- GIVEN calls of this month that cost 7.40 dollars WHEN an answer is chosen THEN it is judged
- GIVEN calls of the rejudging command this month that cost 7.50 dollars WHEN an answer is chosen THEN it is not judged

### AJUD-B25 The limits hold across restarts

WHEN the brain starts THE brain SHALL count towards both limits what was judged before the start on that day and in that month.

- GIVEN 10 answers judged this morning WHEN the brain is restarted and another is chosen THEN it is not judged

### AJUD-B26 What a limit leaves out is counted

WHEN a limit leaves a chosen answer out THE brain SHALL write a log line at INFO that names the limit and how many answers that limit has left out on that day or in that month.

- GIVEN one answer left out today and a restart WHEN the day's limit leaves out another THEN its line says 2

### AJUD-B27 A model without a price judges nothing

WHEN `SPEAKER_JUDGE_MODEL` names a model with no held price (JRN-B10) THE programs SHALL judge no real answer.

- GIVEN such a model WHEN an answer is chosen THEN no judge call is made
- GIVEN such a model WHEN the rejudging command runs THEN it makes no judge call

### AJUD-B28 A model without a price is warned about

WHEN the brain starts, with `SPEAKER_CASE_DAYS` above 0, while `SPEAKER_JUDGE_MODEL` names a model with no held price THE brain SHALL log one warning that names the model.

- GIVEN such a model WHEN the brain starts and two answers are chosen THEN one warning names the model

### AJUD-B29 A verdict changes nothing

WHEN the judge has given a verdict on a real answer THE program SHALL do nothing with it but record it.

- GIVEN a `fail` about `helpful` WHEN it is recorded THEN no message is sent, the answer's mark and finding are unchanged and no case is kept

### AJUD-B30 The rejudging command chooses what Phoenix holds

WHEN the rejudging command is run for a chosen time THE command SHALL choose for judging every real answer of that time whose trace Phoenix holds, whether it was chosen before or not, save as AJUD-B42 says.

- GIVEN an answer of that time that chance did not pick and that has no bad sign WHEN the command runs THEN it is chosen
- GIVEN traces of `homespeaker ask` and of a failed question in that time WHEN the command runs THEN neither is chosen
- GIVEN an answer whose trace was deleted by its age (TRC-B16) WHEN the command runs THEN it is not chosen

### AJUD-B31 The rejudging command says what it will cost

WHEN the rejudging command has found the answers that it would judge THE command SHALL print, before its first judge call, how many they are and the most that judging them can cost in US dollars.

- GIVEN 12 answers to be judged WHEN the command starts THEN it says that they are 12 and what they cost at most, and no call has been made

### AJUD-B32 The rejudging command asks before it spends

WHEN the rejudging command is not given a confirmation to go on THE command SHALL make no judge call.

- GIVEN the command's question answered with no WHEN it ends THEN no judge call was made
- GIVEN no one who can answer WHEN the command asks THEN no judge call is made

### AJUD-B33 The rejudging command keeps why an answer was chosen

WHEN the rejudging command judges an answer THE command SHALL give its verdicts the `chosen_for` that the answer was judged with before, or `rejudged` where it never was.

- GIVEN an answer judged before as `random` WHEN the command judges it THEN its new verdicts say `random`
- GIVEN an answer with a thumbs-down that was never judged WHEN the command judges it THEN its verdicts say `rejudged`

### AJUD-B34 The rejudging command says when the month's limit stops it

WHEN the month's limit keeps the rejudging command from judging an answer THE command SHALL say that the limit is reached.

- GIVEN calls of this month that cost 7.40 dollars WHEN a run of the command for many answers reaches 7.50 THEN it judges no further one and says so

### AJUD-B35 The rejudging command judges what the trace holds

WHEN the rejudging command asks the judge about an answer THE command SHALL give it the question, the answer and the time of asking that the answer's trace holds, and the earlier exchanges as not known.

- GIVEN the trace of an answered message WHEN it is judged THEN each call holds the message, its answer and when it was asked
- GIVEN an answer whose assistant was given an earlier exchange WHEN it is judged from its trace THEN each call says that the earlier exchanges are not known

### AJUD-B38 A whole trace's tool calls are all of them

WHEN the rejudging command asks the judge about an answer whose trace is whole THE command SHALL give it the trace's tool calls as all that were made for the answer, none where the trace holds none.

- GIVEN a whole trace with two tool calls WHEN `grounded` is asked THEN the call holds both
- GIVEN the whole trace of a message of Telegram with no tool call WHEN `grounded` is asked THEN the call says that no tool was called

### AJUD-B42 A trace that is not whole leaves its answer out

WHEN the trace of an answer is not whole THE rejudging command SHALL leave that answer out.

- GIVEN a trace that holds the call of `ask_smart_agent` (HAND-B1), no run of the brain and a text in its root WHEN the command runs THEN that text is not judged
- GIVEN the same trace once the run has joined it (TRACE-B6) WHEN the command runs THEN the answer of the run is judged
- GIVEN three traces of which one is not whole WHEN the command says what it will cost (AJUD-B31) THEN it counts two answers

### AJUD-B40 A trace says spoken only where it can tell

WHEN the rejudging command cannot tell from an answer's trace whether the answer was read aloud THE command SHALL tell the judge that it is not known whether the answer is spoken.

- GIVEN the trace of a handed-over spoken question, whose answer may have gone out as text, WHEN it is judged THEN each call says that this is not known
- GIVEN the trace of a message of Telegram WHEN it is judged THEN each call says that the answer is written
- GIVEN the trace of a spoken turn that was not handed over WHEN it is judged THEN each call says that the answer is spoken

### AJUD-B41 Neither judging program loses a result of the other

WHEN the brain and the rejudging command both write down the judging of one answer THE programs SHALL keep every verdict, and the cost of every call, that either of them wrote down.

- GIVEN an answer whose judging the brain cannot finish, because the words that it needs are gone, and a verdict that the rejudging command writes for it after the brain has begun to look at it WHEN both have written THEN the month's cost counts the calls of that verdict and the answer is not judged again by the same judge model and prompts

### AJUD-B36 The setup guide says which answers reach the judge's model

WHEN the owner reads the setup guide THE guide SHALL say which real answers go to the judge's model, with the tool results and the words of guests that they hold.

- GIVEN the setup guide WHEN its part on judging is read THEN it says that answers chosen at random or for a bad sign, and those of the rejudging command, go to the model of `SPEAKER_JUDGE_MODEL`, tool results and guests' words included

### AJUD-B37 The setup guide says the limits of judging

WHEN the owner reads the setup guide THE guide SHALL say that the brain judges at most 10 answers a day and that judging stops for a calendar month once its calls cost 7.50 US dollars.

- GIVEN the setup guide WHEN its part on judging is read THEN it names both limits

## Acceptance criteria

- AJUD-AC1 (AJUD-B1, AJUD-B3, AJUD-B4): An answer is judged only after it was sent, no answer, spoken turn or button press waits for a judge call, and a stop of the brain does not wait for one
- AJUD-AC2 (AJUD-B5, AJUD-B6, AJUD-B7): Every answer with a bad sign is chosen while the limits allow it, and each other answer with a chance of 1 in 10, each with its `chosen_for`
- AJUD-AC3 (AJUD-B8, AJUD-B10, AJUD-B11): An answer is judged at most once by the same judge model and prompt versions, also after a restart, the brain judges none a second time, and a judging cut short is finished
- AJUD-AC4 (AJUD-B2): Failed questions, reminders, alerts, greetings and answers of terminal commands are not judged
- AJUD-AC5 (AJUD-B23, AJUD-B25, AJUD-B26): After 10 answers judged on a day no further one is judged until the next day, also after a restart, and what was left out is counted
- AJUD-AC6 (AJUD-B24, AJUD-B25): After judge calls of 7.50 US dollars in a calendar month no further answer is judged until the next month, also after a restart
- AJUD-AC7 (AJUD-B9): An answer that a limit left out is not judged on a later day or month for that choice
- AJUD-AC8 (AJUD-B19, AJUD-B20, AJUD-B22): The judge gets the question, the answer, the earlier exchanges that a kept answer holds, whether it was spoken and the tool calls, null where not all are known, a cut result as not known, and nothing of a thumb, a finding or a check
- AJUD-AC9 (AJUD-B21): The judge gets the words read aloud of an answer that was read aloud
- AJUD-AC10 (AJUD-B12): Marks and findings that the data folder held before the brain first judged are not judged
- AJUD-AC11 (AJUD-B13, AJUD-B14, AJUD-B15): A chosen answer waits in the waiting folder, in a file that only its user can read, until it is judged or left out
- AJUD-AC12 (AJUD-B16): A file of the waiting folder is gone within a day after its 48 hours, also while the brain does not run, as long as the bot or the gateway does
- AJUD-AC13 (AJUD-B17, AJUD-B18): With `SPEAKER_CASE_DAYS=0` no answer is chosen or judged, and a start of the brain deletes what waits
- AJUD-AC14 (AJUD-B27, AJUD-B28): A judge model with no held price judges nothing and is named in one warning
- AJUD-AC15 (AJUD-B29): A verdict changes no answer, mark, finding or case and sends no message
- AJUD-AC16 (AJUD-B30, AJUD-B31, AJUD-B32): The rejudging command judges the answers of the traces that Phoenix holds for a chosen time, after it said how many they are and what they cost at most and was confirmed
- AJUD-AC17 (AJUD-B33, AJUD-B35): The rejudging command judges also answers never judged, keeps the `chosen_for` of those judged before and gives the judge the question and answer that their trace holds, and no earlier exchange
- AJUD-AC18 (AJUD-B23, AJUD-B24, AJUD-B34): The calls of the rejudging command count towards the 7.50 dollars of the month, it judges nothing beyond them and says so, and its answers do not count towards the 10 a day
- AJUD-AC19 (AJUD-B36, AJUD-B37): The setup guide says which real answers go to the judge's model, tool results and guests' words included, and the limits
- AJUD-AC20 (AJUD-B38): The rejudging command gives the judge the tool calls of a whole trace as all that were made, none where it holds none
- AJUD-AC21 (AJUD-B40): The rejudging command says that an answer was spoken or written only where its trace shows which
- AJUD-AC22 (AJUD-B41): A write of the brain and one of the rejudging command that meet at one answer leave every verdict of both held, and the month's cost counts the calls of both
- AJUD-AC23 (AJUD-B30, AJUD-B42): The rejudging command leaves out, and does not count in what it says it will cost, an answer whose trace is of a handed-over question and holds no run of the brain, and judges the answer of the run once the run has joined the trace

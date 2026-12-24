# Answer findings

## Purpose

Answer findings are what the home keeps of the reading of a conversation: a hint that an answer was good or bad, for the owner to look through and delete. A finding is not a mark, since nobody has rated the answer. It is held in the kept answer that it is about, beside the mark where there is one, and an unmarked answer with a finding stays for 30 days from the reading. An unmarked answer is one that was never marked or whose mark was taken back. The command `homespeaker findings` lists, shows and deletes findings.

## Depends on

- `conversation-reading.spec.md`: the finding that a reading keeps
- `marked-answers.spec.md`: the kept answer, what it holds, how it is marked and the command `homespeaker marked`
- `settings.spec.md`: `SPEAKER_CASE_DAYS`

## Does not own

- When a conversation is read, what a finding says and which findings are dropped: `conversation-reading.spec.md`
- What a kept answer holds of a question, its mark and the command `homespeaker marked`: `marked-answers.spec.md`
- How long a kept answer without a finding stays: `marked-answers.spec.md`
- The buttons under an answer, and what a press of one does: `answer-buttons.spec.md`

## Behaviours

### FIND-B1 A finding is held in the kept answer

WHEN a reading keeps a finding about an answer (READ-B20) THE program SHALL hold in that answer's kept answer, as `finding`, the verdict, the kind of sign, the reasons, the sentence on the conversation and the time of the reading with its time zone.

- GIVEN a chat whose second question corrects the first answer WHEN its conversation is read THEN the kept answer of the first holds a `finding` with the verdict `bad` and the kind `corrected`
- GIVEN an answer that got no finding WHEN its conversation is read THEN its kept answer holds no `finding`

### FIND-B2 A spoken answer with a finding is kept

WHEN a reading keeps a finding about an answer given at the speaker THE gateway SHALL keep that answer, holding the finding, what a kept answer holds of a question (MARK-B6 to MARK-B13) and no chat.

- GIVEN a spoken answer that the person corrected WHEN its conversation is read THEN a kept answer holds its question, the answer, `way_in` `speaker` and the finding, and names no chat

### FIND-B3 A spoken answer without a finding is not kept

WHEN a reading keeps no finding about an answer given at the speaker THE gateway SHALL keep no kept answer of it.

- GIVEN a spoken conversation in which one answer of two got a finding WHEN it is read THEN only that answer is kept

### FIND-B4 A finding changes nothing of a mark

WHEN a finding is written into a marked answer THE program SHALL leave its verdict, reasons, signal and time of marking unchanged.

- GIVEN an answer marked good by a button WHEN a reading finds it `bad` THEN it is still marked good and holds the finding beside the mark

### FIND-B5 Marking changes nothing of a finding

WHEN an answer that holds a finding is marked, gets or loses a reason or has its mark taken back THE program SHALL leave the finding unchanged.

- GIVEN an answer with a `bad` finding WHEN its thumbs-up is pressed THEN it is marked good and the finding still says `bad`
- GIVEN that answer WHEN the mark is taken back THEN the finding is still there

### FIND-B6 An answer that is kept anew holds its finding still

WHEN an answer that holds a finding is kept anew under its id (MARK-B41) THE program SHALL keep the finding in it.

- GIVEN an answer with a finding whose message the bot tries once more WHEN it is kept anew THEN it holds the finding

### FIND-B7 A kept answer without a finding reads as such

WHEN the program reads a kept answer that holds no `finding` THE program SHALL take it, its mark included, as an answer without a finding.

- GIVEN a marked answer whose file holds no `finding` WHEN `homespeaker marked` lists the answers THEN it lists it

### FIND-B8 An unmarked answer with a finding stays 30 days

WHEN 30 days have passed since the reading of an unmarked answer's finding, and 24 hours since its mark was taken back where it was, THE program SHALL delete that answer within 24 hours while the gateway or the bot runs.

- GIVEN `SPEAKER_CASE_DAYS=2` and an unmarked answer whose finding was read 29 days ago WHEN the bot runs THEN the answer is kept
- GIVEN an unmarked answer whose finding was read 31 days ago WHEN the gateway runs without the bot THEN it is gone within a day
- GIVEN a marked answer whose finding was read 40 days ago WHEN both programs run THEN it is kept

### FIND-B9 The gateway deletes no answer without a finding

WHEN the gateway deletes kept answers THE gateway SHALL delete none that holds no finding.

- GIVEN `SPEAKER_CASE_DAYS=0` and an unmarked answer of a chat without a finding WHEN the gateway starts while the bot is stopped THEN the answer is kept

### FIND-B10 A start with keeping off deletes the unmarked findings

WHEN the gateway or the bot starts while `SPEAKER_CASE_DAYS` is 0 (CFG-B14) THE program SHALL delete every unmarked answer that holds a finding.

- GIVEN `SPEAKER_CASE_DAYS=0` and two answers with findings, one of them marked, WHEN the gateway starts THEN the unmarked one is deleted and the marked one is kept

### FIND-B11 A take-back with keeping off removes the mark only

WHEN the mark of an answer that holds a finding is taken back while `SPEAKER_CASE_DAYS` is 0 THE store SHALL remove the mark and keep the answer with its finding.

- GIVEN `SPEAKER_CASE_DAYS=0` and a marked answer with a finding WHEN its mark is taken back THEN `homespeaker findings` lists it and `homespeaker marked` does not

### FIND-B12 The command lists the answers with a finding

WHEN `homespeaker findings` runs THE command SHALL print each answer that holds a finding, with its `id`, `asked_at`, `way_in` and the finding's verdict and kind of sign, and no word of its question, answer, earlier exchanges or the sentence on the conversation.

- GIVEN two answers with findings, one of them marked, WHEN the command runs THEN it lists both
- GIVEN a marked answer without a finding WHEN the command runs THEN it does not list it

### FIND-B13 The command shows one answer with its finding

WHEN `homespeaker findings show` is given the id of an answer that holds a finding THE command SHALL print that answer's `id`, its details, its finding and, where it is marked, its mark in full.

- GIVEN an answer with a finding WHEN the command shows it THEN it prints the question, the answer, the earlier exchanges, the tool calls and the finding with its sentence

### FIND-B14 Deleting the finding of an unmarked answer deletes it

WHEN `homespeaker findings delete` is given the id of an unmarked answer that holds a finding THE command SHALL delete that answer only.

- GIVEN two unmarked answers with findings WHEN one is deleted by its id THEN nothing of it is kept and the other is listed

### FIND-B15 Deleting the finding of a marked answer keeps the mark

WHEN `homespeaker findings delete` is given the id of a marked answer that holds a finding THE command SHALL remove the finding and keep the answer with its mark.

- GIVEN a marked answer with a finding WHEN its finding is deleted THEN `homespeaker marked` lists it and `homespeaker findings` does not

### FIND-B16 All findings are deleted at once

WHEN `homespeaker findings delete --all` runs THE command SHALL delete the finding of every answer that holds one, each as the deletion by its id does.

- GIVEN a marked and an unmarked answer with findings WHEN the command runs THEN the unmarked answer is gone and the marked one holds its mark and no finding

### FIND-B17 Deleting a marked answer keeps its finding

WHEN `homespeaker marked delete`, with an id or with `--all`, reaches a marked answer that holds a finding THE command SHALL remove its mark and keep the answer with its finding.

- GIVEN a marked answer with a finding WHEN `homespeaker marked delete --all` runs THEN `homespeaker marked` lists nothing and `homespeaker findings` lists that answer

### FIND-B18 An id without a finding is an error

WHEN `homespeaker findings show` or `homespeaker findings delete` is given an id that no answer with a finding has THE command SHALL print a message and exit with a code other than 0.

- GIVEN a marked answer without a finding WHEN `homespeaker findings show` is given its id THEN the command says that there is none and exits with a code other than 0

### FIND-B19 The marked command prints no finding

WHEN `homespeaker marked`, in any of its forms, prints an answer that holds a finding THE command SHALL print nothing of the finding.

- GIVEN a marked answer with a finding WHEN `homespeaker marked show --all --json` runs THEN its object holds no `finding`

## Acceptance criteria

- FIND-AC1 (FIND-B1, FIND-B4): A finding is held in the kept answer that it is about, as `finding` with its verdict, kind of sign, reasons, the sentence on the conversation and the time of the reading, and changes nothing of a mark
- FIND-AC2 (FIND-B5, FIND-B6): Marking an answer, changing its reasons, taking its mark back and keeping it anew leave its finding unchanged
- FIND-AC3 (FIND-B2, FIND-B3): An answer of the speaker is kept only when it got a finding, with what a kept answer holds of a question and no chat
- FIND-AC4 (FIND-B7): A kept answer whose file holds no `finding` is read, its mark included, as an answer without a finding
- FIND-AC5 (FIND-B8, FIND-B9): An unmarked answer with a finding is deleted within a day after 30 days from the reading, by the bot or the gateway, whichever runs, and the gateway deletes no answer without a finding
- FIND-AC6 (FIND-B10, FIND-B11): With `SPEAKER_CASE_DAYS=0` a start of the bot or the gateway deletes the unmarked answers with a finding, and a take-back removes the mark only
- FIND-AC7 (FIND-B12, FIND-B13, FIND-B18): `homespeaker findings` lists the answers with a finding with id, time, way in, verdict and kind of sign and no words, shows one in full and says when an id has none
- FIND-AC8 (FIND-B14, FIND-B15, FIND-B16): `homespeaker findings delete` deletes one finding or all, an unmarked answer going with its finding and a marked one keeping its mark
- FIND-AC9 (FIND-B17, FIND-B19): `homespeaker marked` prints no finding, and its delete removes only the mark of an answer that holds a finding

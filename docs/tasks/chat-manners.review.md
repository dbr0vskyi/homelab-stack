# Review: chat-manners

## Findings

1. `src/homespeaker/brain/instructions.md:17` not blocking: "after the person's reply, however short, ask no further question" can pull against two other rules when that reply brings them up: offering to note what cannot be done (`chat_tasks_instructions.md:15`, which a model may word as a question) and asking which task to cancel (`chat_tasks_instructions.md:12`). The text does not say which rule wins.
2. `src/homespeaker/logs.py:190` not blocking: every DEBUG line of `anthropic` and `aiosqlite` loses its whole message and traceback, also lines that have nothing to do with a feature request, such as those of a retry. The service also no longer raises the `aiosqlite` logger to INFO, so at DEBUG its lines are now written, each as a "Not shown" line, where before none were.
3. `docs/specs/brain-privacy.spec.md:5` not blocking: the Purpose says the brain never writes or sends "the words of a feature request", which is more than the behaviours say. BPRV-B1 and BPRV-B2 cover the call's arguments in replies and traces and the log lines; the words are still kept in the data folder and sent to the model.
4. `docs/specs/prompts.spec.md:35` not blocking: `chat-tasks` is still described only as what a chat with background tasks adds. It now holds the feature request rules too, as its own `purpose` line says.
5. `docs/specs/brain-web-addresses.spec.md:24` not blocking: the code treats the note "A feature request was noted." as free of web text (`web_addresses.py:116`), but the spec does not clearly say so. Its examples know a note "that names no change" (line 27) and one that names a reminder or a task (line 35), and this note is neither.
6. `src/homespeaker/brain/service.py:388` not blocking: the wait for a feature request's write has no bound and comes after the run's deadline, so a write that stalls holds the reply, the chat's turn and one of the text slots for as long as the disk does.
7. `src/homespeaker/brain/feature_requests.py:65` not blocking: two calls in one model reply run at once, and each can read the kept requests before the other has written its own. For two calls of the same new ability the model can then be told "noted" twice, never "wished for before".
8. `tests/test_brain_feature_requests.py:452` not blocking: the test of a run cancelled during the write gives a faulty run a fixed 0.2 seconds to write its note too early. Under load such a run may not get that far, and the test would then pass although the wait is missing.

## Examined


1. `src/homespeaker/brain/instructions.md:16` a short first answer or two to four options and one question for something personal that is not known; line 17 forbids a further question after the reply. `tests/test_brain_manners.py` looks for both rules.
2. `src/homespeaker/brain/instructions.md:18` no personal question before a reminder, a lookup, a fact, a sum, the weather, a tram or clear long work; `background_instructions.md:7` tells the background task to ask none.
3. `src/homespeaker/brain/chat_tasks_instructions.md:16` the tool only after the person has agreed; line 15 asks for the offer, and `instructions.md:20` for the reason and the nearest help.
4. `src/homespeaker/brain/assistant.py:294` the tool is added only where the run has chat tasks and is not from the terminal; a voice question takes the other branch and a background task gets the shared tools alone. The ability list is the `Ability` enum (`feature_requests.py:38`).
5. `src/homespeaker/brain/feature_requests.py:65` `keep` runs in a thread with title, text, ability and `WayIn.TELEGRAM`; the tests read the kept request and answer another chat while the write is held.
6. `src/homespeaker/brain/feature_requests.py:27` one fixed sentence for each of the three states. `keep` returns `failed` for a disk error or a refused value, and the tests show the run going on to its answer.
7. `src/homespeaker/brain/recorder.py:266` a call's input and named arguments are emptied, and line 123 does the same for a refused call; `logs.py:190` blanks the DEBUG lines of `anthropic` and `aiosqlite`.
8. `src/homespeaker/brain/evaluation.py:129` each run's data folder is a temporary one, and line 272 hides the libraries' lines; `tests/test_brain_evaluation.py` checks that the tool is offered and that the settings' data folder is unchanged.
9. `src/homespeaker/brain/instructions.md:26` the rule for numbers, with the rule for tone on line 27; `background_instructions.md:21` holds the number rule and `background_instructions.md:22` the tone rule.
10. `src/homespeaker/brain/researcher_instructions.md:15` a quotation or a fact only from a search result or a page of this task, with its link.
11. `evals/scores/chat.json:4` the committed score's fingerprint of `chat-agent`. The change's file list has no row for this file, so the change brings no new score. By the ruling the criterion stays open until the real-model run made by hand.
12. `src/homespeaker/brain/service.py:388` an unfinished run waits for the write before it names its changes; `feature_requests.py:75` adds the fixed line without title or text, which the reply and the memory note then carry.

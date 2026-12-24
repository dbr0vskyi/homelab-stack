# Review: chat-manners

## Findings

1. `src/homespeaker/brain/instructions.md:17` not blocking: "after the person's reply, however short, ask no further question" is written without a limit, while `chat_tasks_instructions.md` still asks the same model to offer a feature request for what it cannot do (line 15) and to ask which task is meant before it cancels one (line 12). When the reply to the first question leads to either case, the two rules disagree. Saying that no further question about the same matter is asked would settle it.
2. `src/homespeaker/logs.py:190` not blocking: every DEBUG line of `anthropic` and `aiosqlite` in the brain and in its evaluation now loses its message and traceback, in runs with no feature request too, so the response status, headers and error details that these lines carried are gone. BPRV-B2 asks only that the words of a request stay out, and no behaviour says that these lines are blanked for every message.
3. `docs/specs/brain-privacy.spec.md:5` not blocking: the Purpose says the brain "never writes or sends" the words of a feature request, but it writes them into the data folder and the chat's memory and sends them in model requests. BPRV-B1 and BPRV-B2 limit this to replies, traces and log lines, and the Purpose could say the same.
4. `docs/specs/prompts.spec.md:35` not blocking: `chat-tasks` is still described as what a chat with background tasks adds, while the prompt now also holds the feature request rules and its `purpose` was changed to say so.
5. `docs/specs/brain-web-addresses.spec.md:24` not blocking: the code treats an unfinished note that holds only "A feature request was noted." as free of web text, but the scenarios of this spec speak of a note that "names no change" or that names a reminder or a task. Only the general words "fixed notes" cover the new line, so a reader can take it either way.

## Examined


1. `src/homespeaker/brain/instructions.md:16` the chat instructions ask for a short first answer or two to four options and one question for an unknown personal matter; line 17 forbids a second question after the reply; `tests/test_brain_manners.py:72` looks for both rules
2. `src/homespeaker/brain/instructions.md:18` reminders, lookups, facts, sums, weather, trams and clear long work get no personal question; `src/homespeaker/brain/background_instructions.md:7` still says to ask none
3. `src/homespeaker/brain/chat_tasks_instructions.md:15` the offer is asked for and line 16 allows the call only after agreement; `src/homespeaker/brain/instructions.md:20` asks for the reason and the nearest help
4. `src/homespeaker/brain/assistant.py:294` the tool is added only where the chat has tasks and the run is not the terminal's, so voice, background and `think` runs get none; `tests/test_brain_feature_requests.py:113` reads the closed list in the offered schema
5. `src/homespeaker/brain/feature_requests.py:65` `keep` runs in a thread with title, text, ability and `WayIn.TELEGRAM`; `tests/test_brain_feature_requests.py:148` and `:160` read the kept request and answer another chat while the write is held
6. `src/homespeaker/brain/feature_requests.py:27` one fixed sentence for each of the three states; `keep` returns `failed` for an `OSError` or an unknown ability without raising; `tests/test_brain_feature_requests.py:199` and `:221` cover noted, known, full disk, unlisted ability and a missing argument
7. `src/homespeaker/brain/recorder.py:266` the arguments of a run call are emptied, as line 123 does for a refused one; `src/homespeaker/logs.py:190` blanks the DEBUG lines of the two quoting libraries; `tests/test_brain_feature_requests.py:299` and `:340` check the reply, the spans and the log
8. `src/homespeaker/brain/evaluation.py:129` each run gets a temporary data folder, which the tool's settings use; `tests/test_brain_evaluation.py:754` compares the settings' data folder before and after and sees no trace and no web request
9. `src/homespeaker/brain/instructions.md:26` the rules for numbers and, on line 27, for tone; `src/homespeaker/brain/background_instructions.md:21` holds the same two rules
10. `src/homespeaker/brain/researcher_instructions.md:15` a quotation or a fact is reported only from a search result or a page of this task, with its link
11. `evals/scores/chat.json:4` the committed score is not changed by this change, so no new score exists yet; the person's ruling leaves this criterion open for the hand-made run, and `tests/test_brain_suites.py:128` is only a guard on the committed file
12. `src/homespeaker/brain/service.py:387` an ending run waits for the write before the reply and the note are built from its changes; `tests/test_brain_feature_requests.py:389` and `:430` cover failed, limit, stopped, cancelled and a cancel during the write

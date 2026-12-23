# Review: safe-addresses

## Findings

1. `src/homespeaker/brain/web_addresses.py:59` not blocking: technical wording with a dot, letters and a slash counts as a bare host with a path, so after web text `Node.js/Deno`, `ASP.NET/C#` or `4.x/5.x` is cut out of a research task and the researcher gets the question without it. This is what the ruled form of an address gives; it is noted as a consequence the operator may meet in real questions.
2. `src/homespeaker/brain/web_addresses.py:225` not blocking: when a task is kept to the person's hosts, neither its words nor the researcher's instructions say so, and the instructions still tell the researcher to read an address that a search result has given. The researcher can use up its page reads on sites that are then refused.
3. `src/homespeaker/brain/service.py:664` not blocking: a run whose client gave up is left to the caller, whose reply holds no model call, so the calls that run had already made are in no journal entry and the costs summed from the journal come out low. BREC-B33 asks for this.
4. `docs/specs/brain-web-addresses.spec.md:5` not blocking: the Purpose holds rules that decide results (what counts as an address, what a person's message is, when a task names a host) in one long paragraph, where no behaviour or scenario states them on their own.
5. `src/homespeaker/gateway/hand_over.py:81` not blocking: the gateway waits at most 12 seconds and the client gives up 15 seconds after that, which is later than the turn's 20 second deadline (`ANSWER_SECONDS`) in every case. The turn therefore cancels the question first: with a brain that accepts and never answers, a spoken question still ends with no journal entry and without the quick agent being asked, and the third scenario of JRN-B14 (a client that gave up before the turn ended) does not arise with the default times.

## Examined


1. `src/homespeaker/brain/web_addresses.py:220` without web text the words are returned unchanged with open page reading; `test_research_in_a_new_chat_is_open_and_keeps_its_words` shows it through the brain.
2. `src/homespeaker/brain/web_addresses.py:279` web text is judged from what the model is sent; the tests cover a report before and after the memory is opened anew, a second task of one message, a background result and a summary.
3. `src/homespeaker/brain/web_addresses.py:129` hosts are read only from the person's own messages; `test_a_host_that_the_person_wrote_stays_open` and `test_a_host_that_is_not_the_persons_is_refused` cover both sides.
4. `src/homespeaker/brain/web_addresses.py:223` addresses of other hosts are cut out of the task's words here, and the search sentence is added a few lines below when no host of the person's is named; `test_addresses_are_cut_out_and_the_task_is_told_to_search` checks the rest of the text stays.
5. `src/homespeaker/brain/web_addresses.py:288` a background task takes over whether the chat held web text and the person's hosts as they are when it is started; two tests of `test_brain_web_addresses.py` cover the started-after and started-before cases.
6. `src/homespeaker/brain/limits.py:433` every request that is not a research task's is sent with page reading that refuses user messages; the voice test reads the declaration of both requests of a paused question.
7. `tests/test_brain_web_addresses.py:892` the test shows only what the researcher may open and is told; whether the real models answer from official pages was not examined here and is left to the operator.
8. `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md:98` the risk names the protection and lists what stays open, a link that the person opens included.
9. `src/homespeaker/brain/client.py:70` the whole exchange is under a limit of the wait and the margin; `test_the_client_gives_up_on_a_service_that_hangs` covers no answer, a request not taken and a part of a line.
10. `tests/test_brain_client.py:244` a reply after the wait and within the margin is returned equal to the one sent.
11. `docs/specs/brain-client.spec.md:5` the Purpose says why no limit is set without a wait; `test_without_a_wait_the_client_waits_for_hours` covers `ask` and `ask_from_terminal`.
12. `src/homespeaker/brain/client.py:79` the client says it gave up only when its own limit expired; a caller's cancel takes the plain close, which the service test of a caller that goes before `pending` shows stops the run.
13. `src/homespeaker/brain/service.py:664` a run left to the caller is not journalled by the brain, one whose caller cancelled or went away is; the service tests cover a dead service, a late one and a cancelled caller.

## Earlier review

1. `src/homespeaker/brain/web_addresses.py:59` not blocking: the form "name with a dot, ending of letters, then `/`" also takes an ending of one letter, so after text of the web a version range such as `4.x/5.x` in a task is read as an address and cut out, and the researcher gets the task without the versions it was asked about. It follows the wording of the spec, but no web ending has one letter, so asking for two or more would keep such text
2. `src/homespeaker/brain/web_addresses.py:224` not blocking: when page reading is kept to the person's hosts, nothing tells the researcher so, while `researcher_instructions.md` lets it read any address that a search result gave. A read at another host is then refused and uses up one of the task's page reads (research note, F23), so a task that names a person's host only in passing can spend its reads on refusals
3. `docs/specs/brain-records.spec.md:73` not blocking: a run that the client gave up on may already have sent model requests, and their calls are now in no journal entry (before, the brain's entry held them once it noticed the closed connection), so the journal's cost totals are lower than what was billed. The spec asks for this; it is noted as a consequence for whoever reads the totals
4. `docs/specs/brain-web-addresses.spec.md:5` not blocking: the Purpose holds rules that no behaviour or criterion states (what counts as an address, which messages are the person's, when a task names a host), in one long paragraph where the spec rule asks for a short statement of what the capability is for

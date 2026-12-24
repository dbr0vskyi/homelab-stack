# Brain web addresses

## Purpose

A web page can tell a model what to do, and a model that obeys can write words of a conversation into an address of the page's owner, so that opening it hands them over. This capability settles which addresses the brain lets page reading open. An address is what begins with `http://`, `https://` or `www.`, in any case, or a name with a dot and an ending of letters, followed by `/` and a path. To refuse the addresses of user messages is to send page reading so that the Claude API opens none that stands only in a user message of the request; those that a search or an earlier read found stay open. The person's messages are the text messages that the conversation's memory holds, as the person wrote them, those that a summary stands for included; a background task's task text and a voice question are none. A host of the person's is the host of an address in one of them, for a background task in those of its chat (BTASK-B29). A research task is a task that a model hands to the researcher (BRAIN-B9); it names a host where its words hold that whole name, alone or in an address, in any case.

## Depends on

- `brain.spec.md`: the researcher and its task, and a voice question's earlier exchanges
- `brain-tasks.spec.md`: a background task's task text
- `brain-limits.spec.md`: the closing request
- Outside: the Claude API, with the web search and page reading that it runs

## Does not own

- What a research task is given besides what is said here: `brain.spec.md`
- What the researcher is told about reading pages and writing its report: `brain-research.spec.md`
- What a background task takes over from the chat that started it: `brain-tasks.spec.md`
- How many page reads a research task gets: `brain-limits.spec.md`

## Behaviours

### BADDR-B1 Without text of the web a task's addresses are open

WHEN a model hands the researcher (BRAIN-B9) a task after it was sent nothing but its instructions, a background task's task text (BTASK-B7), the person's messages, the brain's times and fixed notes, results of its tools other than the researcher, sent reminders, notices that a background task failed or was not finished, and what it wrote while it had been sent only these THE brain SHALL let the task's page reading open the addresses in the task's words, save as BTASK-B28 says.

- GIVEN a new conversation WHEN its first research task holds an address THEN the task's page reading may open it
- GIVEN a conversation that holds answers, a weather result, a sent reminder and the note of an unfinished message that names no change or only that a feature request was noted, none of it from the web, WHEN a research task holds an address THEN its page reading may open it
- GIVEN a model that writes two research tasks in one reply before it was sent any report WHEN they are researched THEN the page reading of both may open their addresses

### BADDR-B2 After text of the web the addresses of user messages are refused

WHEN a model hands the researcher a task after it was sent anything that BADDR-B1 does not list, which is text of the web, THE brain SHALL send the task's page reading refusing the addresses of user messages, save where BADDR-B3 applies.

- GIVEN a conversation whose memory holds a research report, also after a restart of the service, WHEN a research task holds an address THEN its page reading refuses it
- GIVEN a model that was sent a background task's result, a summary, an answer it wrote after a report, a refused research task's result or the note of an unfinished message that names a reminder or a task WHEN it hands over a task THEN the page reading refuses them
- GIVEN a message whose first research task has reported WHEN its model hands over a second one THEN the second task's page reading refuses them

### BADDR-B3 A host of the person's stays open

WHEN a task to which BADDR-B2 applies names one or more hosts of the person's THE brain SHALL send its page reading, in place of refusing the addresses of user messages, so that it opens pages of those hosts and their subdomains only.

- GIVEN a person who wrote `https://example.org/a`, also once a summary stands for that message, WHEN a task names `example.org` after text of the web THEN its page reading opens pages of `example.org` and its subdomains only
- GIVEN the same person WHEN after text of the web a task names `example.org.evil.test`, or a host that stands only in an answer, a report or a tool's result, THEN its page reading refuses the addresses of user messages
- GIVEN a person who wrote `www.example.org/a` and no other address WHEN a task names `example.org` after text of the web THEN its page reading refuses them

### BADDR-B4 Only a plain name is a host of the person's

WHEN an address in the person's messages has a user part or a port, or its host is an IP address, is a name without a dot or holds a sign other than ASCII letters, digits, hyphens and dots, THE brain SHALL take no host of the person's from it.

- GIVEN a person who wrote only `https://example.org:8443/a`, `https://name@example.org/a` or `http://192.0.2.7/a` WHEN a task names `example.org` or that number after text of the web THEN its page reading refuses the addresses of user messages
- GIVEN a person who wrote only `http://grafana/d/x` WHEN a task names `grafana` after text of the web THEN its page reading refuses them
- GIVEN a person who wrote `https://Example.ORG/a` WHEN a task names `example.org` after text of the web THEN its page reading opens that host's pages

### BADDR-B5 Addresses of other hosts are taken out of a task

WHEN a task to which BADDR-B2 applies holds an address that begins with `http://`, `https://` or `www.` and whose host is no host of the person's THE brain SHALL give the researcher the task's words without that address and otherwise as the model wrote them.

- GIVEN a task written after a report, with `https://example.net/a`, `www.example.net`, `Node.js/Deno`, `and/or` and `24/7` in its words, WHEN the researcher's first request is read THEN its words hold the last three and neither address
- GIVEN a person who wrote `https://example.org/a` and a task, written after a report, with `https://example.org/b` and `https://docs.example.org/c` in its words WHEN it is researched THEN the first address stays and the second is taken out

### BADDR-B6 A task with no host of the person's is told to search first

WHEN a task to which BADDR-B2 applies names no host of the person's THE brain SHALL add to the task's words a fixed sentence that says to search first.

- GIVEN such a task that holds no address WHEN the researcher's first request is read THEN its message holds the task's words and the sentence
- GIVEN a task that names a host of the person's WHEN it is researched THEN no sentence is added

### BADDR-B7 A research task keeps one page reading

WHEN the brain sends a further model request of a research task, a continuation of a paused reply or a closing request (BLIM-B9) included, THE brain SHALL send its page reading open to the same addresses as in the task's first request.

- GIVEN a research task that refuses the addresses of user messages and whose reply was paused WHEN it is continued THEN the continuation's page reading refuses them too
- GIVEN a research task whose page reading is kept to a host WHEN its closing request is sent THEN that request's page reading is kept to the same host

### BADDR-B8 A voice question refuses the addresses of user messages

WHEN the brain works on a voice question THE brain SHALL send its page reading refusing the addresses of user messages.

- GIVEN any voice question WHEN its model is asked THEN its page reading is sent with those addresses refused
- GIVEN an earlier exchange whose question holds an address (BRAIN-B18) WHEN the voice question is worked on THEN its page reading does not open that address

## Acceptance criteria

- BADDR-AC1 (BADDR-B1): In a conversation that holds no text of the web, also one with answers, results of the brain's own tools and sent reminders, a research task's page reading is sent open to the addresses of its words and the researcher gets those words unchanged, also both of two tasks written in one reply
- BADDR-AC2 (BADDR-B2): Once a conversation holds a research report, a background task's result, an answer that rests on one, or a summary, a research task's page reading refuses the addresses of user messages, also for a second task of the same message, after a restart and in a memory that was kept before an upgrade of the service
- BADDR-AC3 (BADDR-B3, BADDR-B4): After that, a task that names a host of an address in one of the person's messages, a summarized one included, opens pages of that host and its subdomains only, and the addresses of user messages stay refused for a task that names instead a host found only in an answer, a report or a tool's result, a longer or shorter name than the person's, a name without a dot, or the host of an address with a user part, a port or an IP address
- BADDR-AC4 (BADDR-B5, BADDR-B6): Where the addresses of user messages are refused, the task's words hold no address that begins with `http://`, `https://` or `www.`, hold the sentence that says to search first and are otherwise unchanged; where a host of the person's is named, only such addresses of other hosts are taken out and no sentence is added
- BADDR-AC5 (BADDR-B7): A continuation of a paused reply and a closing request of a research task send page reading open to the same addresses as the task's first request
- BADDR-AC6 (BADDR-B8): A voice question's page reading is sent with the addresses of user messages refused

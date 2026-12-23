# The check of an answer sees what the answer rests on

After each answer, one model call checks whether the question was answered (`docs/specs/question-cases.spec.md`). In the first live test through Telegram, a question the home cannot do was kept as it should be. Two questions that were answered well were kept too: one that the smart agent answered from a web search, and one about what was said before in the chat.

The cause is what the check is given. A question of the bot comes without the tool calls of the smart agent and without the previous exchange of the chat, and the check is sent an empty list of tools. It cannot tell "no tool was used" from "nobody said which tools were used", so a right answer looks made up. A wrong case costs trust, and it can open a public issue for an ability the home has.

The smart agent's thread names the place to read the previous exchange: the chat's memory before the run (`Assistant.memory_before`), because the run adds its own messages. A long chat may hold only a summary there, and the last message may be a reminder or a late result without a question. Then the reply carries no previous exchange, and that is normal.

Acceptance criteria:

1. A reply of the smart agent carries, in a field `tool_calls` that is empty by default, the name, arguments and result of each tool its run used, those of the researcher included. Arguments and results are cut to a fixed length, and the whole reply stays within the client's limit for a line. Reading and writing a reply without them still works, so that a program and the service may be updated one after the other.
2. For a text message, the reply also carries the previous exchange of the same chat as the smart agent remembers it, late answers included, each text cut to a fixed length, and never one of another chat. The Telegram bot passes both to the check and keeps no history of its own. The voice gateway passes on the tool calls of a question it handed to the smart agent. Late results that the smart agent notes itself get the previous exchange too.
3. When a program does not know which tools were used, the check is told so, in a way that differs from "no tool was used", and the log line says `unknown` instead of `none`.
4. The check's instructions say that the assistant can also know things by itself and from the chat, that a missing tool result is no reason to doubt an answer, and that a question is not answered only if the answer itself shows it, or a tool result contradicts it.
5. `evals/case-checks.yaml` has at least 10 more made-up cases of answers by the smart agent: from a web search with and without its tool results, from the chat's memory, long answers with links, and reminders that were set, with refusals and half answers of the same kinds among them. No existing expected verdict changes.
6. The operator measures the set with the real model, 3 times: no answered question is wrongly found, and no refusal is missed.
7. No tool result, question or answer reaches the journal or a log line above DEBUG, and nothing the person gets changes or waits.

Tests never touch the network. Tests, examples and documents use made-up questions only.

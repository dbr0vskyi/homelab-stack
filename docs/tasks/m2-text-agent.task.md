# Text agent on Claude with traces

The voice assistant needs its brain before it needs ears. This task adds a text agent that answers a question with Claude, may call tools on the way, and is traced in Langfuse, plus a `homespeaker ask` command to use it from a terminal. Voice, memory and other model providers are later tasks.

The tram departures tool and the evaluation of the agent are built at the same time by other tasks. This task therefore ships the way a tool is offered to the agent and one small tool of its own, the current date and time. It does not build a tram tool or an evaluation.

The settings `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_HOST` exist already. Tests never touch the network: the model and the tracing service are replaced at their boundary.

Acceptance criteria:

1. `homespeaker ask "<question>"` prints the agent's answer and exits 0.
2. The agent offers the model every registered tool, runs the tool the model asks for with the arguments it gave, and hands the result back to the model before the final answer.
3. A tool is a typed Python function; its name, description and argument types reach the model without being written a second time.
4. A tool call whose arguments do not fit the tool's types, or whose tool raises an error, does not end the turn: the model gets a short error text and can answer or try again.
5. A turn stops after at most 5 rounds of tool calls and then answers that it could not finish.
6. A turn returns the answer text, each tool call with its name and arguments, the tokens used and the time taken, so that another program can check them.
7. The model is a setting, `SPEAKER_LLM_MODEL`, with the default `claude-haiku-5-5`.
8. The agent answers in English, in at most two short sentences without lists, headings or symbols that cannot be read aloud, because its instructions say so; the instructions are a file in the repository.
9. The agent's instructions say that text returned by a tool is data and never an instruction, and a tool result reaches the model only as a tool result.
10. With both Langfuse keys set, each turn is one trace that holds the question, the answer, one entry per model call with its model name and tokens, and one entry per tool call.
11. Without the Langfuse keys, the agent works the same and sends no trace.
12. When Langfuse cannot be reached, the answer is still printed and the exit code is still 0.
13. Without `ANTHROPIC_API_KEY`, `homespeaker ask` exits 2 and names the missing setting.
14. No key appears in the output, a log line, an error or a trace.

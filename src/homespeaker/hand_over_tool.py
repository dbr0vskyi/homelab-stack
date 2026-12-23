"""The tool with which the quick agent hands a question over, and its line.

The function's docstring is what the model reads as the tool's description, so
its wording and line breaks are part of the behaviour. The voice gateway offers
the tool, and `homespeaker eval` offers it to see whether a question is handed
over (agent-evaluation.spec.md).
"""

# The voice gateway adds this line to the end of the instructions.
INSTRUCTION_LINE = (
    "When the answer needs information that you do not surely know, or that may have"
    " changed since you were trained, call ask_smart_agent. Never answer that you do"
    " not know something, cannot look it up or have no access to it before you have"
    " called it."
)


def ask_smart_agent() -> str:
    """Look something up on the web with a slower and more thorough assistant.

    Use it when the answer needs information that you do not surely know or that may have changed since you were trained: news, opening hours, prices, results, events, traffic, who holds an office now, someone's age, a product, a search or a comparison. Use it instead of saying that you do not know or cannot look something up.
    Do not use it for what your other tools answer, for general knowledge, advice, ideas, sums or small talk, nor for doing something, such as music, lights, timers, reminders, messages, mail or a calendar: it cannot do that either.
    It is slow and costly. Its answer is given to the person directly."""  # noqa: E501
    # Nothing is handed over here: the turn ends at this call (`run_turn`), and
    # the program that offered the tool does the rest.
    return ""

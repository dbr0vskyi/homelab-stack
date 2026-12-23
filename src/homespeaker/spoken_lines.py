"""The instruction lines of a spoken question (voice-turn.spec.md, TURN-B40).

The gateway and `homespeaker eval --spoken` both send these, so that what is
measured is what the speaker does.
"""

from __future__ import annotations

from homespeaker.hand_over_tool import INSTRUCTION_LINE

# This wording was tried with the real model, so change it only with a new try.
SPEECH_RECOGNITION_LINE = (
    "The question was written down by speech recognition, which often puts a wrong word "
    "that sounds alike. When its words do not fit together, or name a thing that people "
    "do not speak of, take the everyday question that sounds the same: 'set the tie burr' "
    "is 'set the timer', 'a bed thyme story' is 'a bedtime story'. Answer that question "
    "without a word about the mistake. When you cannot tell what was meant, ask back in "
    "one short question. Take a question that makes sense just as it is written. Give a "
    "tool the name of a stop or place as it was heard, however odd it is."
)
SPOKEN_LINES = (SPEECH_RECOGNITION_LINE, INSTRUCTION_LINE)

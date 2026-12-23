# Talking on without the wake word

Every question needs "Hey Jarvis", so nobody can have a conversation with the speaker. After an answer it shall listen again for a few seconds without the wake word, and go on turn by turn as long as someone talks to it.

## What to build

### The follow-up turn

After an answer has been heard to its end, the speaker starts a voice turn by itself: a follow-up turn. It records and is answered like a voice turn of the wake word, with the earlier exchanges of the conversation. When nobody speaks, it ends without a sound and the speaker waits for "Hey Jarvis" again. An answer in a follow-up turn is followed by the next one.

No follow-up turn comes after a `say` announcement, a failed turn or an apology, the agent's "could not finish" sentence, a turn that ended without words, an answer that "Hey Jarvis" cut short (that starts a voice turn anyway), or while the speaker is muted.

Suggested mechanism, found by reading ESPHome's voice assistant and our firmware:

- ESPHome can go on by itself: `continue_conversation` = "1" in the data of `VOICE_ASSISTANT_INTENT_END` makes the device start the next turn after the answer. It goes around our own scripts, though (`turn_recording`, the mute, the 30 second limit, `forget_old_stream`, the ring), it leaves no time for the echo, and the gateway cannot tell such a turn from one of the wake word.
- So better a second API action beside `speak`, for example `listen`, with the pause in milliseconds as its argument. The gateway calls it just before it ends the turn. The device waits until the turn is over (its loudspeaker holds no more audio), then the pause, and then starts a voice turn with a phrase of its own, such as `follow-up`, as `speak` does with `say`. The gateway tells the turns apart by that phrase.
- The device keeps the rule itself, so that a client of its API cannot open the microphones whenever it likes: it takes `listen` only during a voice turn that has played speech and that a wake word or a follow-up started, once for each such turn, and drops it when the speaker is muted, the gateway is lost or the wake word interrupts before the follow-up turn has begun.
- A gateway whose device has no such action goes on as today, without an error, and a new firmware with an old gateway as well: the two are updated at different times.
- A follow-up turn that the gateway did not ask for ends unanswered, as a `say` turn does (GATE-B13).

"Hey Jarvis" during a follow-up turn that records must work as well: the person need not know whether the speaker still listens. Today the wake word is ignored while a turn records. The device cannot start a second turn at once without losing the first words. So it reports the wake word with an event, for example a further type of `barge_in`, and the gateway goes on with the same turn as one of the wake word: it drops what it recorded until then, starts its times again, and what follows is addressed to the speaker.

### The ring

The ring shows that the speaker listens without a wake word with a look of its own, different from the seven that exist, and only while the microphones' sound is really sent. In the pause before it, the ring shows ready. Suggestion: the blue of listening, with a slow pulse.

### Who is spoken to

The speaker hears people talking to each other and a television. A wrong answer to a television is worse than having to say "Hey Jarvis" again. What decides, in this order:

1. Speech has to start within the window (`SPEAKER_FOLLOW_UP_SECONDS`).
2. Words that Whisper makes up from noise are dropped, as today (TURN-B29).
3. A transcript that is only a word of ending ("stop", "thanks", "thank you", "that's all", "that's it", "no thanks", "never mind", "goodbye" and combinations such as "okay, thanks, that's all") ends the conversation without a sound and without a call to the model. A plain "no" is not one: it may answer a question of the speaker's.
4. The model decides in the same call that answers: when the message is not meant for it, or it cannot tell, it writes only an agreed word, and the turn ends without a sound. This costs no second call and no extra time.
5. After `SPEAKER_FOLLOW_UP_TURNS` follow-up answers in a row the speaker stops listening until the next "Hey Jarvis", so that a television cannot keep it going.

The level of the speech against that of the first question could help too, but it depends on the room and has not been measured. It decides nothing now. The gateway logs the level of a follow-up recording as a number at DEBUG, so that it can be measured.

What a try with the real model showed. The text that was added to the instructions, for follow-up turns only:

> The last message was heard without the wake word, right after your last answer. It may be meant for you, or it may be a television, a radio or people talking to each other.
> Answer it when it goes on from your last answer, asks you something or tells you to do something. When it is not meant for you, or you cannot tell, write only the word SILENT and call no tool.

Three conversations (a tram, a rainbow, a book), 18 sentences meant for the speaker and 20 that were not (television, telephone, family), 5 runs each. It answered 89 of 90 that were meant for it, and was silent in 289 of 300 that were not. The 11 wrong answers were nearly all to "Is the oven still on?" and "Turn it down a bit, will you?", which a person could say to a speaker as well. It never called a tool for a sentence that was not meant for it, and was silent after 0.9 seconds. A stricter wording was silent in 281 of 300.

A follow-up turn that fails before the model has answered or called a tool ends without a sound, not with the apology: nobody knows yet whether it was meant for the speaker. The failure is logged and noted in the journal as today.

### Longer answers for a talk

Today every answer has at most two short sentences and 25 words. That suits questions, not a talk. In `instructions.md` the second line changes from "Give only what was asked, and say each thing once." to:

> Give only what was asked, and say each thing once. Only when the person wants to talk something over, such as an opinion, a feeling, an idea or a story, use up to 50 words and, if it helps the talk, ask one short question back.

Measured with the real model: 12 plain questions, 10 runs each, had a median of 16.5 words (15 today), 4 of 120 answers over 25 words (27 today), and none asked back. 8 messages of a talk, 10 runs each, had a median of 31 words and at most 59, and 69 of 80 ended with a question (35 today). Another wording had 10 of 120 plain answers over 25 words.

### Privacy

This changes the promise that no audio leaves the device before the wake word (SPK-B2, SPK-AC2). The specs say honestly what holds now, and a decision record says why:

- Audio leaves the speaker only in a voice turn of the wake word, or in a follow-up turn right after an answer, for the seconds of the setting; only to the gateway on the Pi; only with the ring showing it; never when muted.
- What is said in a follow-up turn is written down on the Pi, and the text goes to Claude, also when it was not meant for the speaker, as the model decides that. The audio never leaves the home.
- Speech that was not meant for the speaker is kept nowhere: not in the conversation, not in a log at any level, not in a trace. So the transcript of a follow-up turn is logged only once the answer shows that it was meant for the speaker. The journal gets the tokens, which hold no words.

`docs/speaker-guide.md` tells the owner this in plain words, with how to end a conversation, how to turn the mode off, and that mute stops it.

### Settings

- `SPEAKER_FOLLOW_UP_SECONDS`: how long the speaker waits for speech after an answer, 5 by default, 0 turns the mode off, at most 15.
- `SPEAKER_FOLLOW_UP_PAUSE_MS`: the pause between the last sound and the first recording, so that the speaker does not hear its own echo; 300 by default. The right value is measured in the room later, which is why it is a setting and an argument of the action, not a number in the firmware.
- `SPEAKER_FOLLOW_UP_TURNS`: 8 by default.

They are documented with the others and reach the gateway in Docker Compose.

## Limits

- A turn of the wake word, `say`, `voice-check`, `homespeaker ask`, the Telegram bot and `homespeaker eval` work as they do now, apart from the changed line of the instructions. The word of silence is never spoken, also when the model writes it with a full stop or in a turn of the wake word.
- Don't change `src/homespeaker/tracing.py`, `src/homespeaker/telegram/`, `src/homespeaker/trams/` or `evals/golden.yaml`: other work changes them or they are the owner's. Keep the signatures in `gateway/control.py`, and `Exchange.question` and `Exchange.answer`.
- Nothing is flashed and no sound is played by the run. The firmware's logic is tested as the present tests do it, and `make firmware-check` passes.
- Tests never touch the network, a sound device or a real model. No new dependency.
- What needs the room (the echo after an answer, the television, the look of the ring) is measured by the operator afterwards. The documents don't claim that it was.

## Acceptance criteria

1. After an answer to a voice turn of the wake word or a follow-up turn has been sent to its end, the gateway asks the device once to listen again, with the pause of the setting. It does not after `say`, a failed turn, the apology, the "could not finish" sentence, a turn without words, an answer that was cut short, with the mode turned off, or on a device without the action.
2. The device starts the follow-up turn only when the answer has been played to its end and the pause is over. It does not when it is muted, has lost the gateway or was interrupted, when no answer was played, or after a `say` turn; and it starts at most one for each answer.
3. A follow-up turn without speech ends within the seconds of the setting, with no sound, and the speaker then waits for "Hey Jarvis". Words made up from noise end it in the same way.
4. A question in a follow-up turn is answered with the earlier exchanges of the conversation, is remembered as every other, and is followed by the next follow-up turn, up to the number of the setting; "Hey Jarvis" starts the count again.
5. A transcript that holds only words of ending ends the conversation without a sound, a call to the model or a further follow-up turn. "No" and a sentence that holds such a word among others are answered.
6. When the model says that a follow-up message is not meant for it, nothing is spoken, no further follow-up turn starts, and its words are in no log at any level, no trace and not in the conversation. The tokens are in the journal.
7. A follow-up turn that fails or runs out of time before the model has answered or called a tool ends without a sound; the failure is logged and in the journal. After a tool call it ends with the apology, as other turns do.
8. "Hey Jarvis" during a playing answer interrupts it as today. During a follow-up turn that records, what is said after it is recorded from its beginning with the full times and answered like a question after the wake word.
9. Mute wins: pressed at any moment of the pause or of the follow-up turn, nothing that the microphones hear leaves the device after it.
10. The ring shows a follow-up turn that records with a look that no other state has, and only then.
11. No sound of the microphones leaves the device except in a voice turn of the wake word or a follow-up turn; the specs and the decision record say so, and what of it goes to Claude, and no document still promises more.
12. The three settings have the defaults and limits above, a wrong value is refused at the start like that of other settings, and Docker Compose passes them to the gateway.
13. The model is told of the follow-up only in follow-up turns, and the instructions hold the wording for a talk that was measured above.
14. The speaker guide says how the mode works, how to end a conversation and turn the mode off, what goes to Claude, and what is not kept.

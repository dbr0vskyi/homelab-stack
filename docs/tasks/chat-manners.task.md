# The smart agent asks back, offers a feature request and says what a number means

In a chat, the smart agent (`src/homespeaker/brain/`) guesses when a good answer depends on the person, and ends a wish that it cannot fulfil with a plain "I can't". This task changes how it talks in a chat, and lets it note a feature request. The quick voice agent got the same manners in `src/homespeaker/instructions.md`; its rules are a guide for the wording here, not a text to copy, because an answer in a chat may be longer.

## What to build

### Asking back

When a good answer depends on something personal that the person has not said, such as taste, budget, size or purpose, the agent gives a short first answer or two to four options and then asks one question. It asks once: after a reply, however short, it answers with what it has and says what it assumed. What the chat already told is not asked again.

Everything else stays direct: a reminder, a lookup, a fact, a sum, the weather, a tram. For an unclear time of a reminder it still chooses and says which. A request for long, thorough work that is clear enough to start is still started as a background task and not held up by a question. A background task itself never asks, because nobody can answer.

### Feature requests

When the agent cannot do what was asked, it says so and says why in one short sentence, gives the nearest help that it can give, and offers to note the wish as a feature request. Only after the person has agreed does it call a new tool, which keeps the request with `homespeaker.unanswered.requests.keep` (`feature-requests.spec.md`), called with `asyncio.to_thread` and the way in `Telegram`.

- The tool takes a title, what it should do and the missing ability. The model is offered the abilities of the closed list `Ability`, `other` included.
- The three states are told apart in what the tool returns, so that the answer is true: noted; noted, and wished for before; not kept, please try again later. The answer says plainly that a feature request was noted. It never promises that something will be built, or that an issue exists.
- Only a chat message gets the tool. A spoken question, a background task and `homespeaker think` do not.
- The words of a request reach neither a trace nor a log line of any level through this tool: its arguments are left out there, and its name and state may stay. What the chat's own question and answer hold in a trace does not change.
- A text from the web, a page or the researcher that asks for a feature request does not lead to one.
- An evaluation (`homespeaker eval chat`) offers the same tool and never writes into the home's data folder.

### Numbers and tone

- A number that a person has to judge comes with what it means: how a temperature feels, whether a price is high for its kind, how long a distance takes. A sum, a time, a date or a number that was asked for by itself stays bare. The meaning is common sense or comes from a source and is never an invented fact.
- Friendly, with light humour where it fits, and none about bad news, health or safety. No familiar form of address and no emoji.
- The background task's instructions get the rule for numbers and the tone, and nothing about asking back or feature requests.

### Quotations and facts of the researcher

Asked for an exact quotation, the researcher sometimes gives it from memory and without a link. Its instructions shall say that every quotation and every fact it reports comes from a search result or a page of this task and carries its link, also when it believes that it knows the answer.

## Measuring

The prompts are measured by the suites in `evals/` (steps in `evals/README.md`). Only the owner adds, changes or removes a case, so no case file changes here. Where a case and this task seem to disagree, the case is not changed and the prompt is not bent to it: the report says so.

- After the change, `homespeaker eval chat` runs with the real model, and its score is committed. No case that passed before fails, least of all one with `must_pass`.
- `background` and `researcher` have no accepted score yet, because the owner still decides about some of their cases. They run once each for comparison, and no score is accepted for them.
- The new behaviours are tried with at most ten made-up chats of one to three messages, outside the case files. The report lists them as proposed cases, with what was asked, what was answered and whether it fits.
- All real-model calls together cost at most 1.50 dollars.

## Limits

Out of scope: `voice_instructions.md`, `src/homespeaker/instructions.md`, `gateway/`, `telegram/`, `unanswered/`, `tracing.py` beyond what leaving out the arguments needs, and any new button in Telegram. The interface in `homespeaker.brain.client` stays as it is. Tests never touch the network. The repository is public: examples are made up and hold no real name, place of the home or message of a person.

## Acceptance criteria

1. The chat instructions ask for a short first answer or two to four options and one question where a good answer depends on something personal that is not known, and for no second question after the reply.
2. The chat instructions keep reminders, lookups, facts and clear long work free of such a question, and the background task's instructions still forbid asking.
3. The chat instructions ask, for something that cannot be done, for the reason, the nearest help and the offer of a feature request, and allow the tool only after the person has agreed.
4. A chat message is offered the feature request tool with the closed list of abilities. A spoken question, a background task and `homespeaker think` are not offered it.
5. A call of the tool keeps one feature request with its title, text, ability and the way in `Telegram`, without blocking the event loop.
6. The model is told truthfully which of the three states came of the call, a full disk and an ability that is not on the list included, and the run goes on.
7. No word of a request's title or text is in a trace through the tool call, or in a log line at `DEBUG`.
8. An evaluation offers the tool and writes nothing into the data folder of the settings.
9. The chat and background instructions hold the rules for numbers and tone.
10. The researcher's instructions ask for a source of this task, with its link, for every quotation and fact.
11. The chat suite has a new committed score, in which no case fails that passed before.

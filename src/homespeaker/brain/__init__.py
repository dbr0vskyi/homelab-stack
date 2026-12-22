"""The smart agent, a service of its own.

`docs/specs/brain.spec.md` and the `brain-*.spec.md` and `reminders.spec.md`
files beside it say what it does.

Other parts of homespeaker reach it through `homespeaker.brain.client`, which
loads neither LangChain nor Deep Agents. Only `service` and what it imports do.
"""

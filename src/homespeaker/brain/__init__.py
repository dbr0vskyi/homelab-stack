"""The smart agent, a service of its own (smart-agent.spec.md).

Other parts of homespeaker reach it through `homespeaker.brain.client`, which
loads neither LangChain nor Deep Agents. Only `service` and what it imports do.
"""

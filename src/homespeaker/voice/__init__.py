"""The speech stages that the gateway and `voice-check` share (voice-turn.spec.md).

Speech detection, speech-to-text and text-to-speech. Their libraries are imported
inside the functions that use them, as the engines are an optional extra and the
other commands should not pay for loading them.
"""

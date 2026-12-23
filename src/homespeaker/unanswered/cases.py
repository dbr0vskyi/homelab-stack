"""What a case holds, and the closed lists its values come from."""

from __future__ import annotations

from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class WayIn(StrEnum):
    """Where a question was asked: the journal's sources."""

    SPEAKER = "speaker"
    TELEGRAM = "Telegram"


class Cause(StrEnum):
    """Why a question is a case (CASE-B11)."""

    # Found by rule.
    FAILED = "failed"
    OUT_OF_TIME = "out of time"
    UNFINISHED = "unfinished"
    NOT_DELIVERED = "not delivered"
    NOT_TEXT = "not text"
    # Found by the check.
    COULD_NOT_HELP = "could not help"
    LACKED = "lacked a tool or data"
    MISUNDERSTOOD = "misunderstood"
    CONTRADICTED = "contradicted by a tool"


CHECK_CAUSES = frozenset(
    {Cause.COULD_NOT_HELP, Cause.LACKED, Cause.MISUNDERSTOOD, Cause.CONTRADICTED}
)


class Ability(StrEnum):
    """What the home was missing (CASE-B12)."""

    WEATHER = "weather"
    TIMERS = "timers"
    MUSIC = "music"
    NEWS = "news"
    CALENDAR = "calendar"
    SHOPPING_LIST = "shopping list"
    DEVICES = "control of devices"
    DIRECTIONS = "directions"
    READING = "reading voice messages or photos"
    WEB_FACTS = "facts from the web"
    PEOPLE = "memory about people"
    STOP_NOT_FOUND = "trams: stop not found"
    LINE_NOT_SERVED = "trams: line not served"
    OTHER = "other"


# The stages a failure happens at, and the kinds of failure. Only these words
# may leave the home in an issue.
STAGES = frozenset(
    {
        "recording",
        "speech-to-text",
        "agent",
        "text-to-speech",
        "sending the answer",
        "the pipeline",
        "the deadline",
        "brain",
        "connection",
    }
)

_STATUSES = (400, 401, 403, 404, 413, 429, 500, 502, 503, 504, 529)

KINDS = frozenset(
    {
        "the Claude API rejected the key",
        "the Claude API cannot be reached",
        *(f"the Claude API answered {status}" for status in _STATUSES),
        "no answer audio in time",
        "it stopped",
        "unfinished answer",
        # Names of exception types.
        "NetworkError",
        "TimedOut",
        "BadRequest",
        "Forbidden",
        "RetryAfter",
        "ChatMigrated",
        "TelegramError",
        "SpeechToTextError",
        "PiperError",
        "TimeoutError",
        "RuntimeError",
        "ValueError",
        "TypeError",
        "KeyError",
        "OSError",
        "ConnectionError",
        "APIConnectionError",
        "BrokenPipeError",
        "FileNotFoundError",
        "MemoryError",
        "AssertionError",
        # Of the smart agent.
        "limit",
        "busy",
        "NoPrice",
        "NoAnswerError",
        "CancelledError",
        "GraphRecursionError",
        "OperationalError",
        # Of its socket.
        "ConnectionRefusedError",
        "ConnectionResetError",
        "PermissionError",
        "ValidationError",
        # Of the Claude SDK.
        "AuthenticationError",
        "PaymentRequiredError",
        "PermissionDeniedError",
        "NotFoundError",
        "BadRequestError",
        "ContentTooLargeError",
        "RateLimitError",
        "APITimeoutError",
        "APIStatusError",
        "InternalServerError",
        "ServiceUnavailableError",
        "GatewayTimeoutError",
        "OverloadedError",
    }
)


class Case(BaseModel):
    """One question without a useful answer, or one message that is not text."""

    model_config = ConfigDict(frozen=True)

    id: str
    at: AwareDatetime  # when the case was kept
    way_in: WayIn
    cause: Cause
    # `repr=False`: what people said must not end up in a log through a repr (CASE-B24).
    question: str | None = Field(default=None, repr=False)
    answer: str | None = Field(default=None, repr=False)
    ability: Ability | None = None
    explanation: str | None = Field(default=None, repr=False)
    stage: str | None = None
    kind: str | None = None
    message_kind: str | None = None

    @property
    def group(self) -> str:
        """The missing ability or, for a case without one, the stage and kind of the failure."""
        return self.ability.value if self.ability else f"{self.stage}, {self.kind}"


def named_failure(case: Case) -> tuple[str, str]:
    """The case's stage and kind, each `other` when it is not on its list."""
    stage = case.stage if case.stage in STAGES else "other"
    kind = case.kind if case.kind in KINDS else "other"
    return stage or "other", kind or "other"

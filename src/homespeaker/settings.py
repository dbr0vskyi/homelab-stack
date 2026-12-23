"""Settings read from the environment, `.env` and secret files (settings.spec.md).

pydantic-settings does the work: each field below is one setting, its type
is checked when the settings are read, and `SecretStr` fields never show
their value when printed or logged (CFG-B5).
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BeforeValidator, Field, HttpUrl, PositiveFloat, SecretStr
from pydantic_settings import (
    BaseSettings,
    NoDecode,
    PydanticBaseSettingsSource,
    SecretsSettingsSource,
    SettingsConfigDict,
)

# Where Docker Compose puts a container's secrets, one file per secret.
SECRETS_DIR = Path("/run/secrets")


class LogLevel(StrEnum):
    """The log levels of Python's `logging` module."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Language(StrEnum):
    """The languages the assistant hears and speaks (CFG-B7)."""

    EN = "en"


def _known_time_zone(name: str) -> str:
    """Accept only names in the IANA time zone database, such as Europe/Warsaw."""
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        msg = f"unknown time zone {name!r}"
        raise ValueError(msg) from error
    return name


TimeZoneName = Annotated[str, AfterValidator(_known_time_zone)]


def _upper(value: object) -> object:
    """Let `debug` mean `DEBUG`, as Python's logging module does."""
    return value.upper() if isinstance(value, str) else value


LogLevelName = Annotated[LogLevel, BeforeValidator(_upper)]


def _expand_user(path: Path) -> Path:
    """Replace a leading `~` or `~name` with that user's home folder."""
    try:
        return path.expanduser()
    except RuntimeError as error:
        # pydantic reports a ValueError as an invalid setting; a RuntimeError
        # would pass through it and end the program with a traceback (CFG-B4).
        msg = "no home folder is known for the user named after `~`"
        raise ValueError(msg) from error


# A folder path in which a leading `~` means the user's home folder, as in a shell.
UserPath = Annotated[Path, AfterValidator(_expand_user)]


def _split_names(value: object) -> object:
    """Turn `a, b` into `("a", "b")`; empty parts are dropped."""
    if not isinstance(value, str):
        return value
    return tuple(name for part in value.split(",") if (name := part.strip()))


# `NoDecode`: pydantic-settings would else read the variable as JSON.
PlaceNames = Annotated[tuple[str, ...], NoDecode, BeforeValidator(_split_names)]
AccountNumbers = Annotated[tuple[int, ...], NoDecode, BeforeValidator(_split_names)]
Amounts = Annotated[tuple[PositiveFloat, ...], NoDecode, BeforeValidator(_split_names)]


class _SecretFiles(SecretsSettingsSource):
    """Secret files, of which an empty one counts as not set.

    `env_ignore_empty` does not cover files, and Compose makes an empty file
    for an empty variable.
    """

    def __call__(self) -> dict[str, Any]:
        return {name: value for name, value in super().__call__().items() if value != ""}


class Settings(BaseSettings):
    """Every setting of homespeaker, with its environment variable and default (CFG-B2)."""

    model_config = SettingsConfigDict(
        # CFG-B1: environment first, then .env in the working directory,
        # then the secret files, then defaults.
        env_file=".env",
        env_file_encoding="utf-8",
        # CFG-B3: the shared .env also holds the Compose stack's variables.
        extra="ignore",
        # Treat `ANTHROPIC_API_KEY=` (empty) as not set, as .env.example has it.
        env_ignore_empty=True,
        # Settings do not change while the program runs.
        frozen=True,
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Read the secret files too, where there are any: only in a container."""
        sources = (init_settings, env_settings, dotenv_settings)
        if not SECRETS_DIR.is_dir():  # pydantic-settings would warn about it
            return sources
        return (*sources, _SecretFiles(settings_cls, secrets_dir=SECRETS_DIR))

    anthropic_api_key: SecretStr | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    langfuse_public_key: SecretStr | None = Field(default=None, alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: SecretStr | None = Field(default=None, alias="LANGFUSE_SECRET_KEY")
    langfuse_host: HttpUrl = Field(
        default=HttpUrl("https://cloud.langfuse.com"), alias="LANGFUSE_HOST"
    )
    log_level: LogLevelName = Field(default=LogLevel.INFO, alias="SPEAKER_LOG_LEVEL")
    timezone: TimeZoneName = Field(default="Europe/Warsaw", alias="SPEAKER_TIMEZONE")
    llm_model: str = Field(default="claude-haiku-5-5", alias="SPEAKER_LLM_MODEL")
    # Where downloaded data is kept. pydantic skips validators for defaults
    # unless asked, and the default's `~` needs expanding too.
    data_dir: UserPath = Field(
        default=Path("~/.local/share/homespeaker"),
        alias="SPEAKER_DATA_DIR",
        validate_default=True,
    )
    # The home speaker: its address, and the firmware's `api_encryption_key`.
    speaker_host: str | None = Field(default=None, alias="SPEAKER_HOST")
    speaker_api_key: SecretStr | None = Field(default=None, alias="SPEAKER_API_KEY")
    # More place names for speech-to-text, separated by commas. They stay in `.env`: the
    # list in this public repository holds only well-known places.
    place_names: PlaceNames = Field(default=(), alias="SPEAKER_PLACE_NAMES")
    language: Language = Field(default=Language.EN, alias="SPEAKER_LANGUAGE")
    # Listening again after an answer, without the wake word (CFG-B11, CFG-B12):
    # how long to wait for speech, the pause before it, and how many follow-up
    # answers in a row. 0 seconds or 0 turns turns it off.
    follow_up_seconds: int = Field(default=5, ge=0, le=15, alias="SPEAKER_FOLLOW_UP_SECONDS")
    follow_up_pause_ms: int = Field(default=300, ge=0, le=5000, alias="SPEAKER_FOLLOW_UP_PAUSE_MS")
    follow_up_turns: int = Field(default=8, ge=0, le=20, alias="SPEAKER_FOLLOW_UP_TURNS")
    # The Telegram bot: its token, and the numbers of the accounts it answers. The
    # first one also gets the alerts.
    telegram_bot_token: SecretStr | None = Field(default=None, alias="TELEGRAM_BOT_TOKEN")
    telegram_accounts: AccountNumbers = Field(default=(), alias="TELEGRAM_ACCOUNTS")
    # The amounts a month's cost is compared with, in US dollars.
    spend_alerts: Amounts = Field(default=(5.0, 10.0, 20.0), alias="SPEAKER_SPEND_ALERTS")


MASK = "**********"
NOT_SET = "not set"


def describe(settings: Settings) -> list[str]:
    """One `NAME=value` line per setting, secrets masked (CFG-B6)."""
    lines: list[str] = []
    for name, field in Settings.model_fields.items():
        variable = field.alias or name.upper()
        value = getattr(settings, name)
        if value is None or value == ():
            shown = NOT_SET
        elif isinstance(value, SecretStr):
            shown = MASK
        elif isinstance(value, tuple):
            shown = ",".join(
                f"{item:g}" if isinstance(item, float) else str(item) for item in value
            )
        else:
            shown = str(value).rstrip("/") if isinstance(value, HttpUrl) else str(value)
        lines.append(f"{variable}={shown}")
    return lines

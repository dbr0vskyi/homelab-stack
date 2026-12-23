"""The feature requests in the data folder (feature-requests.spec.md).

A feature request is not a case: it has a folder of its own, so that nothing
that ages or deletes cases reaches it. Only the owner deletes it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from homespeaker.clock import utc_now
from homespeaker.redaction import redact
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import Ability, WayIn
from homespeaker.unanswered.store import ID_PATTERN, new_case_id, write_whole

FOLDER = "feature-requests"
# The longest title and text that are kept (FREQ-B8).
_TITLE_LENGTH = 100
_TEXT_LENGTH = 1000

logger = logging.getLogger(__name__)


class State(StrEnum):
    """What became of a feature request."""

    NOTED = "noted"
    KNOWN = "known"  # one for this ability was kept before; this one is kept too
    FAILED = "failed"


@dataclass(frozen=True)
class Result:
    """The result of `keep`."""

    state: State


class FeatureRequest(BaseModel):
    """What a person asked the home to learn to do."""

    model_config = ConfigDict(frozen=True)

    id: str
    at: AwareDatetime  # when the feature request was kept
    way_in: WayIn
    ability: Ability
    # `repr=False`: what people said must not end up in a log through a repr.
    title: str = Field(repr=False)
    what_it_should_do: str = Field(repr=False)


class RequestStore:
    """The feature requests kept until the owner deletes them."""

    def __init__(self, settings: Settings) -> None:
        self._folder = settings.data_dir / FOLDER

    def add(self, request: FeatureRequest) -> None:
        """Write one feature request. It blocks on the disk."""
        write_whole(self._folder / f"{request.id}.json", request.model_dump_json())

    def kept(self) -> list[FeatureRequest]:
        """The feature requests that can be read, the oldest first."""
        requests = []
        for file in self._folder.glob("*.json"):
            request = _read(file)
            if request is not None:
                requests.append(request)
        return sorted(requests, key=lambda request: (request.at, request.id))

    def delete(self, request_id: str) -> bool:
        """Delete one feature request, and say whether there was one with this id."""
        # Only an id names a file: `../x` must not reach outside the folder.
        if not ID_PATTERN.fullmatch(request_id):
            return False
        file = self._folder / f"{request_id}.json"
        existed = file.exists()
        file.unlink(missing_ok=True)
        return existed

    def delete_all(self) -> int:
        """Delete every feature request, and what an interrupted write left.

        Returns the number of feature requests.
        """
        requests = list(self._folder.glob("*.json"))
        for file in [*requests, *self._folder.glob("*.tmp")]:
            file.unlink(missing_ok=True)
        return len(requests)


def _read(file: Path) -> FeatureRequest | None:
    """The feature request of a file, or `None` when it is gone or cannot be read."""
    try:
        return FeatureRequest.model_validate_json(file.read_bytes())
    except OSError, ValidationError:
        return None


def keep(
    settings: Settings,
    *,
    title: str,
    what_it_should_do: str,
    ability: str,
    way_in: str,
    now: Callable[[], datetime] = utc_now,
) -> Result:
    """Keep one feature request, keys masked. It blocks on the disk, never on the network.

    It raises nothing for what cannot be written or is refused: the state says `failed`.
    """
    try:
        # Stripped before the cut, or leading spaces could be all that is kept.
        title = title.strip()
        what_it_should_do = what_it_should_do.strip()
        if not title or not what_it_should_do:
            msg = "a title and a text are needed"
            raise ValueError(msg)
        at = now()
        request = FeatureRequest(
            id=new_case_id(at),
            at=at,
            way_in=WayIn(way_in),
            ability=Ability(ability),
            # Masked before the cut, so that no part of a key survives it.
            title=redact(title, settings)[:_TITLE_LENGTH],
            what_it_should_do=redact(what_it_should_do, settings)[:_TEXT_LENGTH],
        )
        store = RequestStore(settings)
        # `other` names no particular ability, so it is never known.
        known = request.ability is not Ability.OTHER and any(
            kept.ability is request.ability for kept in store.kept()
        )
        store.add(request)
    except (OSError, ValueError) as error:
        # The type only: a message may hold a path or words of the feature request.
        logger.warning("A feature request cannot be kept: %s", type(error).__name__)
        return Result(State.FAILED)
    return Result(State.KNOWN if known else State.NOTED)

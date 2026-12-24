"""The buttons under an answer and what a press of one does (answer-buttons.spec.md).

A button holds the data `mark:<action>:<id>`, within the 64 bytes that Telegram
takes. The id names the answer in the store, so a press also works after a restart.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import warnings
from collections.abc import Awaitable, Callable, Iterator
from datetime import timedelta
from typing import Final, Literal

from telegram import (
    Bot,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MaybeInaccessibleMessage,
    Update,
)
from telegram.constants import ChatType
from telegram.error import (
    BadRequest,
    ChatMigrated,
    Conflict,
    Forbidden,
    InvalidToken,
    RetryAfter,
    TelegramError,
)
from telegram.ext import ContextTypes
from telegram.warnings import PTBDeprecationWarning

from homespeaker.logs import withheld
from homespeaker.marked.answers import Details, KeptAnswer, Reason, Verdict
from homespeaker.marked.store import AnswerStore
from homespeaker.settings import Settings
from homespeaker.unanswered.store import ID_PATTERN

# The library's loggers that quote a sent message: its parameters, and a reply
# that cannot be read (FREQ-B19).
QUOTING_LOGGERS = ("telegram.ext.ExtBot", "telegram.Bot", "telegram.request.BaseRequest")

TOO_OLD = "This answer is too old to mark."
NOT_KEPT = "That was not kept. Please try again later."
# How long the bot waits before each further try to change buttons.
_REDRAW_WAITS: tuple[float, ...] = (1.0, 2.0, 5.0)
# How every wait before a change of buttons is made. Tests replace it.
_sleep = asyncio.sleep
# The errors with which Telegram says that it did not take a message (BTN-B5). After
# any other end of a send, such as a time-out, the message may have arrived.
_REFUSALS = (BadRequest, ChatMigrated, Conflict, Forbidden, InvalidToken, RetryAfter)

_PREFIX = "mark"
_UNDO: Final = "undo"
type Action = Verdict | Reason | Literal["undo"]
_ACTIONS: dict[str, Action] = {
    **{verdict.value: verdict for verdict in Verdict},
    **{reason.value: reason for reason in Reason},
    _UNDO: _UNDO,
}
_THUMBS = {Verdict.GOOD: "👍", Verdict.BAD: "👎"}
_REASONS = {
    Reason.WRONG_FACTS: "Wrong facts",
    Reason.NOT_HELPFUL: "Didn't help",
    Reason.WRONG_TONE: "Wrong tone",
    Reason.TOO_LONG: "Too long",
}

# Sends one part of an answer, with buttons under it or without.
type Send = Callable[[str, InlineKeyboardMarkup | None], Awaitable[object]]

logger = logging.getLogger(__name__)


def conversation(account: int) -> str:
    """What the agent, the outbox and the store call the chat of an account."""
    return f"telegram-{account}"


def _button(label: str, action: str, answer_id: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(label, callback_data=f"{_PREFIX}:{action}:{answer_id}")


def _thumbs(answer_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[_button(thumb, verdict, answer_id) for verdict, thumb in _THUMBS.items()]]
    )


def _keyboard(answer: KeptAnswer, case_days: int) -> InlineKeyboardMarkup | None:
    """The buttons that show what is kept of this answer, `None` for none."""
    if answer.verdict is None:
        return _thumbs(answer.id) if case_days > 0 else None
    rows = [
        [
            _button(
                f"{_THUMBS[answer.verdict]} Marked {answer.verdict}", answer.verdict, answer.id
            ),
            _button("↩ Take back", _UNDO, answer.id),
        ]
    ]
    if answer.verdict is Verdict.BAD:
        reasons = [
            _button(f"✓ {label}" if reason in answer.reasons else label, reason, answer.id)
            for reason, label in _REASONS.items()
        ]
        rows += [reasons[:2], reasons[2:]]
    return InlineKeyboardMarkup(rows)


async def send_answer(
    send: Send,
    parts: list[str],
    store: AnswerStore,
    details: Details | None,
    chat: str,
    *,
    answer_id: str | None = None,
) -> str | None:
    """Send the parts of a message, with the thumbs under the last one of an answer.

    Returns the id under which the answer is kept, `None` when it is not kept, once
    Telegram has taken every part.

    The answer is kept first, so that it is known whether it can have buttons. One
    that Telegram refuses is discarded, unless an earlier try under the same
    `answer_id` left it, as that one may have arrived. After any other failure it
    stays kept. The send fails as it would in each case.
    """
    kept_id = None
    left_before = False
    if details is not None and parts:
        if answer_id is not None:
            left_before = await asyncio.to_thread(store.holds, answer_id)
        kept_id = await asyncio.to_thread(
            store.keep, details, answer="".join(parts), chat=chat, answer_id=answer_id
        )
    try:
        for number, part in enumerate(parts, start=1):
            last = number == len(parts)
            await send(part, _thumbs(kept_id) if kept_id and last else None)
    except _REFUSALS:
        if kept_id and not left_before:
            store.discard(kept_id)
        raise
    return kept_id


def _read_press(data: str | None) -> tuple[Action, str] | None:
    """What a button's data asks for and of which answer, `None` if no button holds it."""
    match (data or "").split(":"):
        case [prefix, action, answer_id] if (
            prefix == _PREFIX and action in _ACTIONS and ID_PATTERN.fullmatch(answer_id)
        ):
            return _ACTIONS[action], answer_id
        case _:
            return None


def _ignore() -> None:
    """Make no request at all, so that a stranger learns nothing."""
    logger.info("Ignored a press of a button that is not allowed")


def _seconds(error: RetryAfter) -> float:
    """How long Telegram asks the bot to wait."""
    # The library gives whole seconds now and a `timedelta` in a later version, and
    # warns of that change at each read. Both are taken here, so the warning is off.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", PTBDeprecationWarning)
        wait = error.retry_after
    return wait.total_seconds() if isinstance(wait, timedelta) else float(wait)


# A message with buttons, by its chat and its number in that chat.
type _Message = tuple[int, int]


class Redraws:
    """Changes the buttons under messages so that they show what is kept.

    Where Telegram asks to wait, a task of its own makes the change later, at most
    one for each message, so that nothing else waits for it.
    """

    def __init__(self, store: AnswerStore, case_days: int) -> None:
        self._store = store
        self._case_days = case_days
        self._waiting: dict[_Message, asyncio.Task[None]] = {}
        # The messages pressed since the buttons of their waiting change were last read.
        self._pressed: set[_Message] = set()

    async def show(
        self,
        context: ContextTypes.DEFAULT_TYPE,
        message: MaybeInaccessibleMessage,
        answer_id: str,
    ) -> None:
        """Change the buttons under `message` to what is kept of the answer."""
        key = (message.chat.id, message.message_id)
        if key in self._waiting:  # its task reads the store when it makes the change
            self._pressed.add(key)
            return
        waits = iter(_REDRAW_WAITS)
        asked = await self._change(context.bot, message, answer_id, waits)
        if asked is not None:
            # Not `application.create_task`: a stop would wait for such a task.
            self._waiting[key] = asyncio.create_task(
                self._change_later(context, message, answer_id, waits, asked)
            )

    async def close(self) -> None:
        """Give up the changes that still wait, as at a stop of the bot."""
        tasks = list(self._waiting.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _change_later(
        self,
        context: ContextTypes.DEFAULT_TYPE,
        message: MaybeInaccessibleMessage,
        answer_id: str,
        waits: Iterator[float],
        asked: float,
    ) -> None:
        key = (message.chat.id, message.message_id)
        wait: float | None = asked
        updater = context.application.updater
        try:
            while True:
                if wait is not None:
                    await _sleep(wait)
                    if updater is None or not updater.running:  # the bot is stopping
                        return
                elif key in self._pressed:  # during the change just made
                    waits = iter(_REDRAW_WAITS)
                else:
                    return
                wait = await self._change(context.bot, message, answer_id, waits)
        finally:
            del self._waiting[key]
            self._pressed.discard(key)

    async def _change(
        self,
        bot: Bot,
        message: MaybeInaccessibleMessage,
        answer_id: str,
        waits: Iterator[float],
    ) -> float | None:
        """Try to change the buttons, trying again while Telegram is away.

        Gives the seconds that Telegram asks to wait, or `None` when there is
        nothing more to try. `waits` are the waits before the further tries.
        """
        while True:
            self._pressed.discard((message.chat.id, message.message_id))
            try:
                answer = await asyncio.to_thread(self._store.get, answer_id)
            except OSError:  # if it cannot be read, the buttons stay as they are
                return None
            markup = None if answer is None else _keyboard(answer, self._case_days)
            try:
                # The library would log the message it gets back, with all its words.
                with withheld(*QUOTING_LOGGERS):
                    await bot.edit_message_reply_markup(
                        chat_id=message.chat.id,
                        message_id=message.message_id,
                        reply_markup=markup,
                    )
            except BadRequest:  # the buttons are so already, or the message is gone
                return None
            except RetryAfter as error:
                return _seconds(error)
            except TelegramError as error:
                wait = next(waits, None)
                if wait is None:
                    logger.warning(
                        "The buttons of an answer cannot be changed: %s", type(error).__name__
                    )
                    return None
                await _sleep(wait)
            else:
                return None


class Presses:
    """Does what a press of an approved account asks, and shows what is then kept."""

    def __init__(self, settings: Settings) -> None:
        self._case_days = settings.case_days
        self._store = AnswerStore(settings)
        # The presses of a chat one at a time, in their order. It is not the lock of
        # the questions: a press waits for no answer.
        self._turns = {account: asyncio.Lock() for account in settings.telegram_accounts}
        self._redraws = Redraws(self._store, self._case_days)

    async def close(self) -> None:
        """Give up what still waits to be shown."""
        await self._redraws.close()

    async def dispatched_done(self) -> None:
        """Wait until the presses dispatched so far are done."""
        # An `asyncio.Lock` serves in the order of asking, so each chat's lock comes
        # to this only after the presses that asked for it before.
        for turn in self._turns.values():
            async with turn:
                pass

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        assert query is not None  # noqa: S101 (a `CallbackQueryHandler` gets nothing else)
        account = query.from_user.id
        message = query.message
        press = _read_press(query.data)
        # Nothing is awaited before the lock, so presses take it in the order they came.
        if (
            account not in self._turns
            or message is None
            or message.chat.type != ChatType.PRIVATE
            or message.chat.id != account
            or press is None
        ):
            _ignore()
            return
        async with self._turns[account]:
            await self._do(context, query, message, *press)

    async def _do(
        self,
        context: ContextTypes.DEFAULT_TYPE,
        query: CallbackQuery,
        message: MaybeInaccessibleMessage,
        action: Action,
        answer_id: str,
    ) -> None:
        account = query.from_user.id
        try:
            answer = await asyncio.to_thread(self._store.get, answer_id)
            if answer is not None and answer.chat != conversation(account):
                _ignore()
                return
            if answer is not None:
                answer = await asyncio.to_thread(self._apply, action, answer_id)
                # With 0 days a take-back deletes the answer: that is no failure.
                if answer is None and action == _UNDO and self._case_days == 0:
                    await _end_progress(query)
                    await self._redraws.show(context, message, answer_id)
                    return
        except OSError:  # the store has logged a failed write
            await _notice(context.bot, query, account, NOT_KEPT)
        else:
            if answer is None:
                await _notice(context.bot, query, account, TOO_OLD)
            else:
                await _end_progress(query)
        await self._redraws.show(context, message, answer_id)

    def _apply(self, action: Action, answer_id: str) -> KeptAnswer | None:
        match action:
            case Verdict():
                return self._store.mark(answer_id, action)
            case Reason():
                return self._store.toggle_reason(answer_id, action)
            case _:
                return self._store.take_back(answer_id)


async def _end_progress(query: CallbackQuery) -> None:
    """Reply to a press without words, which ends the progress sign on the button."""
    with contextlib.suppress(TelegramError):  # an old press takes no reply (BTN-B19)
        await query.answer()


async def _notice(bot: Bot, query: CallbackQuery, account: int, words: str) -> None:
    """Tell the person something about their press."""
    try:
        await query.answer(words, show_alert=True)
    except TelegramError:  # a late press takes no reply, so the chat is told
        with contextlib.suppress(TelegramError):
            await bot.send_message(account, words)

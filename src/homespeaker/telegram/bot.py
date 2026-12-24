"""The bot's program: it carries messages between Telegram and the smart agent.

It uses python-telegram-bot. An `Application` fetches the messages and gives each
to the first handler whose filter it passes, so the order in `add_handlers` matters.
The bot only makes requests to Telegram; nothing connects to it (TGB-B4).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import sys
from collections.abc import AsyncIterator, Callable
from datetime import datetime
from typing import Any

from telegram import Bot, LinkPreviewOptions, Message, Update
from telegram.constants import ChatAction, MessageLimit, PollingLimit
from telegram.error import BadRequest, ChatMigrated, Forbidden, InvalidToken, TelegramError
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    ContextTypes,
    Defaults,
    MessageHandler,
    TypeHandler,
    filters,
)

from homespeaker import agent, outbox
from homespeaker.agent_evaluation import PRICES
from homespeaker.brain.client import Incoming, Source, ask
from homespeaker.brain.messages import (
    COULD_NOT_ANSWER,
    COULD_NOT_FINISH,
    NOT_FINISHED,
    TASK_LEAD,
)
from homespeaker.clock import utc_now
from homespeaker.journal import Journal
from homespeaker.logs import withheld
from homespeaker.marked.answers import Finding, details_of
from homespeaker.marked.store import AnswerStore
from homespeaker.marked.store import tidied as answers_tidied
from homespeaker.reading.held import ReadExchange, Readings
from homespeaker.settings import Settings
from homespeaker.telegram.buttons import (
    QUOTING_LOGGERS,
    Presses,
    Send,
    conversation,
    send_answer,
)
from homespeaker.telegram.watch import Watch
from homespeaker.unanswered import Notes, Question, WayIn
from homespeaker.unanswered.store import new_case_id, tidied

SOURCE = "Telegram"
GREETING = "Hi! Write to me as you would talk to the speaker, for example about the next tram."
TEXT_ONLY = "I can only read text messages for now."
REJECTED = "Telegram rejected the token in TELEGRAM_BOT_TOKEN."

# How long the bot waits for the brain before the answer comes as `pending` (TGB-B24).
WAIT_SECONDS = 60.0
# How long after its last exchange a chat's conversation ends and is read (READ-B6).
CONVERSATION_QUIET_SECONDS = 30 * 60.0
# What the brain sends in place of a late answer that will not come. The changes that
# the run made may follow on further lines.
_NOTICES = (COULD_NOT_ANSWER, COULD_NOT_FINISH, NOT_FINISHED)

# How long Telegram holds a request open while there is no message.
_POLL_SECONDS = 50
# Telegram sends new messages and presses of buttons: no edits, no group events.
_UPDATES = ["message", "callback_query"]
_TYPING_SECONDS = 4.0
_OUTBOX_SECONDS = 1.0
_RETRY_SECONDS = 30.0
# How long a start waits before it asks again how many updates wait at Telegram.
_ASK_AGAIN_SECONDS = 5.0
# A later update can bring a sent message's words back: a reply or a pin holds the
# whole of an earlier message, a quote a part of it, and a press of a button the
# message above it. The pattern finds these fields as the library writes them, in a
# reply's JSON and in an update. The application's logger writes updates too.
_QUOTED_FIELD = re.compile(
    r"""\b(?:reply_to_message|pinned_message|quote|callback_query)['"]?[:=]"""
)
_UPDATE_LOGGERS = (*QUOTING_LOGGERS, "telegram.ext.Application")
# What a case calls a message that is not text, by the field of the message that is
# set. The first that is set counts: an animation is a document too.
_KINDS = {
    "animation": "animation",
    "voice": "voice message",
    "photo": "photo",
    "video": "video",
    "video_note": "video message",
    "audio": "audio file",
    "sticker": "sticker",
    "document": "document",
    "location": "location",
    "contact": "contact",
    "poll": "poll",
}

logger = logging.getLogger(__name__)

# The library's type has six parameters, for data this bot does not keep.
type App = Application[Any, Any, Any, Any, Any, Any]


class Backlog:
    """Counts down the updates that waited at Telegram when the bot started."""

    def __init__(self) -> None:
        self._to_come = 0
        self.fetched = asyncio.Event()  # set once all of them have come

    def expect(self, count: int) -> None:
        self._to_come = count
        if count == 0:
            self.fetched.set()

    async def handle(self, _: Update, __: ContextTypes.DEFAULT_TYPE) -> None:
        if self._to_come:
            self._to_come -= 1
            if self._to_come == 0:
                self.fetched.set()


class Chat:
    """Asks the brain about the texts of the approved accounts and sends what it says."""

    def __init__(
        self, settings: Settings, journal: Journal, notes: Notes, readings: Readings
    ) -> None:
        self._accounts = settings.telegram_accounts
        self._answers = AnswerStore(settings)
        self._presses = Presses(settings)
        self.backlog = Backlog()
        self._journal = journal
        self._notes = notes
        self._readings = readings
        # One question at a time in each chat, so that answers come in order.
        self._turns = {account: asyncio.Lock() for account in self._accounts}

    def add_handlers(self, app: App) -> None:
        approved = filters.ChatType.PRIVATE & filters.User(self._accounts)
        # Group -1 sees every update before the handler that does the work. Updates
        # come oldest first, so the first `count` of them are the ones that waited.
        app.add_handler(TypeHandler(Update, self.backlog.handle), group=-1)
        app.add_handler(MessageHandler(approved & filters.COMMAND, self.greet))
        app.add_handler(MessageHandler(approved & filters.TEXT, self.answer))
        # What Telegram itself writes about a chat, such as that a message was pinned.
        app.add_handler(MessageHandler(approved & filters.StatusUpdate.ALL, self.hint))
        app.add_handler(MessageHandler(approved, self.refuse))
        app.add_handler(MessageHandler(filters.ALL, self.ignore))
        # No pattern: the handler itself refuses data that no button holds (BTN-B16).
        app.add_handler(CallbackQueryHandler(self._presses.handle))
        app.add_error_handler(self.log_error)

    async def close(self) -> None:
        """Give up what still waits, as at a stop of the bot."""
        await self._presses.close()

    async def presses_done(self) -> None:
        """Wait until the presses dispatched so far are done."""
        await self._presses.dispatched_done()

    async def greet(self, update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await _message(update).reply_text(GREETING)

    async def hint(self, update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        """Answer a service message: nobody asked anything, so it is no case."""
        await _message(update).reply_text(TEXT_ONLY)

    async def refuse(self, update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        message = _message(update)
        try:
            await message.reply_text(TEXT_ONLY)
        finally:  # a case also when the hint cannot be sent
            await self._notes.note_message(_kind(message))

    async def ignore(self, update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        """Say nothing, so that a stranger does not learn whether anybody is there."""
        logger.info("Ignored a message from an account or a group that is not approved")

    async def answer(self, update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        message = _message(update)
        question = message.text or ""
        chat = conversation(message.chat_id)
        # From its arrival the text holds its conversation off from ending (READ-B6).
        token = self._readings.begin(chat, question)
        # Set once the token has its end: joined, or kept for a late answer.
        settled = False
        try:
            # In a private chat the chat's number is the account's.
            async with self._turns[message.chat_id]:
                asked_at = utc_now()
                async with _typing(message):
                    # It never raises for a failure: `reply.text` then says so to the person.
                    reply = await ask(
                        Incoming(question, chat, Source.TELEGRAM),
                        wait_seconds=WAIT_SECONDS,
                    )
                # The late answer of a pending reply joins when the outbox delivers it.
                settled = reply.pending
                if reply.pending:
                    self._readings.await_late(chat, token)
                # Only an answer can be marked: the text of a failed or pending reply is none.
                details = None
                if reply.failure is None and not reply.pending:
                    details = details_of(
                        asked_at=asked_at,
                        way_in=WayIn.TELEGRAM,
                        question=question,
                        earlier=[reply.earlier] if reply.earlier else [],
                        tool_calls=reply.tool_calls if reply.every_tool_call else None,
                        model_calls=reply.model_calls,
                    )
                sent = False
                undelivered: str | None = None
                try:
                    parts = _parts(reply.text)
                    kept_id = await send_answer(
                        lambda part, markup: message.reply_text(part, reply_markup=markup),
                        parts,
                        self._answers,
                        details,
                        chat,
                    )
                    sent = True
                    if details is not None and parts:  # Telegram took an answer (READ-B2)
                        said = _written(question, reply.text, asked_at, kept_id)
                        self._readings.join(chat, said, token)
                        settled = True
                except TelegramError as error:
                    undelivered = type(error).__name__
                    raise
                finally:
                    failure = reply.failure
                    # The brain writes the entry of a pending question when its run ends.
                    if not reply.pending:
                        await asyncio.to_thread(
                            self._journal.record,
                            SOURCE,
                            reply.model_calls,
                            failed_stage=failure.stage if failure else None,
                            cause=failure.kind if failure else None,
                        )
                    await self._notes.note(
                        Question(
                            way_in=WayIn.TELEGRAM,
                            question=message.text,
                            # The text of a failed or pending reply is not an answer.
                            answer=None if failure or reply.pending else reply.text,
                            tool_calls=reply.tool_calls,
                            every_tool_call=reply.every_tool_call,
                            earlier=reply.earlier,
                            failure=(failure.stage, failure.kind) if failure else None,
                            undelivered=undelivered,
                            sent=sent,
                            pending=reply.pending,
                        )
                    )
        finally:
            if not settled:  # a failure, a send that failed or a stop: nothing to read
                self._readings.release(chat, token)

    async def log_error(self, _: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        # The type only: a message could quote what was written (TGB-B12).
        logger.warning("Telegram: %s", type(context.error).__name__)


def _kind(message: Message) -> str:
    """The kind of a message that is not text. Nothing of its content is read."""
    return next(
        (kind for name, kind in _KINDS.items() if getattr(message, name)),
        "other message",
    )


def _parts(text: str) -> list[str]:
    """The text in pieces that Telegram takes as one message each.

    A piece of white space only is left out: Telegram refuses it as empty.
    """
    size = int(MessageLimit.MAX_TEXT_LENGTH)
    pieces = (text[start : start + size] for start in range(0, len(text), size))
    return [piece for piece in pieces if piece.strip()]


def _written(question: str, answer: str, asked_at: datetime, kept_id: str | None) -> ReadExchange:
    """An exchange of a chat, as it is held for the reading of its conversation."""
    return ReadExchange(
        question=question,
        answer=answer,
        spoken=False,
        interrupted=False,
        asked_at=asked_at,
        details=None,  # the answer is kept already, under `kept_id`
        kept_id=kept_id,
    )


def _finding_keeper(settings: Settings) -> Callable[[ReadExchange, Finding], None]:
    """How a reading keeps the finding of an answer of a chat."""
    store = AnswerStore(settings)

    def keep(exchange: ReadExchange, finding: Finding) -> None:
        if exchange.kept_id is not None:  # else the answer could not be kept
            store.add_finding(exchange.kept_id, finding)

    return keep


@contextlib.asynccontextmanager
async def _typing(message: Message) -> AsyncIterator[None]:
    """Show in the chat that the bot is at work. Telegram shows it for 5 seconds."""

    async def show() -> None:
        while True:
            with contextlib.suppress(TelegramError):  # only a sign
                await message.reply_chat_action(ChatAction.TYPING)
            await asyncio.sleep(_TYPING_SECONDS)

    showing = asyncio.create_task(show())
    try:
        yield
    finally:
        showing.cancel()


async def deliver(
    settings: Settings,
    bot: Bot,
    held: dict[int, float],
    answer_ids: dict[str, str],
    readings: Readings,
) -> None:
    """Send what waits in the outbox (TGB-B18).

    A late answer joins the conversation of its chat once Telegram has taken it.

    A message that Telegram refuses for good is dropped (OUT-B10). One that cannot
    be sent for the moment stays, and `held` notes for its chat's account number the
    event loop's time of the next try (OUT-B12). `answer_ids` holds by the file's
    name the id under which its answer is kept, so that every try uses the same one.
    """
    loop = asyncio.get_running_loop()
    began = loop.time()
    chats = {conversation(account): account for account in settings.telegram_accounts}
    answers = AnswerStore(settings)
    for file, message in outbox.waiting(settings):
        if message.conversation is None:
            account: int | None = settings.telegram_accounts[0]
        else:
            account = chats.get(message.conversation)
        if account is None:
            logger.warning("A message in the outbox is for a chat that is not approved")
            file.unlink(missing_ok=True)
            answer_ids.pop(file.name, None)
            continue
        # The chat waits, and so do its later messages, to keep their order (OUT-B6).
        if held.get(account, began) > began:
            continue
        answer_id = answer_ids.setdefault(file.name, new_case_id(utc_now()))
        parts = _parts(message.text)
        try:
            kept_id = await send_answer(
                _sender(bot, account),
                parts,
                answers,
                message.details,
                conversation(account),
                answer_id=answer_id,
            )
        # Before `TelegramError`: these are kinds of it. The library raises
        # `ChatMigrated` for a 400 that names the chat's new number.
        except (Forbidden, BadRequest, ChatMigrated) as error:
            file.unlink(missing_ok=True)
            answer_ids.pop(file.name, None)
            logger.warning(
                "Telegram refused a message of the outbox, which is dropped: %s",
                type(error).__name__,
            )
        except TelegramError as error:
            held[account] = loop.time() + _RETRY_SECONDS
            logger.warning("A message is not delivered yet: %s", type(error).__name__)
        else:
            file.unlink(missing_ok=True)
            answer_ids.pop(file.name, None)
            # Only the late answer to a written question has these details and no
            # lead of a background task. A reminder or a notice has none (READ-B3).
            details = message.details
            if details is None:
                # A notice says that a text of its chat gets no answer. One without a
                # conversation is about a spoken question.
                if message.conversation is not None and message.text.startswith(_NOTICES):
                    readings.give_up(message.conversation)
            elif (
                parts
                and details.way_in is WayIn.TELEGRAM
                and not message.text.startswith(TASK_LEAD)
            ):
                said = _written(details.question, message.text, details.asked_at, kept_id)
                readings.join(conversation(account), said)


def _sender(bot: Bot, account: int) -> Send:
    """How a part of a message of the outbox reaches the chat of an account."""
    return lambda part, markup: bot.send_message(account, part, reply_markup=markup)


async def _deliver_always(settings: Settings, bot: Bot, readings: Readings) -> None:
    """Look into the outbox again and again, keeping which chats wait for a next try."""
    held: dict[int, float] = {}
    answer_ids: dict[str, str] = {}
    while True:
        wait = _OUTBOX_SECONDS
        try:
            await deliver(settings, bot, held, answer_ids, readings)
        except OSError as error:  # a file of the outbox cannot be read or removed
            logger.warning("A message is not delivered yet: %s", type(error).__name__)
            wait = _RETRY_SECONDS
        await asyncio.sleep(wait)


async def _waiting_updates(bot: Bot) -> int:
    """How many updates wait at Telegram, asked until it answers."""
    while True:
        try:
            return (await bot.get_webhook_info()).pending_update_count
        except InvalidToken:  # asking again would not help
            raise
        except TelegramError as error:
            logger.warning("Telegram: %s", type(error).__name__)
        await asyncio.sleep(_ASK_AGAIN_SECONDS)


def _message(update: Update) -> Message:
    # (a `MessageHandler` gets a message, and `_UPDATES` asks for no edit)
    assert update.message is not None  # noqa: S101
    return update.message


def _quotes_nothing(record: logging.LogRecord) -> bool:
    return _QUOTED_FIELD.search(record.getMessage()) is None


def _withhold_quoted_messages() -> None:
    """Keep the library's lines about a message that quotes another out of the log.

    The quoted message can be the bot's own, which lists feature requests (FREQ-B19).
    """
    for name in _UPDATE_LOGGERS:
        # A logger keeps one copy of a filter, however often it is added.
        logging.getLogger(name).addFilter(_quotes_nothing)


def _builder(settings: Settings) -> ApplicationBuilder[Any, Any, Any, Any, Any, Any]:
    """The library's builder with the bot's token. Tests add a fake Telegram."""
    assert settings.telegram_bot_token is not None  # noqa: S101 (the command checks it)
    return ApplicationBuilder().token(settings.telegram_bot_token.get_secret_value())


def build(settings: Settings) -> App:
    """The bot, ready to run."""
    _withhold_quoted_messages()
    journal = Journal(settings)
    client = agent.make_client(settings)
    notes = Notes(settings, client, journal)
    readings = Readings(
        settings,
        client,
        journal,
        WayIn.TELEGRAM,
        CONVERSATION_QUIET_SECONDS,
        _finding_keeper(settings),
    )
    background: list[asyncio.Task[None]] = []
    chat = Chat(settings, journal, notes, readings)

    async def tidy_after_waiting_presses() -> None:
        # A press that waited may be for an answer that has grown old meanwhile, so
        # the old answers go only after it (MARK-B35).
        await chat.backlog.fetched.wait()
        await chat.presses_done()
        await asyncio.to_thread(AnswerStore(settings).tidy)

    async def start(app: App) -> None:
        # Asked before the library polls, so that all the waiting updates still count.
        chat.backlog.expect(await _waiting_updates(app.bot))

        async def send(text: str) -> None:
            # Alerts are for the owner, the first account of the list (TGB-B7).
            # The message about cases can be longer than Telegram takes as one.
            # It also quotes feature requests, which these loggers would write out.
            with withheld(*QUOTING_LOGGERS):
                for part in _parts(text):
                    await app.bot.send_message(settings.telegram_accounts[0], part)

        background.append(asyncio.create_task(Watch(settings, journal, send, now=utc_now).run()))
        background.append(asyncio.create_task(_deliver_always(settings, app.bot, readings)))
        background.append(asyncio.create_task(tidy_after_waiting_presses()))
        readings.start()

    async def stop(_: App) -> None:
        for task in background:
            task.cancel()
        await asyncio.gather(*background, return_exceptions=True)
        await chat.close()
        # The questions are all answered by now; their checks are dropped.
        await notes.close()
        # And the conversations they joined are dropped unread (READ-B22).
        await readings.close()

    # No link previews on any message: Telegram would open the link by itself, and a
    # link could carry words of a chat to whoever runs its page (TGB-B47). A default
    # covers every send. It is set here, not in `_builder`, which the tests replace.
    defaults = Defaults(link_preview_options=LinkPreviewOptions(is_disabled=True))
    # `concurrent_updates`: a long answer in one chat does not hold up the others.
    app = (
        _builder(settings)
        .defaults(defaults)
        .concurrent_updates(True)
        .post_init(start)
        .post_stop(stop)
        .build()
    )
    chat.add_handlers(app)
    return app


def run(settings: Settings) -> int:
    """Run the bot until SIGTERM or SIGINT, and return the exit code."""
    if settings.llm_model not in PRICES:
        logger.warning(
            "The price of %s is not known: the tokens of its calls count as costing nothing",
            settings.llm_model,
        )
    # The library takes the current event loop and closes it at the end.
    asyncio.set_event_loop(asyncio.new_event_loop())
    try:
        # -1: at the start, too, a network that is away is waited for.
        # Old cases and answers that nobody marked are deleted while the bot runs.
        with tidied(settings), answers_tidied(settings):
            build(settings).run_polling(
                timeout=_POLL_SECONDS, bootstrap_retries=-1, allowed_updates=_UPDATES
            )
    except InvalidToken:
        print(REJECTED, file=sys.stderr)
        return 1
    return 0


def list_accounts(settings: Settings) -> int:
    """Print the number and first name of each account that wrote to the bot lately.

    Telegram keeps a message for a day, until a running bot has fetched it.
    """
    _withhold_quoted_messages()

    async def fetch() -> tuple[Update, ...]:
        bot: Bot = _builder(settings).build().bot
        async with bot:
            return await bot.get_updates(allowed_updates=_UPDATES)

    try:
        updates = asyncio.run(fetch())
    except InvalidToken:
        print(REJECTED, file=sys.stderr)
        return 1
    except TelegramError as error:
        print(f"Telegram cannot be asked: {type(error).__name__}", file=sys.stderr)
        return 1
    # Of messages only: whoever pressed a button did not write.
    users = {
        update.message.from_user
        for update in updates
        if update.message and update.message.from_user
    }
    for user in sorted(users, key=lambda user: user.id):
        print(f"{user.id}  {user.first_name}")
    if len(updates) == PollingLimit.MAX_LIMIT:  # as many as one request gives
        print(
            "The list may miss accounts that wrote later: Telegram gives at most 100 waiting "
            "updates, messages and presses of buttons together. They leave it once the bot has "
            "fetched them, or after a day; then have the missing account write again and, with "
            "the bot stopped, list again."
        )
    if not users:
        print("Nobody wrote to the bot in the last day. Send it a message and try again.")
    return 0

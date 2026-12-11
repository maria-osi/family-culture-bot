import json
from collections.abc import Callable
from datetime import date, time
from http.client import RemoteDisconnected
from traceback import format_exception

import pytest

from family_culture_bot.application.answer_activity_question import (
    answer_activity_question,
)
from family_culture_bot.application.compose_chat_answer import ChatGuide
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    CulturalActivitySummary,
)
from family_culture_bot.application.find_family_profile import FamilyProfileSummary
from family_culture_bot.application.rich_message import RichMessage
from family_culture_bot.application.send_chat_guide import send_chat_guide
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
)
from family_culture_bot.presentation.telegram import telegram_updates
from family_culture_bot.presentation.telegram.telegram_updates import (
    MAX_MESSAGES_PER_MINUTE,
    MAX_QUESTION_LENGTH,
    TelegramTokenRejectedError,
    run_telegram_updates,
)

TOKEN = "987654:SECRET-token-value"
CHAT = 424242
OTHER_CHAT = 99


def ok(*updates: dict) -> tuple[int, bytes]:
    return 200, json.dumps({"ok": True, "result": list(updates)}).encode()


def message(
    update_id: int, text: str | None = "hola", chat: int = CHAT, **extra: object
) -> dict:
    body: dict = {"chat": {"id": chat}, **extra}
    if text is not None:
        body["text"] = text
    return {"update_id": update_id, "message": body}


def callback(
    update_id: int,
    data: object = "weekend_home",
    chat: int | None = CHAT,
    query_id: object = "cb-1",
) -> dict:
    query: dict = {"from": {"id": 777, "username": "persona-ficticia"}}
    if query_id is not None:
        query["id"] = query_id
    if data is not None:
        query["data"] = data
    if chat is not None:
        query["message"] = {"chat": {"id": chat}}
    return {"update_id": update_id, "callback_query": query}


class FakeTelegram:
    """Conexión falsa: cada petición consume un paso; al agotarlos, el bucle para."""

    def __init__(self, *steps: object) -> None:
        self.steps = list(steps)
        self.requests: list[dict] = []
        self.closed = 0
        self.read_limits: list[int | None] = []
        self._status = 200
        self._payload = b""

    def __call__(self) -> "FakeTelegram":
        return self

    def should_stop(self) -> bool:
        return len(self.requests) >= len(self.steps)

    def request(self, method, url, body, headers) -> None:
        self.requests.append(
            {
                "method": method,
                "url": url,
                "body": json.loads(body),
                "headers": headers,
            }
        )
        step = self.steps[len(self.requests) - 1]
        if callable(step):
            step = step()
        if isinstance(step, BaseException):
            raise step
        self._status, self._payload = step

    @property
    def status(self) -> int:
        return self._status

    def getresponse(self) -> "FakeTelegram":
        return self

    def read(self, amt: int | None = None) -> bytes:
        self.read_limits.append(amt)
        return self._payload

    def close(self) -> None:
        self.closed += 1


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)


class Harness:
    def __init__(self, *steps: object, answer_failure: BaseException | None = None):
        self.telegram = FakeTelegram(*steps)
        self.clock = Clock()
        self.answers: list[str] = []
        self.guides: list[ChatGuide] = []
        self.answer_failure = answer_failure

    def answer(self, question: str) -> None:
        self.answers.append(question)
        if self.answer_failure is not None:
            raise self.answer_failure

    def guide(self, guide: ChatGuide) -> None:
        self.guides.append(guide)

    def run(self) -> None:
        run_telegram_updates(
            self.answer,
            self.guide,
            token=TOKEN,
            chat_id=CHAT,
            connection_factory=self.telegram,
            monotonic=self.clock.monotonic,
            sleep=self.clock.sleep,
            should_stop=self.telegram.should_stop,
        )


def started(*steps: object, **options) -> Harness:
    """Arranque sin mensajes pendientes seguido de los pasos indicados."""
    return Harness(ok(), *steps, **options)


def test_discards_pending_updates_on_start() -> None:
    harness = Harness(ok(message(7, "vieja"), message(8, "otra")), ok())

    harness.run()

    first, second = harness.telegram.requests
    assert first["body"]["offset"] == -1
    assert first["body"]["timeout"] == 0
    assert second["body"]["offset"] == 9
    assert harness.answers == [] and harness.guides == []


def test_starts_at_offset_zero_without_pending_updates() -> None:
    harness = started(ok())

    harness.run()

    assert harness.telegram.requests[1]["body"]["offset"] == 0


def test_polls_with_long_polling_parameters() -> None:
    harness = started(ok())

    harness.run()

    poll = harness.telegram.requests[1]
    assert poll["method"] == "POST"
    assert poll["url"] == f"/bot{TOKEN}/getUpdates"
    assert poll["body"] == {
        "offset": 0,
        "timeout": 30,
        "allowed_updates": ["message", "callback_query"],
    }
    assert poll["headers"] == {"Content-Type": "application/json"}
    assert harness.telegram.closed == 2
    assert set(harness.telegram.read_limits) == {1024 * 1024}


def test_socket_timeout_is_longer_than_the_poll_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = {}

    class Recording:
        def __init__(self, host: str, *, timeout: float) -> None:
            captured.update(host=host, timeout=timeout)

    monkeypatch.setattr(telegram_updates, "HTTPSConnection", Recording)

    telegram_updates._open_telegram_connection()

    assert captured["host"] == "api.telegram.org"
    assert captured["timeout"] > 30


def test_offset_advances_after_each_update() -> None:
    harness = started(ok(message(10, "uno"), message(12, "dos")), ok())

    harness.run()

    assert harness.answers == ["uno", "dos"]
    assert harness.telegram.requests[2]["body"]["offset"] == 13


def test_ignores_other_chats() -> None:
    harness = started(
        ok(
            message(1, "hola", chat=OTHER_CHAT),
            message(2, None, chat=OTHER_CHAT),
            message(3, "/start", chat=OTHER_CHAT),
        ),
        ok(),
    )

    harness.run()

    assert harness.answers == [] and harness.guides == []
    assert harness.telegram.requests[2]["body"]["offset"] == 4


def test_other_chats_do_not_use_the_rate_limit() -> None:
    noise = [message(n, "ruido", chat=OTHER_CHAT) for n in range(1, 21)]
    harness = started(ok(*noise, message(30, "mia")))

    harness.run()

    assert harness.answers == ["mia"]
    assert harness.guides == []


@pytest.mark.parametrize(
    "update",
    [
        {"update_id": 5, "edited_message": {"chat": {"id": CHAT}, "text": "x"}},
        {"update_id": 5, "channel_post": {"chat": {"id": CHAT}, "text": "x"}},
        {"update_id": 5, "callback_query": {"id": "1"}},
        {"update_id": 5, "message": "no es un objeto"},
        {"update_id": 5, "message": {"text": "sin chat"}},
        {"update_id": 5, "message": {"chat": {"id": str(CHAT)}, "text": "id texto"}},
        {"update_id": 5, "message": {"chat": {"id": True}, "text": "bool"}},
    ],
)
def test_updates_without_authorised_message_are_acknowledged_and_ignored(
    update: dict,
) -> None:
    harness = started(ok(update), ok())

    harness.run()

    assert harness.answers == [] and harness.guides == []
    assert harness.telegram.requests[2]["body"]["offset"] == 6


def test_updates_without_valid_id_are_skipped() -> None:
    harness = started(
        ok({"message": {"chat": {"id": CHAT}, "text": "sin id"}}, message(4, "ok")),
        ok(),
    )

    harness.run()

    assert harness.answers == ["ok"]


@pytest.mark.parametrize(
    "extra",
    [
        {"photo": [{"file_id": "x"}]},
        {"voice": {"file_id": "x"}},
        {"sticker": {"file_id": "x"}},
        {"document": {"file_id": "x"}},
    ],
)
def test_non_text_message_gets_text_only_guide(extra: dict) -> None:
    harness = started(ok(message(1, None, **extra)))

    harness.run()

    assert harness.guides == [ChatGuide.TEXT_ONLY]
    assert harness.answers == []


def test_non_string_text_gets_text_only_guide() -> None:
    update = {"update_id": 1, "message": {"chat": {"id": CHAT}, "text": 42}}
    harness = started(ok(update))

    harness.run()

    assert harness.guides == [ChatGuide.TEXT_ONLY]


@pytest.mark.parametrize(
    "text", ["/start", "/help", "/help@family_bot", "/otra cosa", "  /start  ", "/"]
)
def test_commands_get_help(text: str) -> None:
    harness = started(ok(message(1, text)))

    harness.run()

    assert harness.guides == [ChatGuide.HELP]
    assert harness.answers == []


def test_long_question_gets_too_long_guide() -> None:
    long_text = "a" * (MAX_QUESTION_LENGTH + 1)
    harness = started(ok(message(1, long_text), message(2, f"  {long_text}  ")))

    harness.run()

    assert harness.guides == [ChatGuide.TOO_LONG, ChatGuide.TOO_LONG]
    assert harness.answers == []


def test_question_of_exact_limit_is_answered_stripped() -> None:
    exact = "a" * MAX_QUESTION_LENGTH
    harness = started(ok(message(1, f"  {exact}\n")))

    harness.run()

    assert harness.answers == [exact]
    assert harness.guides == []


def test_rate_limit_warns_once_and_recovers() -> None:
    batch = [message(n, f"pregunta {n}") for n in range(1, MAX_MESSAGES_PER_MINUTE + 3)]
    harness = started(ok(*batch))

    def advance() -> tuple[int, bytes]:
        harness.clock.now += 60
        return ok(message(50, "despues"))

    harness.telegram.steps.append(advance)
    harness.run()

    assert harness.answers == [f"pregunta {n}" for n in range(1, 6)] + ["despues"]
    assert harness.guides == [ChatGuide.RATE_LIMITED]


def test_rate_limit_window_slides() -> None:
    harness = started(
        ok(*[message(n) for n in range(1, 6)]),
        lambda: _advance(harness, 59.0, ok(message(10, "tarde"))),
        lambda: _advance(harness, 1.0, ok(message(11, "ahora"))),
    )

    harness.run()

    assert harness.answers.count("hola") == 5
    assert "tarde" not in harness.answers
    assert "ahora" in harness.answers
    assert harness.guides == [ChatGuide.RATE_LIMITED]


def _advance(harness: Harness, seconds: float, result: object) -> object:
    harness.clock.now += seconds
    return result


def test_rate_limited_messages_are_not_interpreted() -> None:
    harness = started(
        ok(*[message(n, "/start") for n in range(1, 8)]),
    )

    harness.run()

    assert harness.guides == [ChatGuide.HELP] * 5 + [ChatGuide.RATE_LIMITED]


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(OSError(f"fallo {TOKEN}"), id="network"),
        pytest.param(RemoteDisconnected(TOKEN), id="http"),
        pytest.param((409, b'{"ok": false}'), id="conflict"),
        pytest.param((500, b""), id="server-error"),
        pytest.param((502, b"<html>"), id="bad-gateway"),
        pytest.param((200, b"no es json"), id="invalid-json"),
        pytest.param((200, b'{"ok": false}'), id="not-ok"),
        pytest.param((200, b'{"ok": true, "result": 3}'), id="bad-result"),
        pytest.param((200, b"[1]"), id="not-object"),
    ],
)
def test_transient_failures_back_off_and_retry(failure: object) -> None:
    harness = started(failure, failure, failure, ok(message(1, "sigue")))

    harness.run()

    assert harness.clock.sleeps == [1.0, 2.0, 4.0]
    assert harness.answers == ["sigue"]


def test_backoff_is_capped_and_resets_after_success() -> None:
    failure = OSError("red")
    harness = started(*[failure] * 9, ok(), failure, failure, ok(message(1, "listo")))

    harness.run()

    assert harness.clock.sleeps == [
        1.0,
        2.0,
        4.0,
        8.0,
        16.0,
        32.0,
        60.0,
        60.0,
        60.0,
        1.0,
        2.0,
    ]
    assert harness.answers == ["listo"]


def test_startup_failures_back_off_before_discarding() -> None:
    harness = Harness(OSError("red"), (500, b""), ok(message(3, "vieja")), ok())

    harness.run()

    assert harness.clock.sleeps == [1.0, 2.0]
    assert harness.telegram.requests[3]["body"]["offset"] == 4
    assert harness.answers == []


@pytest.mark.parametrize(
    ("retry_after", "expected"), [(7, 7.0), (2.5, 2.5), (500, 60.0), (-3, 0.0)]
)
def test_rate_limit_response_uses_retry_after_with_cap(
    retry_after: float, expected: float
) -> None:
    payload = json.dumps({"ok": False, "parameters": {"retry_after": retry_after}})
    harness = started((429, payload.encode()), ok())

    harness.run()

    assert harness.clock.sleeps == [expected]


@pytest.mark.parametrize(
    "payload",
    [b"", b"no json", b'{"parameters": []}', b'{"parameters": {"retry_after": "x"}}'],
)
def test_rate_limit_response_without_retry_after_uses_backoff(payload: bytes) -> None:
    harness = started((429, payload), (429, payload), ok())

    harness.run()

    assert harness.clock.sleeps == [1.0, 2.0]


@pytest.mark.parametrize("status", [401, 404])
@pytest.mark.parametrize("phase", ["start", "poll"])
def test_rejected_token_raises(status: int, phase: str) -> None:
    rejected = (status, b'{"ok": false, "description": "Unauthorized"}')
    harness = Harness(rejected) if phase == "start" else started(rejected)

    with pytest.raises(TelegramTokenRejectedError) as raised:
        harness.run()

    rendered = "".join(format_exception(raised.value))
    assert "TELEGRAM_BOT_TOKEN" in str(raised.value)
    assert TOKEN not in rendered
    assert harness.clock.sleeps == []


def test_errors_do_not_contain_token(capsys: pytest.CaptureFixture[str]) -> None:
    harness = started(
        OSError(f"fallo con {TOKEN}"),
        ok(message(1, "pregunta", chat=CHAT)),
    )
    harness.answer_failure = RuntimeError("fallo inesperado")

    with pytest.raises(RuntimeError) as raised:
        harness.run()

    captured = capsys.readouterr()
    assert TOKEN not in captured.out + captured.err
    assert TOKEN not in "".join(format_exception(raised.value))
    assert str(CHAT) not in captured.out + captured.err


def test_delivery_failure_keeps_polling() -> None:
    harness = started(ok(message(1, "uno"), message(2, "dos")), ok(message(3, "tres")))
    harness.answer_failure = MessageDeliveryError()

    harness.run()

    assert harness.answers == ["uno", "dos", "tres"]


def test_delivery_failure_of_a_guide_keeps_polling() -> None:
    harness = started(ok(message(1, "/start"), message(2, "pregunta")))

    def failing_guide(guide: ChatGuide) -> None:
        raise MessageDeliveryError

    harness.guide = failing_guide  # type: ignore[method-assign]
    harness.run()

    assert harness.answers == ["pregunta"]


def test_unexpected_answer_failure_propagates() -> None:
    harness = started(ok(message(1, "pregunta")))
    harness.answer_failure = ValueError("fallo")

    with pytest.raises(ValueError):
        harness.run()


def test_stops_before_polling_when_asked() -> None:
    harness = started(ok())
    stopped = True

    run_telegram_updates(
        harness.answer,
        harness.guide,
        token=TOKEN,
        chat_id=CHAT,
        connection_factory=harness.telegram,
        monotonic=harness.clock.monotonic,
        sleep=harness.clock.sleep,
        should_stop=lambda: stopped,
    )

    assert harness.telegram.requests == []


def test_sleep_gets_a_chance_to_stop_the_loop() -> None:
    stop: list[bool] = []
    telegram = FakeTelegram(OSError("red"), OSError("red"), OSError("red"))

    def sleep(seconds: float) -> None:
        stop.append(True)

    run_telegram_updates(
        lambda question: None,
        lambda guide: None,
        token=TOKEN,
        chat_id=CHAT,
        connection_factory=telegram,
        monotonic=lambda: 0.0,
        sleep=sleep,
        should_stop=lambda: bool(stop),
    )

    assert len(telegram.requests) == 1


class SentMessages:
    def __init__(self) -> None:
        self.messages: list[RichMessage] = []

    def send_message(self, message: RichMessage) -> None:
        self.messages.append(message)


class AgendaSource:
    def __init__(self) -> None:
        self.calls = 0

    def find_cultural_activities(self) -> ActivitySearchResult:
        self.calls += 1
        return ActivitySearchResult(
            (
                CulturalActivitySummary(
                    title="Taller ficticio",
                    venue="Centro cultural de ejemplo",
                    area="Hortaleza",
                    start_date=date(2026, 12, 10),
                    start_time=time(10),
                    source="Ayuntamiento de Madrid",
                    source_url="https://www.madrid.es/taller-ficticio",
                ),
            ),
            0,
        )


def test_question_travels_from_updates_to_the_answer(
    capsys: pytest.CaptureFixture[str],
) -> None:
    interpreter = LocalQueryInterpreter(AreaMap({"Hortaleza": ("Valdebebas",)}))
    source = AgendaSource()
    sender = SentMessages()
    profile = FamilyProfileSummary(display_name="Titular ficticio")
    harness = started(
        ok(
            message(1, "¿Hay algo en Valdebebas este jueves?"),
            message(2, "¿Hay algo en Narnia hoy?"),
            message(3, "/help"),
            message(4, "hola", chat=OTHER_CHAT),
        )
    )

    def answer(question: str) -> object:
        return answer_activity_question(
            question,
            interpreter=interpreter,
            source=source,
            sender=sender,
            profile=profile,
            today=date(2026, 12, 7),
        )

    run_telegram_updates(
        answer,
        lambda guide: send_chat_guide(guide, sender=sender),
        token=TOKEN,
        chat_id=CHAT,
        connection_factory=harness.telegram,
        monotonic=harness.clock.monotonic,
        sleep=harness.clock.sleep,
        should_stop=harness.telegram.should_stop,
    )

    texts = [message.plain_text for message in sender.messages]
    assert len(texts) == 3
    assert texts[0].startswith("Actividades del jueves 10 de diciembre:")
    assert "Taller ficticio" in texts[0]
    assert "zona" in texts[1]
    assert "Cómo preguntar" in texts[2]
    assert source.calls == 1
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
    sent = repr(sender.messages)
    for private in ("Narnia", "Valdebebas", TOKEN, str(CHAT)):
        assert private not in sent


WEEKEND_QUESTION = "Este finde en mi zona"


def acknowledgements(harness: Harness) -> list[dict]:
    return [
        request
        for request in harness.telegram.requests
        if request["url"].endswith("/answerCallbackQuery")
    ]


def test_authorised_callback_is_acknowledged_and_answered_as_question() -> None:
    harness = started(ok(callback(1, "weekend_home")), ok(), ok())

    harness.run()

    assert harness.answers == [WEEKEND_QUESTION]
    assert harness.guides == []
    (ack,) = acknowledgements(harness)
    assert ack["method"] == "POST"
    assert ack["url"] == f"/bot{TOKEN}/answerCallbackQuery"
    assert ack["body"] == {"callback_query_id": "cb-1"}
    assert ack["headers"] == {"Content-Type": "application/json"}
    assert harness.telegram.requests[3]["body"]["offset"] == 2


@pytest.mark.parametrize(
    ("key", "question"),
    [
        ("weekend_home", "Este finde en mi zona"),
        ("tomorrow_home", "Mañana en mi zona"),
        ("this_week_home", "Esta semana en mi zona"),
        ("next_week_home", "La semana que viene en mi zona"),
    ],
)
def test_each_catalogue_key_is_answered_with_its_question(
    key: str, question: str
) -> None:
    harness = started(ok(callback(1, key)), ok())

    harness.run()

    assert harness.answers == [question]


def test_callback_from_other_chat_is_ignored_without_ack() -> None:
    harness = started(
        ok(
            callback(1, chat=OTHER_CHAT),
            callback(2, chat=None),
            callback(3, "/start", chat=OTHER_CHAT),
        ),
        ok(),
    )

    harness.run()

    assert harness.answers == [] and harness.guides == []
    assert acknowledgements(harness) == []
    assert harness.telegram.requests[2]["body"]["offset"] == 4


def test_callbacks_from_other_chats_do_not_use_the_rate_limit() -> None:
    noise = [callback(n, chat=OTHER_CHAT) for n in range(1, 21)]
    harness = started(ok(*noise, message(30, "mia")))

    harness.run()

    assert harness.answers == ["mia"]
    assert harness.guides == []


def test_callbacks_share_the_rate_limit() -> None:
    batch = [message(n, f"pregunta {n}") for n in range(1, 6)]
    harness = started(
        ok(*batch, callback(6, query_id="avisa"), callback(7, query_id="descarta")),
        ok(),
        lambda: _advance(
            harness, 60.0, ok(callback(8, "tomorrow_home", query_id="ok"))
        ),
        ok(),
    )

    harness.run()

    assert harness.guides == [ChatGuide.RATE_LIMITED]
    assert harness.answers == [f"pregunta {n}" for n in range(1, 6)] + [
        "Mañana en mi zona"
    ]
    assert [ack["body"]["callback_query_id"] for ack in acknowledgements(harness)] == [
        "avisa",
        "ok",
    ]


def test_messages_and_callbacks_count_in_the_same_window() -> None:
    first = [callback(n, query_id=f"cb-{n}") for n in range(1, 6)]
    harness = started(ok(*first, message(6, "mensaje")), *[ok()] * 5)

    harness.run()

    assert len(harness.answers) == 5
    assert harness.guides == [ChatGuide.RATE_LIMITED]
    assert len(acknowledgements(harness)) == 5


@pytest.mark.parametrize(
    "data", ["desconocida", "WEEKEND_HOME", "", "/start", 42, None, ["weekend_home"]]
)
def test_unknown_callback_key_gets_help(data: object) -> None:
    harness = started(ok(callback(1, data)), ok())

    harness.run()

    assert harness.guides == [ChatGuide.HELP]
    assert harness.answers == []
    assert len(acknowledgements(harness)) == 1


def test_callback_without_id_is_answered_without_ack() -> None:
    harness = started(ok(callback(1, "tomorrow_home", query_id=None)))

    harness.run()

    assert harness.answers == ["Mañana en mi zona"]
    assert acknowledgements(harness) == []


def test_callback_with_non_text_id_is_answered_without_ack() -> None:
    harness = started(ok(callback(1, "tomorrow_home", query_id=5)))

    harness.run()

    assert harness.answers == ["Mañana en mi zona"]
    assert acknowledgements(harness) == []


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(OSError(f"fallo {TOKEN}"), id="network"),
        pytest.param(RemoteDisconnected(TOKEN), id="http"),
        pytest.param((500, b""), id="server-error"),
        pytest.param((200, b"no es json"), id="invalid-body"),
        pytest.param((429, b'{"ok": false}'), id="rate-limited"),
    ],
)
def test_failed_acknowledgement_is_not_retried_and_the_question_is_answered(
    failure: object,
) -> None:
    harness = started(ok(callback(1)), failure, ok())

    harness.run()

    assert harness.answers == [WEEKEND_QUESTION]
    assert len(acknowledgements(harness)) == 1
    assert harness.clock.sleeps == []
    assert harness.telegram.requests[3]["body"]["offset"] == 2


def test_delivery_failure_on_a_callback_keeps_polling() -> None:
    harness = started(
        ok(callback(1, query_id="a"), callback(2, "tomorrow_home", query_id="b")),
        ok(),
        ok(),
        ok(),
    )
    harness.answer_failure = MessageDeliveryError()

    harness.run()

    assert harness.answers == [WEEKEND_QUESTION, "Mañana en mi zona"]
    assert len(acknowledgements(harness)) == 2


def test_delivery_failure_of_a_callback_guide_keeps_polling() -> None:
    harness = started(
        ok(callback(1, "desconocida"), message(2, "pregunta")), ok(), ok()
    )

    def failing_guide(guide: ChatGuide) -> None:
        raise MessageDeliveryError

    harness.guide = failing_guide  # type: ignore[method-assign]
    harness.run()

    assert harness.answers == ["pregunta"]


@pytest.mark.parametrize(
    "update",
    [
        {"update_id": 5, "callback_query": "no es un objeto"},
        {"update_id": 5, "callback_query": {"id": "1", "message": "no es objeto"}},
        {"update_id": 5, "callback_query": {"id": "1", "message": {"text": "x"}}},
        {
            "update_id": 5,
            "callback_query": {
                "id": "1",
                "data": "weekend_home",
                "message": {"chat": {"id": str(CHAT)}},
            },
        },
        {
            "update_id": 5,
            "callback_query": {
                "id": "1",
                "data": "weekend_home",
                "message": {"chat": {"id": True}},
            },
        },
        {"update_id": 5, "inline_query": {"id": "1"}},
    ],
)
def test_invalid_callbacks_are_ignored_and_the_offset_advances(update: dict) -> None:
    harness = started(ok(update), ok())

    harness.run()

    assert harness.answers == [] and harness.guides == []
    assert acknowledgements(harness) == []
    assert harness.telegram.requests[2]["body"]["offset"] == 6


def test_callback_handling_writes_nothing_to_output(
    capsys: pytest.CaptureFixture[str],
) -> None:
    harness = started(
        ok(callback(1, "secreta-clave", query_id="id-privado"), callback(2)),
        OSError(f"fallo {TOKEN}"),
        ok(),
        ok(),
    )

    harness.run()

    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
    assert harness.guides == [ChatGuide.HELP]
    assert harness.answers == [WEEKEND_QUESTION]


Step = Callable[[], object]

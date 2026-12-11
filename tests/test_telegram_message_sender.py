import json
import re
from http.client import RemoteDisconnected

import pytest

from family_culture_bot.application.rich_message import (
    MessageButton,
    RichMessage,
    TextSpan,
)
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)
from family_culture_bot.infrastructure.telegram.telegram_message_sender import (
    TelegramMessageSender,
)

TOKEN = "123456:SECRET-token-value"
CHAT_ID = 424242
TEXT = RichMessage((TextSpan("Resumen ficticio del fin de semana"),))
OK = json.dumps({"ok": True, "result": {}}).encode()


class FakeResponse:
    def __init__(self, status: int, payload: bytes) -> None:
        self.status = status
        self._payload = payload

    def read(self, amt: int | None = None) -> bytes:
        return self._payload if amt is None else self._payload[:amt]


class FakeConnection:
    def __init__(self, script: "FakeTelegram", step: object) -> None:
        self._script = script
        self._step = step
        self.closed = False

    def request(self, method, url, body, headers) -> None:
        self._script.requests.append(
            {"method": method, "url": url, "body": body, "headers": headers}
        )
        if isinstance(self._step, BaseException) and not isinstance(
            self._step, _AtResponse
        ):
            raise self._step

    def getresponse(self) -> FakeResponse:
        if isinstance(self._step, _AtResponse):
            raise self._step.error
        status, payload = self._step
        return FakeResponse(status, payload)

    def close(self) -> None:
        self.closed = True
        self._script.closed += 1


class _AtResponse(Exception):
    def __init__(self, error: BaseException) -> None:
        self.error = error


class FakeTelegram:
    def __init__(self, *steps: object) -> None:
        self._steps = list(steps)
        self.requests: list[dict] = []
        self.closed = 0
        self.connections = 0

    def __call__(self) -> FakeConnection:
        self.connections += 1
        return FakeConnection(self, self._steps.pop(0))


def make_sender(telegram: FakeTelegram, sleeps: list[float]) -> TelegramMessageSender:
    return TelegramMessageSender(
        TOKEN, CHAT_ID, connection_factory=telegram, sleep=sleeps.append
    )


def test_sends_only_to_configured_private_chat():
    telegram = FakeTelegram((200, OK))
    sleeps: list[float] = []

    make_sender(telegram, sleeps).send_message(TEXT)

    assert len(telegram.requests) == 1
    request = telegram.requests[0]
    assert request["method"] == "POST"
    assert request["url"] == f"/bot{TOKEN}/sendMessage"
    assert json.loads(request["body"])["chat_id"] == CHAT_ID
    assert telegram.closed == 1
    assert sleeps == []


@pytest.mark.parametrize("chat_id", [0, -1, -100123, "42", 4.2, True, None])
def test_rejects_non_private_chat(chat_id):
    with pytest.raises(ValueError) as error:
        TelegramMessageSender(
            TOKEN, chat_id, connection_factory=FakeTelegram(), sleep=lambda _: None
        )

    assert TOKEN not in str(error.value)


@pytest.mark.parametrize("token", ["", "   "])
def test_rejects_empty_token(token):
    with pytest.raises(ValueError):
        TelegramMessageSender(
            token, CHAT_ID, connection_factory=FakeTelegram(), sleep=lambda _: None
        )


def test_request_contains_only_text_and_chat():
    telegram = FakeTelegram((200, OK))

    make_sender(telegram, []).send_message(TEXT)

    body = json.loads(telegram.requests[0]["body"])
    assert body["text"] == "Resumen ficticio del fin de semana"
    assert body["chat_id"] == CHAT_ID
    assert set(body) <= {"chat_id", "text", "parse_mode", "disable_web_page_preview"}
    assert "reply_markup" not in body
    assert body["parse_mode"] == "HTML"
    assert body.get("disable_web_page_preview") is True
    assert set(telegram.requests[0]["headers"]) == {"Content-Type"}


def test_retries_transient_errors_with_limit():
    telegram = FakeTelegram(
        ConnectionResetError("boom"),
        (500, b"{}"),
        (503, b"{}"),
        (200, OK),
    )
    sleeps: list[float] = []

    with pytest.raises(MessageDeliveryError):
        make_sender(telegram, sleeps).send_message(TEXT)

    assert telegram.connections == 3
    assert sleeps == [1.0, 2.0]
    assert telegram.closed == 3


def test_transient_error_then_success_confirms():
    telegram = FakeTelegram(
        _AtResponse(RemoteDisconnected("cortado")), (502, b""), (200, OK)
    )
    sleeps: list[float] = []

    make_sender(telegram, sleeps).send_message(TEXT)

    assert telegram.connections == 3
    assert sleeps == [1.0, 2.0]
    assert telegram.closed == 3


def test_rate_limit_respects_retry_after():
    limited = json.dumps({"ok": False, "parameters": {"retry_after": 7}}).encode()
    telegram = FakeTelegram((429, limited), (200, OK))
    sleeps: list[float] = []

    make_sender(telegram, sleeps).send_message(TEXT)

    assert sleeps == [7.0]


def test_retry_after_is_capped():
    limited = json.dumps({"ok": False, "parameters": {"retry_after": 3600}}).encode()
    telegram = FakeTelegram((429, limited), (200, OK))
    sleeps: list[float] = []

    make_sender(telegram, sleeps).send_message(TEXT)

    assert sleeps == [60.0]


def test_rate_limit_without_retry_after_uses_backoff():
    telegram = FakeTelegram((429, b"no es json"), (200, OK))
    sleeps: list[float] = []

    make_sender(telegram, sleeps).send_message(TEXT)

    assert sleeps == [1.0]


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_permanent_error_is_not_retried(status):
    telegram = FakeTelegram((status, b'{"ok": false}'), (200, OK))
    sleeps: list[float] = []

    with pytest.raises(MessageDeliveryError):
        make_sender(telegram, sleeps).send_message(TEXT)

    assert telegram.connections == 1
    assert sleeps == []
    assert telegram.closed == 1


@pytest.mark.parametrize(
    "steps",
    [
        [ConnectionRefusedError(f"fallo con {TOKEN}")] * 3,
        [(500, f"error {TOKEN} {CHAT_ID}".encode())] * 3,
        [(429, TOKEN.encode())] * 3,
        [(403, f"{TOKEN} {TEXT.plain_text}".encode())],
        [(200, TOKEN.encode())],
    ],
)
def test_errors_do_not_leak_token(steps):
    telegram = FakeTelegram(*steps)

    with pytest.raises(MessageDeliveryError) as error:
        make_sender(telegram, []).send_message(TEXT)

    exception = error.value
    shown = " ".join(
        [str(exception), repr(exception), repr(exception.args)]
        + [repr(value) for value in vars(exception).values()]
    )
    for secret in (TOKEN, str(CHAT_ID), TEXT.plain_text, "SECRET"):
        assert secret not in shown
    assert exception.__cause__ is None
    assert exception.__suppress_context__ is True or exception.__context__ is None


@pytest.mark.parametrize(
    "payload",
    [b'{"ok": false}', b"<html>no json</html>", b"", b"[1, 2]", b'{"ok": "yes"}'],
)
def test_ok_false_is_unconfirmed(payload):
    telegram = FakeTelegram((200, payload), (200, OK))
    sleeps: list[float] = []

    with pytest.raises(MessageDeliveryError):
        make_sender(telegram, sleeps).send_message(TEXT)

    assert telegram.connections == 1
    assert sleeps == []


def sent_text(message: RichMessage) -> str:
    telegram = FakeTelegram((200, OK))
    make_sender(telegram, []).send_message(message)
    return json.loads(telegram.requests[0]["body"])["text"]


def test_request_body_has_html_parse_mode():
    telegram = FakeTelegram((200, OK))

    make_sender(telegram, []).send_message(TEXT)

    assert json.loads(telegram.requests[0]["body"]) == {
        "chat_id": CHAT_ID,
        "text": "Resumen ficticio del fin de semana",
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }


def test_buttons_become_inline_keyboard():
    telegram = FakeTelegram((200, OK))
    message = RichMessage(
        TEXT.spans,
        (MessageButton("Primera", "first_key"), MessageButton("Segunda", "second")),
    )

    make_sender(telegram, []).send_message(message)

    body = json.loads(telegram.requests[0]["body"])
    assert body["reply_markup"] == {
        "inline_keyboard": [
            [{"text": "Primera", "callback_data": "first_key"}],
            [{"text": "Segunda", "callback_data": "second"}],
        ]
    }
    assert body["text"] == "Resumen ficticio del fin de semana"


def test_message_without_buttons_has_no_reply_markup():
    telegram = FakeTelegram((200, OK))

    make_sender(telegram, []).send_message(TEXT)

    assert "reply_markup" not in json.loads(telegram.requests[0]["body"])


def test_link_span_becomes_anchor():
    url = "https://www.madrid.es/a/b?x=1&y=2"
    message = RichMessage(
        (
            TextSpan("Titulo", bold=True),
            TextSpan("\n🔗 "),
            TextSpan("Más información", url=url),
        )
    )

    text = sent_text(message)

    assert text == (
        '<b>Titulo</b>\n🔗 <a href="https://www.madrid.es/a/b?x=1&amp;y=2">'
        "Más información</a>"
    )
    assert message.plain_text == "Titulo\n🔗 Más información"


def test_special_characters_are_escaped():
    hostile = '<script>alert("x")</script> & <b>falso</b>'
    url = 'https://x.es/a"onmouseover="x&q=<1>'
    message = RichMessage(
        (
            TextSpan(hostile, bold=True),
            TextSpan(hostile),
            TextSpan("enlace <i>", url=url),
        )
    )

    text = sent_text(message)

    assert "<script" not in text and "<i>" not in text and "<1>" not in text
    assert "&lt;script&gt;" in text
    assert "&amp; &lt;b&gt;falso&lt;/b&gt;" in text
    assert "alert(&quot;x&quot;)" in text
    assert text.count("&quot;x&quot;") >= 2
    assert '"' not in re.sub(r'<a href="[^"]*">', "<a>", text)
    assert '<a href="https://x.es/a&quot;onmouseover=&quot;x&amp;q=&lt;1&gt;">' in text
    assert text.count("<b>") == 1 and text.count("</b>") == 1
    assert text.count("<a ") == 1 and text.count("</a>") == 1
    assert "&amp;amp;" not in text


def test_non_http_urls_are_not_linked():
    for url in ("javascript:alert(1)", "ftp://x.es/a", "tg://resolve?domain=x"):
        text = sent_text(RichMessage((TextSpan("etiqueta", url=url),)))

        assert text == "etiqueta"


def test_plain_message_has_no_tags():
    text = sent_text(RichMessage((TextSpan("Sin novedades esta semana."),)))

    assert text == "Sin novedades esta semana."
    assert "<" not in text


def test_empty_spans_produce_no_markup():
    text = sent_text(
        RichMessage((TextSpan("", bold=True), TextSpan("", url="https://x.es/")))
    )

    assert text == ""


def test_client_error_is_not_retried_nor_resent_as_plain_text():
    telegram = FakeTelegram((400, b'{"ok": false, "description": "can\'t parse"}'))
    sleeps: list[float] = []

    with pytest.raises(MessageDeliveryError) as error:
        make_sender(telegram, sleeps).send_message(
            RichMessage((TextSpan("t", bold=True),))
        )

    assert len(telegram.requests) == 1
    assert sleeps == []
    assert TOKEN not in str(error.value)

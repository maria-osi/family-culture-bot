import json
from collections.abc import Callable
from http import HTTPStatus
from http.client import HTTPException, HTTPSConnection
from typing import Protocol

from family_culture_bot.application.rich_message import RichMessage, TextSpan
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)

_HOST = "api.telegram.org"
_TIMEOUT_SECONDS = 10
_MAX_RESPONSE_BYTES = 64 * 1024
_MAX_ATTEMPTS = 3
_BACKOFF_SECONDS = (1.0, 2.0)
_MAX_RETRY_AFTER_SECONDS = 60.0
_ALLOWED_SCHEMES = ("http://", "https://")


def _escape_text(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _translate_span(span: TextSpan) -> str:
    if not span.text:
        return ""
    html = _escape_text(span.text)
    if span.url is not None and span.url.lower().startswith(_ALLOWED_SCHEMES):
        href = _escape_text(span.url)
        html = f'<a href="{href}">{html}</a>'
    if span.bold:
        html = f"<b>{html}</b>"
    return html


def translate_to_telegram_html(message: RichMessage) -> str:
    return "".join(_translate_span(span) for span in message.spans)


class _Response(Protocol):
    status: int

    def read(self, amt: int | None = None) -> bytes: ...


class _Connection(Protocol):
    def request(
        self, method: str, url: str, body: bytes, headers: dict[str, str]
    ) -> None: ...

    def getresponse(self) -> _Response: ...

    def close(self) -> None: ...


def _open_telegram_connection() -> _Connection:
    return HTTPSConnection(_HOST, timeout=_TIMEOUT_SECONDS)  # type: ignore[return-value]


class _TransientError(Exception):
    def __init__(self, retry_after: float | None = None) -> None:
        super().__init__()
        self.retry_after = retry_after


class TelegramMessageSender:
    def __init__(
        self,
        token: str,
        chat_id: int,
        *,
        connection_factory: Callable[[], _Connection] = _open_telegram_connection,
        sleep: Callable[[float], None],
    ) -> None:
        if not isinstance(token, str) or not token.strip():
            raise ValueError("Falta el token de Telegram.")
        if type(chat_id) is not int or chat_id <= 0:
            raise ValueError("El chat de Telegram debe ser un chat privado.")
        self._path = f"/bot{token}/sendMessage"
        self._chat_id = chat_id
        self._connection_factory = connection_factory
        self._sleep = sleep

    def send_message(self, message: RichMessage) -> None:
        payload: dict[str, object] = {
            "chat_id": self._chat_id,
            "text": translate_to_telegram_html(message),
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if message.buttons:
            payload["reply_markup"] = {
                "inline_keyboard": [
                    [{"text": button.text, "callback_data": button.key}]
                    for button in message.buttons
                ]
            }
        body = json.dumps(payload).encode("utf-8")
        for attempt in range(_MAX_ATTEMPTS):
            try:
                self._post(body)
            except _TransientError as error:
                if attempt == _MAX_ATTEMPTS - 1:
                    raise MessageDeliveryError() from None
                self._sleep(self._wait_seconds(attempt, error.retry_after))
            else:
                return

    @staticmethod
    def _wait_seconds(attempt: int, retry_after: float | None) -> float:
        if retry_after is None:
            return _BACKOFF_SECONDS[attempt]
        return min(max(retry_after, 0.0), _MAX_RETRY_AFTER_SECONDS)

    def _post(self, body: bytes) -> None:
        try:
            connection = self._connection_factory()
            try:
                connection.request(
                    "POST",
                    self._path,
                    body,
                    {"Content-Type": "application/json"},
                )
                with_response = connection.getresponse()
                status = with_response.status
                payload = with_response.read(_MAX_RESPONSE_BYTES)
            finally:
                connection.close()
        except (OSError, HTTPException):
            raise _TransientError() from None

        if status == HTTPStatus.OK:
            if _is_accepted(payload):
                return
            raise MessageDeliveryError() from None
        if status == HTTPStatus.TOO_MANY_REQUESTS:
            raise _TransientError(_retry_after(payload))
        if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise _TransientError()
        raise MessageDeliveryError() from None


def _decode(payload: bytes) -> object:
    try:
        return json.loads(payload)
    except ValueError:
        return None


def _is_accepted(payload: bytes) -> bool:
    data = _decode(payload)
    return isinstance(data, dict) and data.get("ok") is True


def _retry_after(payload: bytes) -> float | None:
    data = _decode(payload)
    if not isinstance(data, dict):
        return None
    parameters = data.get("parameters")
    if not isinstance(parameters, dict):
        return None
    value = parameters.get("retry_after")
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)

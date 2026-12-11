import json
from collections import deque
from collections.abc import Callable
from http import HTTPStatus
from http.client import HTTPException, HTTPSConnection
from typing import Protocol

from family_culture_bot.application.chat_examples import find_chat_example_question
from family_culture_bot.application.send_chat_guide import ChatGuide
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)

MAX_QUESTION_LENGTH = 300
MAX_MESSAGES_PER_MINUTE = 5
_RATE_WINDOW_SECONDS = 60.0
_HOST = "api.telegram.org"
_POLL_TIMEOUT_SECONDS = 30
_SOCKET_TIMEOUT_SECONDS = 40
_MAX_BACKOFF_SECONDS = 60.0
_INITIAL_BACKOFF_SECONDS = 1.0
_MAX_RESPONSE_BYTES = 1024 * 1024


class TelegramTokenRejectedError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Telegram ha rechazado el valor de TELEGRAM_BOT_TOKEN.")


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
    return HTTPSConnection(_HOST, timeout=_SOCKET_TIMEOUT_SECONDS)  # type: ignore[return-value]


class _TransientError(Exception):
    def __init__(self, retry_after: float | None = None) -> None:
        super().__init__()
        self.retry_after = retry_after


def _decode(payload: bytes) -> object:
    try:
        return json.loads(payload)
    except ValueError:
        return None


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


def _parse_updates(payload: bytes) -> list[dict[str, object]]:
    data = _decode(payload)
    if not isinstance(data, dict) or data.get("ok") is not True:
        raise _TransientError
    result = data.get("result")
    if not isinstance(result, list):
        raise _TransientError
    return [item for item in result if isinstance(item, dict)]


def _update_id(update: dict[str, object]) -> int | None:
    value = update.get("update_id")
    if type(value) is not int:
        return None
    return value


class _UpdatesClient:
    def __init__(
        self, token: str, connection_factory: Callable[[], _Connection]
    ) -> None:
        self._path = f"/bot{token}/getUpdates"
        self._answer_path = f"/bot{token}/answerCallbackQuery"
        self._connection_factory = connection_factory

    def get_updates(
        self, offset: int, timeout: int, *, allowed: bool = True
    ) -> list[dict[str, object]]:
        parameters: dict[str, object] = {"offset": offset, "timeout": timeout}
        if allowed:
            parameters["allowed_updates"] = ["message", "callback_query"]
        body = json.dumps(parameters).encode("utf-8")
        try:
            connection = self._connection_factory()
            try:
                connection.request(
                    "POST", self._path, body, {"Content-Type": "application/json"}
                )
                response = connection.getresponse()
                status = response.status
                payload = response.read(_MAX_RESPONSE_BYTES)
            finally:
                connection.close()
        except (OSError, HTTPException):
            raise _TransientError from None
        if status == HTTPStatus.OK:
            return _parse_updates(payload)
        if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.NOT_FOUND):
            raise TelegramTokenRejectedError from None
        if status == HTTPStatus.TOO_MANY_REQUESTS:
            raise _TransientError(_retry_after(payload))
        raise _TransientError

    def answer_callback_query(self, callback_query_id: str) -> None:
        """Confirma una pulsación con un solo intento; ignora cualquier fallo."""
        body = json.dumps({"callback_query_id": callback_query_id}).encode("utf-8")
        try:
            connection = self._connection_factory()
            try:
                connection.request(
                    "POST",
                    self._answer_path,
                    body,
                    {"Content-Type": "application/json"},
                )
                response = connection.getresponse()
                response.read(_MAX_RESPONSE_BYTES)
            finally:
                connection.close()
        except (OSError, HTTPException):
            return


class _RateLimiter:
    def __init__(self, monotonic: Callable[[], float]) -> None:
        self._monotonic = monotonic
        self._accepted: deque[float] = deque()
        self._warned = False

    def check(self) -> str:
        """Devuelve `accept`, `warn` o `drop` para el mensaje que llega."""
        now = self._monotonic()
        while self._accepted and now - self._accepted[0] >= _RATE_WINDOW_SECONDS:
            self._accepted.popleft()
        if len(self._accepted) < MAX_MESSAGES_PER_MINUTE:
            self._accepted.append(now)
            self._warned = False
            return "accept"
        if self._warned:
            return "drop"
        self._warned = True
        return "warn"


def run_telegram_updates(
    answer_question: Callable[[str], object],
    send_guide: Callable[[ChatGuide], object],
    *,
    token: str,
    chat_id: int,
    connection_factory: Callable[[], _Connection] = _open_telegram_connection,
    monotonic: Callable[[], float],
    sleep: Callable[[float], None],
    should_stop: Callable[[], bool],
) -> None:
    """Lee los mensajes del chat autorizado por long polling hasta `should_stop`."""
    client = _UpdatesClient(token, connection_factory)
    limiter = _RateLimiter(monotonic)
    backoff = _INITIAL_BACKOFF_SECONDS

    def wait(error: _TransientError) -> None:
        nonlocal backoff
        if error.retry_after is None:
            delay = backoff
            backoff = min(backoff * 2, _MAX_BACKOFF_SECONDS)
        else:
            delay = min(max(error.retry_after, 0.0), _MAX_BACKOFF_SECONDS)
        sleep(delay)

    offset: int | None = None
    while offset is None and not should_stop():
        try:
            pending = client.get_updates(-1, 0, allowed=False)
        except _TransientError as error:
            wait(error)
            continue
        backoff = _INITIAL_BACKOFF_SECONDS
        ids = [i for i in map(_update_id, pending) if i is not None]
        offset = max(ids) + 1 if ids else 0

    if offset is None:
        return
    while not should_stop():
        try:
            updates = client.get_updates(offset, _POLL_TIMEOUT_SECONDS)
        except _TransientError as error:
            wait(error)
            continue
        backoff = _INITIAL_BACKOFF_SECONDS
        for update in updates:
            update_id = _update_id(update)
            if update_id is None:
                continue
            offset = max(offset, update_id + 1)
            _handle_update(
                update, chat_id, limiter, client, answer_question, send_guide
            )


def _message_text(message: dict[str, object]) -> str | None:
    text = message.get("text")
    return text if isinstance(text, str) else None


def _is_authorized(message: object, chat_id: int) -> bool:
    if not isinstance(message, dict):
        return False
    chat = message.get("chat")
    if not isinstance(chat, dict):
        return False
    value = chat.get("id")
    return type(value) is int and value == chat_id


def _handle_update(
    update: dict[str, object],
    chat_id: int,
    limiter: _RateLimiter,
    client: _UpdatesClient,
    answer_question: Callable[[str], object],
    send_guide: Callable[[ChatGuide], object],
) -> None:
    message = update.get("message")
    if isinstance(message, dict):
        _handle_message(message, chat_id, limiter, answer_question, send_guide)
        return
    callback_query = update.get("callback_query")
    if isinstance(callback_query, dict):
        _handle_callback_query(
            callback_query, chat_id, limiter, client, answer_question, send_guide
        )


def _handle_callback_query(
    callback_query: dict[str, object],
    chat_id: int,
    limiter: _RateLimiter,
    client: _UpdatesClient,
    answer_question: Callable[[str], object],
    send_guide: Callable[[ChatGuide], object],
) -> None:
    if not _is_authorized(callback_query.get("message"), chat_id):
        return
    verdict = limiter.check()
    if verdict == "drop":
        return
    callback_query_id = callback_query.get("id")
    if isinstance(callback_query_id, str):
        client.answer_callback_query(callback_query_id)
    try:
        if verdict == "warn":
            send_guide(ChatGuide.RATE_LIMITED)
            return
        data = callback_query.get("data")
        question = find_chat_example_question(data) if isinstance(data, str) else None
        if question is None:
            send_guide(ChatGuide.HELP)
        else:
            answer_question(question)
    except MessageDeliveryError:
        return


def _handle_message(
    message: dict[str, object],
    chat_id: int,
    limiter: _RateLimiter,
    answer_question: Callable[[str], object],
    send_guide: Callable[[ChatGuide], object],
) -> None:
    if not _is_authorized(message, chat_id):
        return
    verdict = limiter.check()
    if verdict == "drop":
        return
    try:
        if verdict == "warn":
            send_guide(ChatGuide.RATE_LIMITED)
            return
        text = _message_text(message)
        if text is None:
            send_guide(ChatGuide.TEXT_ONLY)
            return
        question = text.strip()
        if question.startswith("/"):
            send_guide(ChatGuide.HELP)
        elif len(question) > MAX_QUESTION_LENGTH:
            send_guide(ChatGuide.TOO_LONG)
        else:
            answer_question(question)
    except MessageDeliveryError:
        return

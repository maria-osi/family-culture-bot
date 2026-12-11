import json
from collections.abc import Callable
from datetime import date
from http import HTTPStatus
from http.client import HTTPException, HTTPSConnection
from typing import Protocol

from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    InterpretedActivityQuestion,
    QueryInterpreterError,
    QueryInterpreterFailure,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.interpret_activity_question import (
    interpret_activity_question_phrases,
)
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    map_activity_question_result,
)

DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"

_HOST = "api.groq.com"
_PATH = "/openai/v1/chat/completions"
_TIMEOUT_SECONDS = 10
_MAX_RESPONSE_BYTES = 64 * 1024
_MAX_ATTEMPTS = 2
_MAX_QUESTION_CHARS = 300
_MAX_FIELD_CHARS = 100
_FIELDS = frozenset({"area", "date_phrase"})

_INSTRUCTIONS = (
    "Extrae de una pregunta en español sobre actividades infantiles la zona y la "
    "fecha que menciona. Devuelve solo JSON con las claves area y date_phrase. "
    "area: solo el nombre del lugar (barrio o distrito), tal como lo escribe la "
    "pregunta, sin «en», «por», «cerca de» ni «zona de»; si la pregunta se "
    "refiere a la zona de quien pregunta, escribe «mi zona»; si no nombra ningún "
    "lugar, null. Palabras como «familia», «casa», «bici», «metro», «coche», "
    "«autobús», «tren», «grupo», «inglés», «español», «directo» o «aquí» no son "
    "una zona: en ese caso area es null. "
    "date_phrase: reescribe la fecha con una de estas formas: «hoy», «mañana», "
    "«pasado mañana», «esta tarde», «mañana por la tarde», «este sábado» (o "
    "cualquier día de la semana), «próximo sábado» o «el sábado que viene» (o "
    "cualquier día de la semana), «en N días» o «dentro de N días» (N de 1 a "
    "60), «en una semana» o «en N semanas» (N de 1 a 8), «los próximos N días» "
    "(N de 1 a 60), «este fin de semana», «el fin de semana que viene», «esta "
    "semana», «semana que viene», «este mes», «el mes que viene», un mes como "
    "«en enero» o «en enero de 2027», una fecha «d/m», «d/m/aaaa» o «15 de "
    "diciembre», o un rango como «del 20 al 22 de diciembre» o «del 28 de "
    "diciembre al 3 de enero». Si la pregunta no contiene una fecha o no encaja "
    "en estas formas, null. No inventes datos que la pregunta no diga."
)

_RESPONSE_FORMAT: dict[str, object] = {
    "type": "json_schema",
    "json_schema": {
        "name": "activity_question_phrases",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "area": {"type": ["string", "null"]},
                "date_phrase": {"type": ["string", "null"]},
            },
            "required": ["area", "date_phrase"],
            "additionalProperties": False,
        },
    },
}


class _Response(Protocol):
    status: int

    def read(self, amt: int | None = None) -> bytes: ...

    def getheader(self, name: str, default: str | None = None) -> str | None: ...


class _Connection(Protocol):
    def request(
        self, method: str, url: str, body: bytes, headers: dict[str, str]
    ) -> None: ...

    def getresponse(self) -> _Response: ...

    def close(self) -> None: ...


def _open_groq_connection() -> _Connection:
    return HTTPSConnection(_HOST, timeout=_TIMEOUT_SECONDS)  # type: ignore[return-value]


class _RetryableError(Exception):
    def __init__(self, failure: QueryInterpreterFailure, status: int | None = None):
        super().__init__()
        self.failure = failure
        self.status = status


class _FatalError(Exception):
    def __init__(
        self,
        failure: QueryInterpreterFailure,
        *,
        status: int | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__()
        self.failure = failure
        self.status = status
        self.retry_after = retry_after


class GroqQueryInterpreter:
    def __init__(
        self,
        api_key: str,
        model: str,
        area_map: AreaMap,
        *,
        connection_factory: Callable[[], _Connection] = _open_groq_connection,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("Falta la clave de Groq.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Falta el modelo de Groq.")
        self._api_key = api_key.strip()
        self._model = model.strip()
        self._area_map = area_map
        self._connection_factory = connection_factory

    def interpret_activity_question(
        self, question: str, *, today: date, home_area: str | None = None
    ) -> InterpretedActivityQuestion | ClarificationRequest:
        text = question.strip()
        if len(text) > _MAX_QUESTION_CHARS:
            raise QueryInterpreterError(
                failure=QueryInterpreterFailure.QUESTION_TOO_LONG
            )
        body = json.dumps(
            {
                "model": self._model,
                "messages": [
                    {"role": "system", "content": _INSTRUCTIONS},
                    {"role": "user", "content": text},
                ],
                "response_format": _RESPONSE_FORMAT,
                "temperature": 0,
            }
        ).encode("utf-8")
        fields = self._request_fields(body)
        result = interpret_activity_question_phrases(
            text,
            area_phrase=fields["area"],
            date_phrase=fields["date_phrase"],
            today=today,
            area_map=self._area_map,
            home_area=home_area,
        )
        return map_activity_question_result(result)

    def _request_fields(self, body: bytes) -> dict[str, str | None]:
        retryable: _RetryableError | None = None
        for _ in range(_MAX_ATTEMPTS):
            try:
                return self._post(body)
            except _RetryableError as error:
                retryable = error
            except _FatalError as error:
                raise QueryInterpreterError(
                    cause=error.__cause__,
                    failure=error.failure,
                    status=error.status,
                    retry_after=error.retry_after,
                ) from None
        assert retryable is not None
        raise QueryInterpreterError(
            cause=retryable.__cause__,
            failure=retryable.failure,
            status=retryable.status,
        ) from None

    def _post(self, body: bytes) -> dict[str, str | None]:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        connection = None
        try:
            connection = self._connection_factory()
            connection.request("POST", _PATH, body, headers)
            response = connection.getresponse()
            status = response.status
            retry_after = (
                _parse_retry_after(response.getheader("retry-after"))
                if status == HTTPStatus.TOO_MANY_REQUESTS
                else None
            )
            raw = response.read(_MAX_RESPONSE_BYTES)
        except TimeoutError as error:
            raise _RetryableError(QueryInterpreterFailure.TIMEOUT) from error
        except (OSError, HTTPException) as error:
            raise _RetryableError(QueryInterpreterFailure.NETWORK) from error
        finally:
            if connection is not None:
                try:
                    connection.close()
                except (OSError, HTTPException):
                    pass
        if status == HTTPStatus.TOO_MANY_REQUESTS:
            raise _FatalError(QueryInterpreterFailure.QUOTA, retry_after=retry_after)
        if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
            raise _FatalError(QueryInterpreterFailure.REJECTED_KEY)
        if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise _RetryableError(QueryInterpreterFailure.HTTP_STATUS, status)
        if status != HTTPStatus.OK:
            raise _FatalError(QueryInterpreterFailure.HTTP_STATUS, status=status)
        try:
            return _parse_fields(raw)
        except ValueError as error:
            raise _FatalError(QueryInterpreterFailure.INVALID_SHAPE) from error


def _parse_retry_after(value: str | None) -> int | None:
    if value is None:
        return None
    text = value.strip()
    if not text.isascii() or not text.isdigit():
        return None
    return int(text)


def _parse_fields(raw: bytes) -> dict[str, str | None]:
    try:
        content = json.loads(raw)["choices"][0]["message"]["content"]
        fields = json.loads(content)
    except (TypeError, KeyError, IndexError, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("Respuesta con forma inválida.") from None
    if not isinstance(fields, dict) or set(fields) != _FIELDS:
        raise ValueError("Respuesta con forma inválida.")
    for value in fields.values():
        if value is None:
            continue
        if not isinstance(value, str) or len(value) > _MAX_FIELD_CHARS:
            raise ValueError("Respuesta con forma inválida.")
    return {"area": fields["area"], "date_phrase": fields["date_phrase"]}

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
    "area: copia la zona tal como la escribe la pregunta; si la pregunta se "
    "refiere a la zona de quien pregunta, escribe «mi zona»; si no nombra ninguna "
    "zona, null. date_phrase: reescribe la fecha con una de estas formas: «hoy», "
    "«mañana», «este sábado» (o cualquier día de la semana), «próximo sábado» "
    "(o cualquier día de la semana), «este fin de semana», «esta semana», "
    "«semana que viene» o una fecha «d/m» o «d/m/aaaa». Si la pregunta no "
    "contiene una fecha o no encaja en estas formas, null. No inventes datos que "
    "la pregunta no diga."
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


class _Connection(Protocol):
    def request(
        self, method: str, url: str, body: bytes, headers: dict[str, str]
    ) -> None: ...

    def getresponse(self) -> _Response: ...

    def close(self) -> None: ...


def _open_groq_connection() -> _Connection:
    return HTTPSConnection(_HOST, timeout=_TIMEOUT_SECONDS)  # type: ignore[return-value]


class _RetryableError(Exception):
    pass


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
            raise QueryInterpreterError()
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
        last_error: BaseException | None = None
        for _ in range(_MAX_ATTEMPTS):
            try:
                return self._post(body)
            except _RetryableError as error:
                last_error = error.__cause__
            except ValueError as error:
                raise QueryInterpreterError(cause=error) from None
        raise QueryInterpreterError(cause=last_error) from None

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
            raw = response.read(_MAX_RESPONSE_BYTES)
        except (OSError, HTTPException) as error:
            raise _RetryableError() from error
        finally:
            if connection is not None:
                try:
                    connection.close()
                except (OSError, HTTPException):
                    pass
        if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise _RetryableError()
        if status != HTTPStatus.OK:
            raise ValueError("Respuesta HTTP inesperada.")
        return _parse_fields(raw)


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

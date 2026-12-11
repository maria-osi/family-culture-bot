import json
import traceback
from datetime import date
from http.client import HTTPException

import pytest

from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    ClarificationTopic,
    InterpretedActivityQuestion,
    QueryInterpreterError,
    QueryInterpreterFailure,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.infrastructure.groq import groq_query_interpreter as module
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    DEFAULT_GROQ_MODEL,
    GroqQueryInterpreter,
)

MONDAY = date(2026, 12, 7)
SATURDAY = date(2026, 12, 12)
API_KEY = "gsk_FAKE-key-for-tests-only"
MODEL = "modelo-ficticio"
QUESTION = "el sábado que viene por el centro"
AREA_MAP = AreaMap({"Hortaleza": ("Valdebebas",), "Centro": ("Sol",), "Retiro": ()})
HOME = "Zona-Centinela-Alfa"
TOP_LEVEL_KEYS = {"model", "messages", "response_format", "temperature"}


def reply(fields: object, status: int = 200) -> tuple[int, bytes]:
    content = fields if isinstance(fields, str) else json.dumps(fields)
    return status, json.dumps({"choices": [{"message": {"content": content}}]}).encode()


def fields(area: str | None = "centro", date_phrase: str | None = "próximo sábado"):
    return reply({"area": area, "date_phrase": date_phrase})


class FakeResponse:
    def __init__(
        self, status: int, body: bytes, headers: dict[str, str] | None = None
    ) -> None:
        self.status = status
        self.body = body
        self.headers = headers or {}
        self.limits: list[int | None] = []

    def read(self, amt: int | None = None) -> bytes:
        self.limits.append(amt)
        return self.body if amt is None else self.body[:amt]

    def getheader(self, name: str, default: str | None = None) -> str | None:
        return self.headers.get(name.lower(), default)


class FakeConnection:
    def __init__(self, outcome: tuple[int, bytes] | BaseException) -> None:
        self.outcome = outcome
        self.requests: list[tuple[str, str, bytes, dict[str, str]]] = []
        self.response: FakeResponse | None = None
        self.closed = False

    def request(self, method: str, url: str, body: bytes, headers: dict[str, str]):
        self.requests.append((method, url, body, headers))
        if isinstance(self.outcome, BaseException):
            raise self.outcome

    def getresponse(self) -> FakeResponse:
        status, body, *rest = self.outcome  # type: ignore[misc]
        self.response = FakeResponse(status, body, rest[0] if rest else None)
        return self.response

    def close(self) -> None:
        self.closed = True


class Network:
    """Fábrica de conexiones falsas: cada intento consume un resultado."""

    def __init__(self, *outcomes: tuple[int, bytes] | BaseException) -> None:
        self.outcomes = list(outcomes)
        self.connections: list[FakeConnection] = []

    def __call__(self) -> FakeConnection:
        connection = FakeConnection(self.outcomes.pop(0))
        self.connections.append(connection)
        return connection

    @property
    def attempts(self) -> int:
        return len(self.connections)

    @property
    def body(self) -> dict:
        return json.loads(self.connections[0].requests[0][2])


def make(network: Network, api_key: str = API_KEY, model: str = MODEL):
    return GroqQueryInterpreter(api_key, model, AREA_MAP, connection_factory=network)


def interpret(
    network: Network,
    question: str = QUESTION,
    home_area: str | None = None,
    today: date = MONDAY,
):
    return make(network).interpret_activity_question(
        question, today=today, home_area=home_area
    )


def test_resolves_fields_with_local_rules() -> None:
    network = Network(fields())

    result = interpret(network)

    assert result == InterpretedActivityQuestion(SATURDAY, SATURDAY, "Centro")
    assert network.attempts == 1


def test_null_area_searches_all_zones() -> None:
    result = interpret(Network(fields(None, "hoy")), "¿Qué hay hoy?")

    assert result == InterpretedActivityQuestion(MONDAY, MONDAY, None)


def test_request_goes_to_groq_over_post_with_bearer_header() -> None:
    network = Network(fields())

    interpret(network)

    (method, url, _body, headers) = network.connections[0].requests[0]
    assert (method, url) == ("POST", "/openai/v1/chat/completions")
    assert headers == {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    assert network.connections[0].closed


def test_request_carries_only_whitelisted_fields() -> None:
    network = Network(fields())

    interpret(network, f"  {QUESTION} \n")

    body = network.body
    assert set(body) == TOP_LEVEL_KEYS
    assert body["model"] == MODEL
    assert body["temperature"] == 0
    roles = [message["role"] for message in body["messages"]]
    assert roles == ["system", "user"]
    assert body["messages"][1] == {"role": "user", "content": QUESTION}
    assert all(set(message) == {"role", "content"} for message in body["messages"])


def test_key_travels_only_in_the_authorization_header() -> None:
    network = Network(fields())

    interpret(network)

    (_m, url, body, headers) = network.connections[0].requests[0]
    assert API_KEY not in url + body.decode()
    assert [name for name, value in headers.items() if API_KEY in value] == [
        "Authorization"
    ]


def test_request_omits_profile_and_today() -> None:
    network = Network(fields())

    interpret(network, home_area=HOME, today=date(2031, 3, 9))

    sent = json.dumps(network.body, ensure_ascii=False)
    for private in (HOME, "2031", "09/03", "9/3", "display_name", "child_age_bands"):
        assert private not in sent


def test_home_area_stays_out_of_request() -> None:
    network = Network(fields("mi zona", "hoy"))

    result = interpret(network, "¿Qué hay hoy en mi zona?", home_area="Retiro")

    assert result == InterpretedActivityQuestion(MONDAY, MONDAY, "Retiro")
    assert "Retiro" not in json.dumps(network.body, ensure_ascii=False)


def test_request_schema_is_strict_and_closed() -> None:
    network = Network(fields())

    interpret(network)

    response_format = network.body["response_format"]
    assert response_format["type"] == "json_schema"
    spec = response_format["json_schema"]
    assert spec["strict"] is True
    schema = spec["schema"]
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"area", "date_phrase"}
    assert set(schema["properties"]) == {"area", "date_phrase"}
    for name in ("area", "date_phrase"):
        assert set(schema["properties"][name]["type"]) == {"string", "null"}


def test_transient_failure_retries_once() -> None:
    network = Network(ConnectionResetError(), fields())

    result = interpret(network)

    assert result == InterpretedActivityQuestion(SATURDAY, SATURDAY, "Centro")
    assert network.attempts == 2
    assert all(connection.closed for connection in network.connections)


@pytest.mark.parametrize(
    "first",
    [TimeoutError(), HTTPException(), (500, b""), (503, b"{}")],
)
def test_network_timeout_http_error_and_5xx_are_retried(first) -> None:
    network = Network(first, fields())

    assert isinstance(interpret(network), InterpretedActivityQuestion)
    assert network.attempts == 2


@pytest.mark.parametrize(
    "outcome", [TimeoutError(), OSError(), HTTPException(), (502, b"")]
)
def test_persistent_failure_raises_interpreter_error(outcome) -> None:
    network = Network(outcome, outcome)

    with pytest.raises(QueryInterpreterError):
        interpret(network)

    assert network.attempts == 2


def test_persistent_timeout_raises_interpreter_error() -> None:
    network = Network(TimeoutError(), TimeoutError())

    with pytest.raises(QueryInterpreterError) as raised:
        interpret(network)

    assert network.attempts == 2
    assert isinstance(raised.value.cause, TimeoutError)


def test_quota_response_is_not_retried() -> None:
    network = Network((429, b'{"error": "quota"}'), fields())

    with pytest.raises(QueryInterpreterError):
        interpret(network)

    assert network.attempts == 1


@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_rejected_key_is_not_retried(status: int) -> None:
    network = Network((status, b"{}"), fields())

    with pytest.raises(QueryInterpreterError):
        interpret(network)

    assert network.attempts == 1


def test_non_200_success_status_is_a_failure() -> None:
    network = Network((204, fields()[1]))

    with pytest.raises(QueryInterpreterError):
        interpret(network)

    assert network.attempts == 1


def bad_envelope(payload: object) -> tuple[int, bytes]:
    return 200, json.dumps(payload).encode()


@pytest.mark.parametrize(
    "outcome",
    [
        reply("esto no es JSON"),
        reply(""),
        reply(json.dumps(["area", "date_phrase"])),
        reply({"area": "centro", "date_phrase": "hoy", "extra": "x"}),
        reply({"area": "centro"}),
        reply({"date_phrase": "hoy"}),
        reply({"area": 5, "date_phrase": "hoy"}),
        reply({"area": "centro", "date_phrase": ["hoy"]}),
        reply({"area": "centro", "date_phrase": False}),
        reply({"area": "x" * 101, "date_phrase": "hoy"}),
        reply({"area": "centro", "date_phrase": "y" * 101}),
        bad_envelope({}),
        bad_envelope({"choices": []}),
        bad_envelope({"choices": [{}]}),
        bad_envelope({"choices": [{"message": {}}]}),
        bad_envelope({"choices": [{"message": {"content": None}}]}),
        bad_envelope({"choices": [{"message": {"content": 7}}]}),
        bad_envelope({"choices": [{"message": {"content": ["a"]}}]}),
        bad_envelope({"choices": "texto"}),
        bad_envelope(["lista"]),
        (200, b"no es json"),
        (200, b"\xff\xfe"),
        (200, b""),
    ],
)
def test_invalid_content_raises_interpreter_error(outcome) -> None:
    network = Network(outcome, fields())

    with pytest.raises(QueryInterpreterError):
        interpret(network)

    assert network.attempts == 1


def test_field_of_exactly_100_chars_is_accepted() -> None:
    network = Network(reply({"area": "x" * 100, "date_phrase": "hoy"}))

    result = interpret(network, "Algo hoy")

    assert result == ClarificationRequest(ClarificationTopic.AREA)


def test_response_over_64_kib_is_truncated_and_fails() -> None:
    padding = " " * (64 * 1024)
    valid = fields()[1].decode()
    network = Network((200, (padding + valid).encode()))

    with pytest.raises(QueryInterpreterError):
        interpret(network)

    assert network.attempts == 1
    assert network.connections[0].response.limits == [64 * 1024]


def test_long_question_opens_no_connection() -> None:
    network = Network(fields())

    with pytest.raises(QueryInterpreterError):
        interpret(network, "a" * 301)

    assert network.attempts == 0


def test_question_of_300_chars_after_trimming_is_sent() -> None:
    question = "Planes en Centro hoy " + "a" * 279
    assert len(question) == 300
    network = Network(fields("Centro", "hoy"))

    result = interpret(network, f"   {question}   ")

    assert result == InterpretedActivityQuestion(MONDAY, MONDAY, "Centro")
    assert network.body["messages"][1]["content"] == question


def test_zone_outside_the_map_asks_area_without_error() -> None:
    network = Network(fields("Narnia", "hoy"))

    result = interpret(network, "Algo en Narnia hoy")

    assert result == ClarificationRequest(ClarificationTopic.AREA)
    assert network.attempts == 1


def test_zone_not_named_in_the_question_asks_area() -> None:
    result = interpret(Network(fields("Retiro", "hoy")), "¿Qué hay hoy?")

    assert result == ClarificationRequest(ClarificationTopic.AREA)


def test_past_date_asks_date() -> None:
    result = interpret(Network(fields("Centro", "1/12/2026")), "Centro el 1/12/2026")

    assert result == ClarificationRequest(ClarificationTopic.DATE)


def test_null_date_asks_date() -> None:
    result = interpret(Network(fields("Centro", None)), "Algo en Centro")

    assert result == ClarificationRequest(ClarificationTopic.DATE)


def test_my_area_without_home_area_asks_home_area() -> None:
    result = interpret(Network(fields("mi zona", "hoy")), "hoy en mi zona")

    assert result == ClarificationRequest(ClarificationTopic.HOME_AREA)


@pytest.mark.parametrize(
    ("api_key", "model"), [("", MODEL), ("   ", MODEL), (API_KEY, ""), (API_KEY, " ")]
)
def test_empty_key_or_model_is_rejected_without_values(api_key, model) -> None:
    with pytest.raises(ValueError) as raised:
        GroqQueryInterpreter(api_key, model, AREA_MAP)

    assert API_KEY not in str(raised.value)
    assert MODEL not in str(raised.value)


def test_default_model_is_fixed() -> None:
    assert DEFAULT_GROQ_MODEL == "openai/gpt-oss-20b"


def test_default_connection_targets_groq_over_https_with_10s_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[tuple[tuple, dict]] = []

    def fake_https(*args, **kwargs):
        captured.append((args, kwargs))
        return object()

    monkeypatch.setattr(module, "HTTPSConnection", fake_https)

    GroqQueryInterpreter(API_KEY, MODEL, AREA_MAP)  # sin conectar al construir
    assert captured == []
    module._open_groq_connection()

    assert captured == [(("api.groq.com",), {"timeout": 10})]


@pytest.mark.parametrize(
    "outcome",
    [
        TimeoutError(f"clave {API_KEY} {QUESTION}"),
        (500, QUESTION.encode() + API_KEY.encode()),
        (429, QUESTION.encode() + API_KEY.encode()),
        reply(f"no JSON {QUESTION} {API_KEY}"),
        reply({"area": API_KEY, "date_phrase": QUESTION, "extra": QUESTION}),
        (200, QUESTION.encode() + API_KEY.encode()),
    ],
)
def test_error_hides_key_question_and_body(outcome, capsys) -> None:
    network = Network(outcome, outcome)

    with pytest.raises(QueryInterpreterError) as raised:
        interpret(network)

    error = raised.value
    rendered = str(error) + repr(error) + "".join(traceback.format_exception(error))
    for secret in (API_KEY, QUESTION):
        assert secret not in rendered
    assert error.__cause__ is None
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


def quota(headers: dict[str, str] | None = None) -> tuple:
    return (429, b"{}", headers or {})


@pytest.mark.parametrize(
    ("outcomes", "failure", "status"),
    [
        ((quota(), quota()), QueryInterpreterFailure.QUOTA, None),
        (((401, b"{}"), (401, b"{}")), QueryInterpreterFailure.REJECTED_KEY, None),
        (((403, b"{}"), (403, b"{}")), QueryInterpreterFailure.REJECTED_KEY, None),
        (((400, b"{}"), (400, b"{}")), QueryInterpreterFailure.HTTP_STATUS, 400),
        (((404, b"{}"), (404, b"{}")), QueryInterpreterFailure.HTTP_STATUS, 404),
        (((503, b"{}"), (503, b"{}")), QueryInterpreterFailure.HTTP_STATUS, 503),
        (((204, b"{}"), (204, b"{}")), QueryInterpreterFailure.HTTP_STATUS, 204),
        ((TimeoutError(), TimeoutError()), QueryInterpreterFailure.TIMEOUT, None),
        ((OSError(), OSError()), QueryInterpreterFailure.NETWORK, None),
        ((HTTPException(), HTTPException()), QueryInterpreterFailure.NETWORK, None),
        (
            (ConnectionResetError(), ConnectionResetError()),
            QueryInterpreterFailure.NETWORK,
            None,
        ),
        (
            (reply("no es JSON"), reply("no es JSON")),
            QueryInterpreterFailure.INVALID_SHAPE,
            None,
        ),
        (
            ((200, b"basura"), (200, b"basura")),
            QueryInterpreterFailure.INVALID_SHAPE,
            None,
        ),
    ],
)
def test_failure_carries_its_category(outcomes, failure, status) -> None:
    network = Network(*outcomes)

    with pytest.raises(QueryInterpreterError) as raised:
        interpret(network)

    assert raised.value.failure is failure
    assert raised.value.status == status


def test_5xx_then_timeout_reports_the_last_category() -> None:
    network = Network((500, b""), TimeoutError())

    with pytest.raises(QueryInterpreterError) as raised:
        interpret(network)

    assert raised.value.failure is QueryInterpreterFailure.TIMEOUT


def test_long_question_has_its_own_category() -> None:
    network = Network(fields())

    with pytest.raises(QueryInterpreterError) as raised:
        interpret(network, "x" * 301)

    assert raised.value.failure is QueryInterpreterFailure.QUESTION_TOO_LONG
    assert network.attempts == 0


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"retry-after": "3"}, 3),
        ({"retry-after": "0"}, 0),
        ({"retry-after": " 600 "}, 600),
        ({}, None),
        ({"retry-after": ""}, None),
        ({"retry-after": "-1"}, None),
        ({"retry-after": "1.5"}, None),
        ({"retry-after": "abc"}, None),
        ({"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"}, None),
    ],
)
def test_quota_keeps_retry_after_and_is_not_retried(headers, expected) -> None:
    network = Network(quota(headers), fields())

    with pytest.raises(QueryInterpreterError) as raised:
        interpret(network)

    assert network.attempts == 1
    assert raised.value.failure is QueryInterpreterFailure.QUOTA
    assert raised.value.retry_after == expected


def test_other_failures_have_no_retry_after() -> None:
    network = Network((503, b"{}", {"retry-after": "9"}), (503, b"{}"))

    with pytest.raises(QueryInterpreterError) as raised:
        interpret(network)

    assert raised.value.retry_after is None


def test_error_message_is_fixed_whatever_the_category() -> None:
    messages = set()
    for outcomes in ((quota({"retry-after": "7"}),), ((401, b"{}"),), ((400, b"{}"),)):
        with pytest.raises(QueryInterpreterError) as raised:
            interpret(Network(*outcomes))
        messages.add(str(raised.value))

    assert len(messages) == 1


def test_error_with_category_hides_key_question_and_body(capsys) -> None:
    secret = QUESTION.encode() + API_KEY.encode()
    outcomes = [
        (429, secret, {"retry-after": "5"}),
        (401, secret),
        (400, secret),
        (503, secret),
    ]
    for outcome in outcomes:
        network = Network(outcome, outcome)
        with pytest.raises(QueryInterpreterError) as raised:
            interpret(network)
        rendered = str(raised.value) + repr(raised.value)
        rendered += "".join(traceback.format_exception(raised.value))
        assert API_KEY not in rendered and QUESTION not in rendered
        assert raised.value.__cause__ is None
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


def test_instructions_describe_the_date_forms_and_the_area_rule() -> None:
    network = Network(fields())
    interpret(network)
    system = network.body["messages"][0]["content"]

    for form in (
        "pasado mañana",
        "en N días",
        "dentro de N días",
        "en una semana",
        "los próximos N días",
        "este fin de semana",
        "el fin de semana que viene",
        "el mes que viene",
        "en enero",
        "15 de diciembre",
        "del 20 al 22 de diciembre",
    ):
        assert form in system
    for word in ("familia", "casa", "bici", "metro", "coche", "inglés", "aquí"):
        assert f"«{word}»" in system
    assert "area" in system and "date_phrase" in system


def test_request_payload_stays_free_of_profile_data_after_the_change() -> None:
    network = Network(fields())

    interpret(network, home_area=HOME)

    sent = json.dumps(network.body)
    assert HOME not in sent
    assert "2026-12-07" not in sent
    assert set(network.body) == TOP_LEVEL_KEYS


@pytest.mark.parametrize(
    ("area", "date_phrase", "expected_area"),
    [
        ("familia", "pasado mañana", None),
        ("cerca de Sanchinarro", "del 20 al 22 de diciembre", "Hortaleza"),
    ],
)
def test_groq_fields_use_the_new_domain_rules(area, date_phrase, expected_area) -> None:
    network = Network(fields(area, date_phrase))
    interpreter = GroqQueryInterpreter(
        API_KEY,
        MODEL,
        AreaMap({"Hortaleza": ("Sanchinarro",), "Centro": ()}),
        connection_factory=network,
    )

    result = interpreter.interpret_activity_question(
        f"{area} {date_phrase}", today=MONDAY, home_area=None
    )

    assert isinstance(result, InterpretedActivityQuestion)
    assert result.area == expected_area

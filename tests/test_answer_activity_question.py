import inspect
import json
from dataclasses import replace
from datetime import date, time
from pathlib import Path

import pytest

from family_culture_bot.application import answer_activity_question as use_case
from family_culture_bot.application.answer_activity_question import (
    ChatAnswerKind,
    ClarificationRequest,
    ClarificationTopic,
    InterpretedActivityQuestion,
    QueryInterpreterError,
    QueryInterpreterFailure,
    answer_activity_question,
)
from family_culture_bot.application.compose_chat_answer import (
    AI_INTERPRETATION_NOTICE,
)
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    ActivitySourceError,
    CulturalActivitySummary,
)
from family_culture_bot.application.find_family_profile import FamilyProfileSummary
from family_culture_bot.application.rich_message import RichMessage
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
)
from family_culture_bot.infrastructure.profiles.yaml_area_map_reader import (
    YamlAreaMapReader,
)
from family_culture_bot.infrastructure.sources.madrid_activity_source import (
    MadridActivitySource,
)

MONDAY = date(2026, 12, 7)
TUESDAY = date(2026, 12, 8)
THURSDAY = date(2026, 12, 10)
HOME = "Zona-Centinela-Alfa"
NEARBY = "Zona-Centinela-Beta"
OTHER = "Zona-Centinela-Gamma"
PROFILE = FamilyProfileSummary(
    display_name="Titular ficticio",
    home_area=HOME,
    nearby_areas=(NEARBY,),
    child_age_bands=((3, 5),),
)
BARE_PROFILE = FamilyProfileSummary(display_name="Titular ficticio")


def card(title: str, area: str, day: date = THURSDAY) -> CulturalActivitySummary:
    return CulturalActivitySummary(
        title=title,
        venue="Centro cultural de ejemplo",
        area=area,
        start_date=day,
        start_time=time(10),
        source="Ayuntamiento de Madrid",
        source_url="https://www.madrid.es/" + title.lower().replace(" ", "-"),
        min_age_years=3,
        is_free=True,
    )


class Source:
    def __init__(self, result: ActivitySearchResult | BaseException) -> None:
        self.result = result
        self.calls = 0

    def find_cultural_activities(self) -> ActivitySearchResult:
        self.calls += 1
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


class Sender:
    def __init__(self, failure: BaseException | None = None) -> None:
        self.messages: list[RichMessage] = []
        self.failure = failure

    def send_message(self, message: RichMessage) -> None:
        if self.failure is not None:
            raise self.failure
        self.messages.append(message)


class Interpreter:
    def __init__(self, result: InterpretedActivityQuestion | ClarificationRequest):
        self.result = result
        self.questions: list[tuple[str, date, str | None]] = []

    def interpret_activity_question(
        self, question: str, *, today: date, home_area: str | None
    ):
        self.questions.append((question, today, home_area))
        return self.result


def ask(
    result: InterpretedActivityQuestion | ClarificationRequest,
    source: Source,
    *,
    profile: FamilyProfileSummary = PROFILE,
    sender: Sender | None = None,
    today: date = MONDAY,
):
    sender = sender if sender is not None else Sender()
    kind = answer_activity_question(
        "pregunta ficticia",
        interpreter=Interpreter(result),
        source=source,
        sender=sender,
        profile=profile,
        today=today,
    )
    return kind, sender


def interpreted(area: str | None = None, day: date = THURSDAY):
    return InterpretedActivityQuestion(day, day, area)


def test_answers_area_and_weekday_question() -> None:
    source = Source(
        ActivitySearchResult((card("Teatro", "Hortaleza"), card("Otro", "Retiro")), 0)
    )
    sender = Sender()

    kind = answer_activity_question(
        "¿Hay algo en Valdebebas este jueves?",
        interpreter=LocalQueryInterpreter(YamlAreaMapReader().find_area_map()),
        source=source,
        sender=sender,
        profile=BARE_PROFILE,
        today=MONDAY,
    )

    assert kind is ChatAnswerKind.ACTIVITIES
    (message,) = sender.messages
    text = message.plain_text
    assert text.startswith("Actividades del jueves 10 de diciembre:")
    assert "Teatro" in text and "Otro" not in text
    assert "JUEVES 10 DE DICIEMBRE" in text and "🕐 10:00" in text
    assert "Centro cultural de ejemplo" in text
    assert "gratuito" in text
    assert [span.text for span in message.spans if span.url] == ["Más información"]


def test_question_without_area_searches_all_districts() -> None:
    source = Source(
        ActivitySearchResult(
            (
                card("Lejos", OTHER),
                card("Cerca", HOME),
                card("Medio", NEARBY),
                card("Otro distrito", "Retiro"),
            ),
            0,
        )
    )

    kind, sender = ask(interpreted(None), source)

    text = sender.messages[0].plain_text
    assert kind is ChatAnswerKind.ACTIVITIES
    assert all(title in text for title in ("Lejos", "Cerca", "Medio", "Otro distrito"))
    assert text.index("Cerca") < text.index("Medio") < text.index("Lejos")
    assert text.index("En tu zona") < text.index("Zonas cercanas")
    for private in (HOME, NEARBY):
        assert private not in text


def test_search_uses_profile_age_bands_and_areas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = {}

    def fake_find(source, filters, *, reference_date):
        captured.update(filters=filters, reference_date=reference_date)
        return ActivitySearchResult((), 0)

    monkeypatch.setattr(use_case, "find_cultural_activities", fake_find)

    ask(interpreted("Hortaleza"), Source(ActivitySearchResult((), 0)))

    filters = captured["filters"]
    assert filters.areas == ("Hortaleza",)
    assert (filters.start_date, filters.end_date) == (THURSDAY, THURSDAY)
    assert filters.age_bands == ((3, 5),)
    assert filters.home_area == HOME
    assert filters.nearby_areas == (NEARBY,)
    assert captured["reference_date"] == MONDAY


def test_search_without_area_or_profile_data_does_not_filter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = {}

    def fake_find(source, filters, *, reference_date):
        captured["filters"] = filters
        return ActivitySearchResult((), 0)

    monkeypatch.setattr(use_case, "find_cultural_activities", fake_find)

    ask(interpreted(None), Source(ActivitySearchResult((), 0)), profile=BARE_PROFILE)

    filters = captured["filters"]
    assert filters.areas == ()
    assert filters.age_bands == ()
    assert filters.home_area is None and filters.nearby_areas == ()


def test_period_filters_activities_outside_it() -> None:
    source = Source(
        ActivitySearchResult(
            (card("Dentro", HOME), card("Fuera", HOME, date(2026, 12, 11))), 0
        )
    )

    _, sender = ask(interpreted(None), source)

    text = sender.messages[0].plain_text
    assert "Dentro" in text and "Fuera" not in text


def test_age_band_of_the_profile_filters_cards() -> None:
    older = replace(card("Mayores", HOME), min_age_years=9, max_age_years=12)
    source = Source(ActivitySearchResult((card("Peques", HOME), older), 0))

    _, sender = ask(interpreted(None), source)

    text = sender.messages[0].plain_text
    assert "Peques" in text and "Mayores" not in text


@pytest.mark.parametrize(
    ("topic", "kind"),
    [
        (ClarificationTopic.AREA, ChatAnswerKind.AREA_CLARIFICATION),
        (ClarificationTopic.DATE, ChatAnswerKind.DATE_CLARIFICATION),
        (ClarificationTopic.HOME_AREA, ChatAnswerKind.HOME_AREA_CLARIFICATION),
    ],
)
def test_clarification_does_not_query_sources(
    topic: ClarificationTopic, kind: ChatAnswerKind
) -> None:
    source = Source(ActivitySearchResult((card("Teatro", HOME),), 0))

    result, sender = ask(ClarificationRequest(topic), source)

    assert result is kind
    assert source.calls == 0
    assert len(sender.messages) == 1


def test_answer_ignores_delivery_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    parameters = inspect.signature(answer_activity_question).parameters
    source = Source(ActivitySearchResult((card("Repetida", HOME),), 0))

    kind, sender = ask(interpreted(None), source)

    assert set(parameters) == {
        "question",
        "interpreter",
        "source",
        "sender",
        "profile",
        "today",
        "fallback_interpreter",
    }
    assert kind is ChatAnswerKind.ACTIVITIES
    assert "Repetida" in sender.messages[0].plain_text
    assert list(tmp_path.rglob("*")) == []
    assert "delivery_log" not in inspect.getsource(use_case)


def test_outcomes_send_distinct_messages() -> None:
    outcomes = {
        ChatAnswerKind.NO_MATCHES: Source(
            ActivitySearchResult((card("Fuera de periodo", HOME, TUESDAY),), 0)
        ),
        ChatAnswerKind.EMPTY_AGENDA: Source(
            ActivitySearchResult((), 0, agenda_was_empty=True)
        ),
        ChatAnswerKind.SOURCE_FAILURE: Source(ActivitySourceError()),
    }
    texts = []

    for expected, source in outcomes.items():
        kind, sender = ask(interpreted(None), source)
        assert kind is expected
        assert len(sender.messages) == 1
        texts.append(sender.messages[0].plain_text)

    clarifications = [
        ask(ClarificationRequest(topic), Source(ActivitySearchResult((), 0)))[1]
        .messages[0]
        .plain_text
        for topic in ClarificationTopic
    ]
    assert len(set(texts + clarifications)) == 6


def test_partial_source_failure_adds_notice() -> None:
    source = Source(
        ActivitySearchResult((card("Teatro", HOME),), 0, failed_source_count=1)
    )

    kind, sender = ask(interpreted(None), source)

    text = sender.messages[0].plain_text
    assert kind is ChatAnswerKind.ACTIVITIES
    assert "Teatro" in text
    assert "puede faltar alguna actividad" in text


def test_no_notice_without_failed_sources() -> None:
    source = Source(ActivitySearchResult((card("Teatro", HOME),), 0))

    _, sender = ask(interpreted(None), source)

    assert "puede faltar" not in sender.messages[0].plain_text


def test_partial_failure_without_cards_still_reports_no_matches() -> None:
    source = Source(ActivitySearchResult((), 1, failed_source_count=1))

    kind, sender = ask(interpreted(None), source)

    assert kind is ChatAnswerKind.NO_MATCHES
    assert "puede faltar alguna actividad" in sender.messages[0].plain_text


def test_delivery_failure_propagates() -> None:
    source = Source(ActivitySearchResult((card("Teatro", HOME),), 0))

    with pytest.raises(MessageDeliveryError):
        ask(interpreted(None), source, sender=Sender(MessageDeliveryError()))


def test_answers_never_repeat_the_question_zone_or_age_band() -> None:
    question = "¿Hay algo en Valdebebas este jueves? pregunta-privada"
    source = Source(ActivitySearchResult((card("Teatro", "Hortaleza"),), 0))
    sender = Sender()

    answer_activity_question(
        question,
        interpreter=LocalQueryInterpreter(YamlAreaMapReader().find_area_map()),
        source=source,
        sender=sender,
        profile=PROFILE,
        today=MONDAY,
    )

    sent = repr(sender.messages)
    for private in ("pregunta-privada", "Valdebebas", HOME, NEARBY, "3-5"):
        assert private not in sent


def test_district_name_from_the_agenda_reaches_the_filter() -> None:
    payload = json.dumps(
        {
            "@graph": [
                {
                    "title": "Taller de Hortaleza",
                    "dtstart": "2026-12-10 00:00:00",
                    "event-location": "Centro cultural de ejemplo",
                    "address": {
                        "district": {
                            "@id": "https://datos.madrid.es/territorio/Distrito/Hortaleza"
                        }
                    },
                    "link": "https://www.madrid.es/taller-hortaleza",
                    "free": 1,
                },
                {
                    "title": "Taller de Centro",
                    "dtstart": "2026-12-10 00:00:00",
                    "event-location": "Centro cultural de ejemplo",
                    "address": {
                        "district": {
                            "@id": "https://datos.madrid.es/territorio/Distrito/Centro"
                        }
                    },
                    "link": "https://www.madrid.es/taller-centro",
                    "free": 1,
                },
            ]
        }
    ).encode()
    sender = Sender()

    kind = answer_activity_question(
        "¿Hay algo en Valdebebas este jueves?",
        interpreter=LocalQueryInterpreter(YamlAreaMapReader().find_area_map()),
        source=MadridActivitySource(lambda: payload),
        sender=sender,
        profile=BARE_PROFILE,
        today=MONDAY,
    )

    text = sender.messages[0].plain_text
    assert kind is ChatAnswerKind.ACTIVITIES
    assert "Taller de Hortaleza" in text
    assert "Taller de Centro" not in text


def ask_real(
    question: str, source: Source, profile: FamilyProfileSummary
) -> tuple[ChatAnswerKind, Sender]:
    sender = Sender()
    kind = answer_activity_question(
        question,
        interpreter=LocalQueryInterpreter(YamlAreaMapReader().find_area_map()),
        source=source,
        sender=sender,
        profile=profile,
        today=MONDAY,
    )
    return kind, sender


def test_home_area_of_the_profile_reaches_the_interpreter() -> None:
    interpreter = Interpreter(interpreted(None))

    answer_activity_question(
        "pregunta ficticia",
        interpreter=interpreter,
        source=Source(ActivitySearchResult((), 0)),
        sender=Sender(),
        profile=PROFILE,
        today=MONDAY,
    )

    assert interpreter.questions == [("pregunta ficticia", MONDAY, HOME)]


@pytest.mark.parametrize("question", ["¿Qué hay mañana en mi zona?", "mi barrio hoy"])
def test_my_area_without_home_area_asks_for_area_without_searching(
    question: str,
) -> None:
    source = Source(ActivitySearchResult((card("Teatro", HOME, TUESDAY),), 0))

    kind, sender = ask_real(question, source, BARE_PROFILE)

    assert kind is ChatAnswerKind.HOME_AREA_CLARIFICATION
    assert source.calls == 0
    (message,) = sender.messages
    assert "zona" in message.plain_text


def test_my_area_answer_does_not_name_home_area() -> None:
    source = Source(
        ActivitySearchResult(
            (card("En casa", HOME, TUESDAY), card("Lejos", "Retiro", TUESDAY)), 0
        )
    )

    kind, sender = ask_real("¿Qué hay mañana en mi zona?", source, PROFILE)

    assert kind is ChatAnswerKind.ACTIVITIES
    (message,) = sender.messages
    assert "En casa" in message.plain_text and "Lejos" not in message.plain_text
    sent = repr(sender.messages)
    for private in (HOME, NEARBY, "mi zona", "3-5"):
        assert private not in sent


class FailingInterpreter:
    def __init__(self) -> None:
        self.calls = 0

    def interpret_activity_question(
        self, question: str, *, today: date, home_area: str | None
    ):
        self.calls += 1
        raise QueryInterpreterError()


def ask_with_fallback(
    local: InterpretedActivityQuestion | ClarificationRequest,
    fallback,
    source: Source,
    *,
    profile: FamilyProfileSummary = PROFILE,
    sender: Sender | None = None,
):
    local_interpreter = Interpreter(local)
    sender = sender if sender is not None else Sender()
    kind = answer_activity_question(
        "pregunta ficticia",
        interpreter=local_interpreter,
        fallback_interpreter=fallback,
        source=source,
        sender=sender,
        profile=profile,
        today=MONDAY,
    )
    return kind, sender, local_interpreter


def test_local_answer_does_not_call_fallback() -> None:
    fallback = Interpreter(interpreted("Retiro"))
    source = Source(ActivitySearchResult((card("Teatro", "Retiro"),), 0))

    kind, sender, _ = ask_with_fallback(interpreted("Retiro"), fallback, source)

    assert kind is ChatAnswerKind.ACTIVITIES
    assert fallback.questions == []
    assert AI_INTERPRETATION_NOTICE not in sender.messages[0].plain_text


@pytest.mark.parametrize("topic", [ClarificationTopic.AREA, ClarificationTopic.DATE])
def test_fallback_resolves_local_clarification_with_ai_notice(
    topic: ClarificationTopic,
) -> None:
    fallback = Interpreter(interpreted("Hortaleza"))
    source = Source(ActivitySearchResult((card("Teatro", "Hortaleza"),), 0))

    kind, sender, _ = ask_with_fallback(ClarificationRequest(topic), fallback, source)

    assert kind is ChatAnswerKind.ACTIVITIES
    assert fallback.questions == [("pregunta ficticia", MONDAY, HOME)]
    (message,) = sender.messages
    assert "Teatro" in message.plain_text
    assert message.plain_text.endswith(AI_INTERPRETATION_NOTICE)


def test_fallback_result_uses_profile_filters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = {}

    def fake_find(source, filters, *, reference_date):
        captured["filters"] = filters
        return ActivitySearchResult((), 0)

    monkeypatch.setattr(use_case, "find_cultural_activities", fake_find)

    ask_with_fallback(
        ClarificationRequest(ClarificationTopic.DATE),
        Interpreter(interpreted("Hortaleza", date(2026, 12, 12))),
        Source(ActivitySearchResult((), 0)),
    )

    filters = captured["filters"]
    assert filters.areas == ("Hortaleza",)
    assert filters.start_date == filters.end_date == date(2026, 12, 12)
    assert filters.age_bands == ((3, 5),)
    assert (filters.home_area, filters.nearby_areas) == (HOME, (NEARBY,))


@pytest.mark.parametrize(
    ("result", "kind"),
    [
        (
            ActivitySearchResult((), 0, agenda_was_empty=True),
            ChatAnswerKind.EMPTY_AGENDA,
        ),
        (ActivitySearchResult((), 1), ChatAnswerKind.NO_MATCHES),
        (ActivitySourceError(), ChatAnswerKind.SOURCE_FAILURE),
    ],
)
def test_fallback_notice_closes_every_searched_answer(result, kind) -> None:
    fallback = Interpreter(interpreted("Hortaleza"))

    answered, sender, _ = ask_with_fallback(
        ClarificationRequest(ClarificationTopic.AREA), fallback, Source(result)
    )

    assert answered is kind
    assert sender.messages[0].plain_text.endswith(AI_INTERPRETATION_NOTICE)


def test_fallback_error_keeps_local_clarification() -> None:
    fallback = FailingInterpreter()
    source = Source(ActivitySearchResult((), 0))

    kind, sender, _ = ask_with_fallback(
        ClarificationRequest(ClarificationTopic.DATE), fallback, source
    )

    assert kind is ChatAnswerKind.DATE_CLARIFICATION
    assert fallback.calls == 1
    assert source.calls == 0
    assert AI_INTERPRETATION_NOTICE not in sender.messages[0].plain_text


def test_fallback_clarification_carries_ai_notice() -> None:
    fallback = Interpreter(ClarificationRequest(ClarificationTopic.AREA))
    source = Source(ActivitySearchResult((), 0))

    kind, sender, _ = ask_with_fallback(
        ClarificationRequest(ClarificationTopic.DATE), fallback, source
    )

    assert kind is ChatAnswerKind.AREA_CLARIFICATION
    assert source.calls == 0
    assert sender.messages[0].plain_text.endswith(AI_INTERPRETATION_NOTICE)


def test_home_area_clarification_skips_fallback() -> None:
    fallback = Interpreter(interpreted("Retiro"))
    source = Source(ActivitySearchResult((), 0))

    kind = answer_activity_question(
        "este finde en mi zona",
        interpreter=LocalQueryInterpreter(YamlAreaMapReader().find_area_map()),
        fallback_interpreter=fallback,
        source=source,
        sender=Sender(),
        profile=BARE_PROFILE,
        today=MONDAY,
    )

    assert kind is ChatAnswerKind.HOME_AREA_CLARIFICATION
    assert fallback.questions == []
    assert source.calls == 0


def test_fallback_delivery_failure_propagates() -> None:
    with pytest.raises(MessageDeliveryError):
        ask_with_fallback(
            ClarificationRequest(ClarificationTopic.AREA),
            Interpreter(interpreted("Retiro")),
            Source(ActivitySearchResult((), 0)),
            sender=Sender(MessageDeliveryError()),
        )


class CategorisedFailingInterpreter:
    def __init__(self, error: QueryInterpreterError) -> None:
        self.error = error
        self.calls = 0

    def interpret_activity_question(
        self, question: str, *, today: date, home_area: str | None
    ):
        self.calls += 1
        raise self.error


@pytest.mark.parametrize(
    "error",
    [
        QueryInterpreterError(failure=QueryInterpreterFailure.QUOTA, retry_after=3),
        QueryInterpreterError(failure=QueryInterpreterFailure.REJECTED_KEY),
        QueryInterpreterError(failure=QueryInterpreterFailure.TIMEOUT),
        QueryInterpreterError(failure=QueryInterpreterFailure.NETWORK),
        QueryInterpreterError(failure=QueryInterpreterFailure.HTTP_STATUS, status=503),
        QueryInterpreterError(failure=QueryInterpreterFailure.INVALID_SHAPE),
        QueryInterpreterError(failure=QueryInterpreterFailure.QUESTION_TOO_LONG),
    ],
)
def test_categorised_groq_failure_falls_back_without_notice(
    error: QueryInterpreterError, capsys: pytest.CaptureFixture[str]
) -> None:
    fallback = CategorisedFailingInterpreter(error)

    kind, sender, _ = ask_with_fallback(
        ClarificationRequest(ClarificationTopic.DATE),
        fallback,
        Source(ActivitySourceError()),
    )

    assert kind is ChatAnswerKind.DATE_CLARIFICATION
    assert fallback.calls == 1
    assert AI_INTERPRETATION_NOTICE not in sender.messages[0].plain_text
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""

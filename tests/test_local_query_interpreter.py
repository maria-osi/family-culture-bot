from datetime import date

import pytest

from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    ClarificationTopic,
    InterpretedActivityQuestion,
    QueryInterpreter,
)
from family_culture_bot.domain.activity_question import (
    ActivityQuestion,
    AreaMap,
    ClarificationReason,
    QuestionClarification,
)
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
    map_activity_question_result,
)

MONDAY = date(2026, 12, 7)
AREA_MAP = AreaMap(
    {"Hortaleza": ("Valdebebas",), "Centro": ("Sol", "Pinar"), "Retiro": ("Pinar",)}
)


def interpreter() -> QueryInterpreter:
    return LocalQueryInterpreter(AREA_MAP)


def test_neighbourhood_resolves_to_its_district() -> None:
    result = interpreter().interpret_activity_question(
        "¿Hay algo en Valdebebas este jueves?", today=MONDAY, home_area=None
    )

    assert result == InterpretedActivityQuestion(
        start_date=date(2026, 12, 10), end_date=date(2026, 12, 10), area="Hortaleza"
    )


def test_question_without_area_has_no_area() -> None:
    result = interpreter().interpret_activity_question(
        "¿Qué hay hoy?", today=MONDAY, home_area=None
    )

    assert result == InterpretedActivityQuestion(MONDAY, MONDAY, None)


@pytest.mark.parametrize(
    ("question", "today", "topic"),
    [
        ("¿Hay algo en Narnia hoy?", MONDAY, ClarificationTopic.AREA),
        ("Algo en Pinar hoy", MONDAY, ClarificationTopic.AREA),
        ("Algo en Sol y Valdebebas hoy", MONDAY, ClarificationTopic.AREA),
        ("¿Qué hay?", MONDAY, ClarificationTopic.DATE),
        ("Algo para niños", MONDAY, ClarificationTopic.DATE),
        ("Algo este lunes", date(2026, 12, 11), ClarificationTopic.DATE),
    ],
)
def test_clarifications_map_to_application_topics(
    question: str, today: date, topic: ClarificationTopic
) -> None:
    result = interpreter().interpret_activity_question(
        question, today=today, home_area=None
    )

    assert result == ClarificationRequest(topic=topic)


def test_interpreted_question_hides_area_in_repr() -> None:
    result = interpreter().interpret_activity_question(
        "Valdebebas hoy", today=MONDAY, home_area=None
    )

    assert "Hortaleza" not in repr(result)


def test_missing_home_area_maps_to_home_area_topic() -> None:
    result = interpreter().interpret_activity_question(
        "¿Qué hay hoy en mi zona?", today=MONDAY, home_area=None
    )

    assert result == ClarificationRequest(topic=ClarificationTopic.HOME_AREA)


def test_home_area_narrows_the_search_in_memory() -> None:
    result = interpreter().interpret_activity_question(
        "¿Qué hay hoy en mi barrio?", today=MONDAY, home_area="Valdebebas"
    )

    assert result == InterpretedActivityQuestion(MONDAY, MONDAY, "Hortaleza")


def test_shared_mapping_translates_questions_and_every_clarification() -> None:
    assert map_activity_question_result(
        ActivityQuestion(MONDAY, MONDAY, "Centro")
    ) == InterpretedActivityQuestion(MONDAY, MONDAY, "Centro")
    expected = {
        ClarificationReason.UNKNOWN_AREA: ClarificationTopic.AREA,
        ClarificationReason.AMBIGUOUS_AREA: ClarificationTopic.AREA,
        ClarificationReason.UNCLEAR_DATE: ClarificationTopic.DATE,
        ClarificationReason.PAST_DATE: ClarificationTopic.DATE,
        ClarificationReason.MISSING_HOME_AREA: ClarificationTopic.HOME_AREA,
    }
    assert set(expected) == set(ClarificationReason)
    for reason, topic in expected.items():
        assert map_activity_question_result(
            QuestionClarification(reason)
        ) == ClarificationRequest(topic)


SANCHINARRO_MAP = AreaMap(
    {"Hortaleza": ("Sanchinarro",), "Centro": ("Sol",), "Retiro": ()}
)
FRIDAY = date(2026, 12, 11)


def ask(question: str, today: date, home_area: str | None = None):
    return LocalQueryInterpreter(SANCHINARRO_MAP).interpret_activity_question(
        question, today=today, home_area=home_area
    )


def test_day_after_tomorrow_in_neighbourhood_searches_its_district() -> None:
    assert ask("pasado mañana en Sanchinarro", FRIDAY) == InterpretedActivityQuestion(
        date(2026, 12, 13), date(2026, 12, 13), "Hortaleza"
    )


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("en dos días", date(2026, 12, 13)),
        ("dentro de 3 días", date(2026, 12, 14)),
        ("en una semana", date(2026, 12, 18)),
    ],
)
def test_relative_days_and_weeks_have_no_false_area(
    question: str, expected: date
) -> None:
    assert ask(question, FRIDAY) == InterpretedActivityQuestion(
        expected, expected, None
    )


def test_bare_weekday_with_part_of_day_near_neighbourhood() -> None:
    assert ask(
        "el sábado por la tarde cerca de Sanchinarro", FRIDAY
    ) == InterpretedActivityQuestion(
        date(2026, 12, 12), date(2026, 12, 12), "Hortaleza"
    )


def test_range_with_month_in_district() -> None:
    assert ask(
        "del 20 al 22 de diciembre en Retiro", MONDAY
    ) == InterpretedActivityQuestion(date(2026, 12, 20), date(2026, 12, 22), "Retiro")


def test_yesterday_asks_date_and_unknown_district_asks_area() -> None:
    assert ask("ayer", MONDAY) == ClarificationRequest(ClarificationTopic.DATE)
    assert ask("en Chamartín mañana", MONDAY) == ClarificationRequest(
        ClarificationTopic.AREA
    )


def test_in_family_this_weekend_has_no_area() -> None:
    assert ask(
        "actividades en familia este finde", MONDAY
    ) == InterpretedActivityQuestion(date(2026, 12, 12), date(2026, 12, 13), None)

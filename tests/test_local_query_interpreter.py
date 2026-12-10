from datetime import date

import pytest

from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    ClarificationTopic,
    InterpretedActivityQuestion,
    QueryInterpreter,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
)

MONDAY = date(2026, 12, 7)
AREA_MAP = AreaMap(
    {"Hortaleza": ("Valdebebas",), "Centro": ("Sol", "Pinar"), "Retiro": ("Pinar",)}
)


def interpreter() -> QueryInterpreter:
    return LocalQueryInterpreter(AREA_MAP)


def test_neighbourhood_resolves_to_its_district() -> None:
    result = interpreter().interpret_activity_question(
        "¿Hay algo en Valdebebas este jueves?", today=MONDAY
    )

    assert result == InterpretedActivityQuestion(
        start_date=date(2026, 12, 10), end_date=date(2026, 12, 10), area="Hortaleza"
    )


def test_question_without_area_has_no_area() -> None:
    result = interpreter().interpret_activity_question("¿Qué hay hoy?", today=MONDAY)

    assert result == InterpretedActivityQuestion(MONDAY, MONDAY, None)


@pytest.mark.parametrize(
    ("question", "today", "topic"),
    [
        ("¿Hay algo en Narnia hoy?", MONDAY, ClarificationTopic.AREA),
        ("Algo en Pinar hoy", MONDAY, ClarificationTopic.AREA),
        ("Algo en Sol y Valdebebas hoy", MONDAY, ClarificationTopic.AREA),
        ("¿Qué hay?", MONDAY, ClarificationTopic.DATE),
        ("Algo el jueves", MONDAY, ClarificationTopic.DATE),
        ("Algo este lunes", date(2026, 12, 11), ClarificationTopic.DATE),
    ],
)
def test_clarifications_map_to_application_topics(
    question: str, today: date, topic: ClarificationTopic
) -> None:
    result = interpreter().interpret_activity_question(question, today=today)

    assert result == ClarificationRequest(topic=topic)


def test_interpreted_question_hides_area_in_repr() -> None:
    result = interpreter().interpret_activity_question("Valdebebas hoy", today=MONDAY)

    assert "Hortaleza" not in repr(result)

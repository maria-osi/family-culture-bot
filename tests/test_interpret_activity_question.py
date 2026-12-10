from datetime import date

import pytest

from family_culture_bot.domain.activity_question import (
    ActivityQuestion,
    AreaMap,
    ClarificationReason,
    QuestionClarification,
)
from family_culture_bot.domain.errors import DomainError, ErrorKind
from family_culture_bot.domain.interpret_activity_question import (
    interpret_activity_question,
)

MONDAY = date(2026, 12, 7)
FRIDAY = date(2026, 12, 11)
SATURDAY = date(2026, 12, 12)
SUNDAY = date(2026, 12, 13)

AREA_MAP = AreaMap(
    {
        "Hortaleza": ("Valdebebas", "Pinar del Rey"),
        "Centro": ("Sol",),
        "Retiro": (),
        "Ciudad Lineal": ("Pinar",),
        "Moncloa-Aravaca": ("Pinar",),
    }
)


def interpret(question: str, today: date = MONDAY):
    return interpret_activity_question(question, today=today, area_map=AREA_MAP)


def clarification(reason: ClarificationReason) -> QuestionClarification:
    return QuestionClarification(reason)


def test_area_map_rejects_invalid_shape() -> None:
    with pytest.raises(DomainError) as raised:
        AreaMap({"Centro": ("  ",)})

    assert raised.value.kind is ErrorKind.VALIDATION


def test_area_map_recognises_names_without_case_or_accents() -> None:
    area_map = AreaMap({"Chamberí": ("Gaztambide",)})

    assert area_map.find_area_districts("chamberi") == frozenset({"Chamberí"})
    assert area_map.find_area_districts("gaztambide") == frozenset({"Chamberí"})
    assert area_map.find_area_districts("desconocido") == frozenset()


def test_question_does_not_expose_district_in_repr() -> None:
    question = ActivityQuestion(MONDAY, MONDAY, "Hortaleza")

    assert "Hortaleza" not in repr(question)


def test_unknown_area_asks_for_clarification() -> None:
    assert interpret("¿Hay algo en Narnia hoy?") == clarification(
        ClarificationReason.UNKNOWN_AREA
    )


def test_unknown_area_wins_over_missing_date() -> None:
    assert interpret("¿Hay algo en Narnia?") == clarification(
        ClarificationReason.UNKNOWN_AREA
    )


@pytest.mark.parametrize(
    "question",
    [
        "¿Qué hay en el Retiro hoy?",
        "Planes en Valdebebas hoy",
        "Planes en hoy",
        "algo en 15/12",
    ],
)
def test_known_area_or_date_after_en_is_not_unknown(question: str) -> None:
    result = interpret(question)

    assert not (
        isinstance(result, QuestionClarification)
        and result.reason is ClarificationReason.UNKNOWN_AREA
    )


def test_areas_in_two_districts_are_ambiguous() -> None:
    assert interpret("Valdebebas o Sol hoy") == clarification(
        ClarificationReason.AMBIGUOUS_AREA
    )


def test_name_in_two_districts_is_ambiguous() -> None:
    assert interpret("Algo en Pinar hoy") == clarification(
        ClarificationReason.AMBIGUOUS_AREA
    )


def test_neighbourhood_and_its_district_are_not_ambiguous() -> None:
    result = interpret("Valdebebas, Hortaleza hoy")

    assert result == ActivityQuestion(MONDAY, MONDAY, "Hortaleza")


def test_repeated_area_is_not_ambiguous() -> None:
    result = interpret("Sol y Sol hoy")

    assert result == ActivityQuestion(MONDAY, MONDAY, "Centro")


def test_longest_area_name_wins() -> None:
    result = interpret("Pinar del Rey hoy")

    assert result == ActivityQuestion(MONDAY, MONDAY, "Hortaleza")


def test_area_ignores_case_accents_and_punctuation() -> None:
    result = interpret("¿¡HAY algo en VALDÉBEBAS!? hoy")

    assert result == ActivityQuestion(MONDAY, MONDAY, "Hortaleza")


def test_question_without_area_has_no_district() -> None:
    assert interpret("¿Qué hay mañana?") == ActivityQuestion(
        date(2026, 12, 8), date(2026, 12, 8), None
    )


@pytest.mark.parametrize(
    "question",
    [
        "",
        "   ",
        "¿Qué hay?",
        "algo para el jueves",
        "pasado mañana",
        "la semana que viene",
        "este",
        "próximo",
        "31/02",
        "31/04",
        "29/02",
        "hoy o mañana",
        "hoy y este sábado",
        "este jueves y 20/12",
        "de hoy a mañana",
    ],
)
def test_unsupported_or_missing_date_is_unclear(question: str) -> None:
    assert interpret(question) == clarification(ClarificationReason.UNCLEAR_DATE)


@pytest.mark.parametrize(
    ("question", "today"),
    [
        ("este martes", FRIDAY),
        ("algo este lunes", FRIDAY),
        ("el 15/12/2025", FRIDAY),
        ("15/12/25", FRIDAY),
    ],
)
def test_past_date_asks_for_a_concrete_date(question: str, today: date) -> None:
    assert interpret(question, today) == clarification(ClarificationReason.PAST_DATE)


@pytest.mark.parametrize(
    ("question", "today", "start", "end"),
    [
        ("hoy", MONDAY, MONDAY, MONDAY),
        ("mañana", MONDAY, date(2026, 12, 8), date(2026, 12, 8)),
        ("manana", FRIDAY, SATURDAY, SATURDAY),
        ("este jueves", MONDAY, date(2026, 12, 10), date(2026, 12, 10)),
        ("esta semana, este lunes", MONDAY, MONDAY, MONDAY),
        ("este domingo", SUNDAY, SUNDAY, SUNDAY),
        ("este viernes", FRIDAY, FRIDAY, FRIDAY),
        ("el próximo jueves", MONDAY, date(2026, 12, 10), date(2026, 12, 10)),
        ("próximo jueves", date(2026, 12, 10), date(2026, 12, 17), date(2026, 12, 17)),
        ("próximo lunes", SUNDAY, date(2026, 12, 14), date(2026, 12, 14)),
        ("este finde", MONDAY, SATURDAY, SUNDAY),
        ("este fin de semana", FRIDAY, SATURDAY, SUNDAY),
        ("este finde", SATURDAY, SATURDAY, SUNDAY),
        ("este finde", SUNDAY, SUNDAY, SUNDAY),
        ("15/12", MONDAY, date(2026, 12, 15), date(2026, 12, 15)),
        ("15/12", date(2026, 12, 15), date(2026, 12, 15), date(2026, 12, 15)),
        ("5/1", MONDAY, date(2027, 1, 5), date(2027, 1, 5)),
        ("07/12", FRIDAY, date(2027, 12, 7), date(2027, 12, 7)),
        ("15/12/2027", MONDAY, date(2027, 12, 15), date(2027, 12, 15)),
        ("15/12/27", MONDAY, date(2027, 12, 15), date(2027, 12, 15)),
        ("29/02", date(2028, 1, 10), date(2028, 2, 29), date(2028, 2, 29)),
        ("hoy por la mañana", MONDAY, MONDAY, MONDAY),
        ("hoy, hoy", MONDAY, MONDAY, MONDAY),
        ("mañana de la mañana", MONDAY, date(2026, 12, 8), date(2026, 12, 8)),
    ],
)
def test_resolves_supported_date_expressions(
    question: str, today: date, start: date, end: date
) -> None:
    result = interpret(question, today)

    assert isinstance(result, ActivityQuestion)
    assert (result.start_date, result.end_date) == (start, end)
    assert result.district is None


def test_morning_slot_alone_is_not_a_date() -> None:
    assert interpret("por la mañana") == clarification(ClarificationReason.UNCLEAR_DATE)
    assert interpret("algo de la mañana") == clarification(
        ClarificationReason.UNCLEAR_DATE
    )


def test_area_and_date_resolve_together() -> None:
    result = interpret("¿Hay algo en Valdebebas este jueves?")

    assert result == ActivityQuestion(
        date(2026, 12, 10), date(2026, 12, 10), "Hortaleza"
    )

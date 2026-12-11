from datetime import date, timedelta

import pytest

from family_culture_bot.domain.activity_question import (
    ClarificationReason,
    QuestionClarification,
    normalize_question_text,
)
from family_culture_bot.domain.question_period import (
    find_date_expression_length,
    find_number_word_value,
    find_question_period,
)

MONDAY = date(2026, 12, 7)
FRIDAY = date(2026, 12, 11)
SATURDAY = date(2026, 12, 12)
SUNDAY = date(2026, 12, 13)
UNCLEAR = QuestionClarification(ClarificationReason.UNCLEAR_DATE)
PAST = QuestionClarification(ClarificationReason.PAST_DATE)


def tokens(text: str) -> list[str]:
    return normalize_question_text(text).split()


def period(text: str, today: date = FRIDAY):
    return find_question_period(tokens(text), today)


def day(value: date) -> tuple[date, date]:
    return (value, value)


def days_from(today: date, count: int) -> tuple[date, date]:
    return day(today + timedelta(days=count))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("pasado mañana", days_from(FRIDAY, 2)),
        ("en 1 día", days_from(FRIDAY, 1)),
        ("en un día", days_from(FRIDAY, 1)),
        ("en dos días", days_from(FRIDAY, 2)),
        ("en 3 días", days_from(FRIDAY, 3)),
        ("dentro de 3 días", days_from(FRIDAY, 3)),
        ("dentro de tres días", days_from(FRIDAY, 3)),
        ("en un par de días", days_from(FRIDAY, 2)),
        ("en dieciséis días", days_from(FRIDAY, 16)),
        ("en veintidós días", days_from(FRIDAY, 22)),
        ("en treinta días", days_from(FRIDAY, 30)),
        ("en 60 días", days_from(FRIDAY, 60)),
        ("en una semana", days_from(FRIDAY, 7)),
        ("en 1 semana", days_from(FRIDAY, 7)),
        ("en dos semanas", days_from(FRIDAY, 14)),
        ("dentro de 3 semanas", days_from(FRIDAY, 21)),
        ("en un par de semanas", days_from(FRIDAY, 14)),
        ("en 8 semanas", days_from(FRIDAY, 56)),
        ("los próximos días", (FRIDAY, FRIDAY + timedelta(days=6))),
        ("en los próximos 3 días", (FRIDAY, FRIDAY + timedelta(days=2))),
        ("los próximos cinco días", (FRIDAY, FRIDAY + timedelta(days=4))),
        ("los próximos 60 días", (FRIDAY, FRIDAY + timedelta(days=59))),
        ("esta mañana", day(FRIDAY)),
        ("esta tarde", day(FRIDAY)),
        ("esta noche", day(FRIDAY)),
        ("mañana por la mañana", days_from(FRIDAY, 1)),
        ("mañana por la tarde", days_from(FRIDAY, 1)),
        ("mañana por la noche", days_from(FRIDAY, 1)),
    ],
)
def test_relative_expressions_resolve(text: str, expected) -> None:
    assert period(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "en 0 días",
        "en 61 días",
        "en 90 días",
        "en treinta y uno días",
        "en cuarenta días",
        "en 0 semanas",
        "en 9 semanas",
        "en nueve semanas",
        "los próximos 0 días",
        "los próximos 61 días",
        "pasado",
    ],
)
def test_relative_counts_outside_limits_are_unclear(text: str) -> None:
    assert period(text) == UNCLEAR


@pytest.mark.parametrize("text", ["ayer", "anteayer", "antes de ayer"])
def test_past_relative_expressions_are_past_dates(text: str) -> None:
    assert period(text) == PAST


@pytest.mark.parametrize("text", ["por la mañana", "de la mañana", "en la mañana"])
def test_morning_alone_is_not_the_next_day(text: str) -> None:
    assert period(text) == UNCLEAR


@pytest.mark.parametrize(
    ("text", "today", "expected"),
    [
        ("sábado", FRIDAY, day(SATURDAY)),
        ("el sábado", FRIDAY, day(SATURDAY)),
        ("el sábado", SATURDAY, day(SATURDAY)),
        ("el lunes", MONDAY, day(MONDAY)),
        ("el lunes", FRIDAY, day(date(2026, 12, 14))),
        ("el domingo", SATURDAY, day(SUNDAY)),
        ("próximo sábado", FRIDAY, day(SATURDAY)),
        ("próximo sábado", SATURDAY, day(date(2026, 12, 19))),
        ("el sábado que viene", SATURDAY, day(date(2026, 12, 19))),
        ("el sábado próximo", SATURDAY, day(date(2026, 12, 19))),
        ("el lunes que viene", MONDAY, day(date(2026, 12, 14))),
        ("este sábado", SATURDAY, day(SATURDAY)),
        ("este sábado", FRIDAY, day(SATURDAY)),
        ("el sábado por la tarde", FRIDAY, day(SATURDAY)),
    ],
)
def test_weekday_expressions_resolve(text: str, today: date, expected) -> None:
    assert period(text, today) == expected


def test_this_weekday_already_gone_this_week_is_past() -> None:
    assert period("este lunes", FRIDAY) == PAST


@pytest.mark.parametrize(
    "text", ["finde", "el finde", "fin de semana", "el fin de semana", "este finde"]
)
@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (MONDAY, (SATURDAY, SUNDAY)),
        (FRIDAY, (SATURDAY, SUNDAY)),
        (SATURDAY, (SATURDAY, SUNDAY)),
        (SUNDAY, day(SUNDAY)),
    ],
)
def test_weekend_expressions_resolve(text: str, today: date, expected) -> None:
    assert period(text, today) == expected


@pytest.mark.parametrize(
    "text",
    [
        "el próximo finde",
        "el finde que viene",
        "el próximo fin de semana",
        "el fin de semana que viene",
    ],
)
@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (MONDAY, (SATURDAY, SUNDAY)),
        (FRIDAY, (SATURDAY, SUNDAY)),
        (SATURDAY, (date(2026, 12, 19), date(2026, 12, 20))),
        (SUNDAY, (date(2026, 12, 19), date(2026, 12, 20))),
    ],
)
def test_next_weekend_expressions_resolve(text: str, today: date, expected) -> None:
    assert period(text, today) == expected


@pytest.mark.parametrize(
    "text",
    ["la próxima semana", "próxima semana", "la semana próxima", "la semana que viene"],
)
def test_next_week_runs_monday_to_sunday(text: str) -> None:
    assert period(text, FRIDAY) == (date(2026, 12, 14), date(2026, 12, 20))


@pytest.mark.parametrize(
    ("text", "today", "expected"),
    [
        ("15 de diciembre", FRIDAY, day(date(2026, 12, 15))),
        ("5 de diciembre", FRIDAY, day(date(2027, 12, 5))),
        ("15 de diciembre", MONDAY, day(date(2026, 12, 15))),
        ("el 15 de diciembre", MONDAY, day(date(2026, 12, 15))),
        ("el día 15 de diciembre", MONDAY, day(date(2026, 12, 15))),
        ("15 de diciembre de 2026", MONDAY, day(date(2026, 12, 15))),
        ("el 3 de setiembre", MONDAY, day(date(2027, 9, 3))),
        ("el 3 de septiembre", MONDAY, day(date(2027, 9, 3))),
        ("el 15", MONDAY, day(date(2026, 12, 15))),
        ("el día 15", MONDAY, day(date(2026, 12, 15))),
        ("día 15", MONDAY, day(date(2026, 12, 15))),
        ("el 7", MONDAY, day(MONDAY)),
        ("el 15", date(2026, 12, 20), day(date(2027, 1, 15))),
        ("el 31", date(2027, 2, 2), day(date(2027, 3, 31))),
        ("el 31", date(2026, 12, 11), day(date(2026, 12, 31))),
        ("el 15/12", MONDAY, day(date(2026, 12, 15))),
    ],
)
def test_day_and_month_expressions_resolve(text: str, today: date, expected) -> None:
    assert period(text, today) == expected


@pytest.mark.parametrize(
    "text",
    [
        "31 de febrero",
        "el 31 de abril",
        "29 de febrero",
        "el 32",
        "el 0",
        "día 32",
    ],
)
def test_impossible_dates_are_unclear(text: str) -> None:
    assert period(text, MONDAY) == UNCLEAR


def test_leap_day_resolves_when_the_year_has_it() -> None:
    assert period("29 de febrero", date(2028, 1, 11)) == day(date(2028, 2, 29))
    assert period("29 de febrero de 2028", MONDAY) == day(date(2028, 2, 29))


def test_explicit_past_year_is_a_past_date() -> None:
    assert period("15 de diciembre de 2025", MONDAY) == PAST
    assert period("en enero de 2026", MONDAY) == PAST


@pytest.mark.parametrize(
    ("text", "today", "expected"),
    [
        (
            "del 20 al 22 de diciembre",
            MONDAY,
            (date(2026, 12, 20), date(2026, 12, 22)),
        ),
        (
            "del 20 al 22 de diciembre de 2026",
            MONDAY,
            (date(2026, 12, 20), date(2026, 12, 22)),
        ),
        (
            "del 28 de diciembre al 3 de enero",
            MONDAY,
            (date(2026, 12, 28), date(2027, 1, 3)),
        ),
        (
            "del 20/12 al 22/12",
            MONDAY,
            (date(2026, 12, 20), date(2026, 12, 22)),
        ),
        (
            "del 1 al 20 de diciembre",
            MONDAY,
            (MONDAY, date(2026, 12, 20)),
        ),
        (
            "del 1 al 5 de diciembre",
            MONDAY,
            (date(2027, 12, 1), date(2027, 12, 5)),
        ),
    ],
)
def test_ranges_resolve_with_both_ends_included(
    text: str, today: date, expected
) -> None:
    assert period(text, today) == expected


@pytest.mark.parametrize(
    "text",
    [
        "del 22 al 20 de diciembre",
        "del 31 al 32 de diciembre",
        "del 20 al 31 de febrero",
    ],
)
def test_inverted_or_impossible_ranges_are_unclear(text: str) -> None:
    assert period(text, MONDAY) == UNCLEAR


def test_range_with_explicit_past_end_is_a_past_date() -> None:
    assert period("del 1 al 5 de diciembre de 2025", MONDAY) == PAST


@pytest.mark.parametrize(
    ("text", "today", "expected"),
    [
        ("este mes", FRIDAY, (FRIDAY, date(2026, 12, 31))),
        ("el mes que viene", FRIDAY, (date(2027, 1, 1), date(2027, 1, 31))),
        ("el próximo mes", FRIDAY, (date(2027, 1, 1), date(2027, 1, 31))),
        ("el mes próximo", date(2026, 1, 20), (date(2026, 2, 1), date(2026, 2, 28))),
        ("en enero", FRIDAY, (date(2027, 1, 1), date(2027, 1, 31))),
        ("enero", FRIDAY, (date(2027, 1, 1), date(2027, 1, 31))),
        ("en diciembre", FRIDAY, (FRIDAY, date(2026, 12, 31))),
        ("en noviembre", FRIDAY, (date(2027, 11, 1), date(2027, 11, 30))),
        ("en enero de 2028", FRIDAY, (date(2028, 1, 1), date(2028, 1, 31))),
        ("en diciembre de 2026", FRIDAY, (FRIDAY, date(2026, 12, 31))),
    ],
)
def test_month_expressions_resolve(text: str, today: date, expected) -> None:
    assert period(text, today) == expected


@pytest.mark.parametrize(
    "text",
    [
        "niños de 3 años",
        "a partir de 4 años",
        "a las 5",
        "para niños de 3 años este sábado",
        "a las 5 el domingo",
    ],
)
def test_numbers_outside_date_forms_are_not_dates(text: str) -> None:
    result = period(text, MONDAY)
    if "sábado" in text:
        assert result == day(SATURDAY)
    elif "domingo" in text:
        assert result == day(SUNDAY)
    else:
        assert result == UNCLEAR


@pytest.mark.parametrize(
    "text",
    [
        "pasado mañana y el sábado",
        "este finde, el lunes",
        "en dos días y el sábado",
        "mañana y pasado mañana",
    ],
)
def test_distinct_new_dates_are_unclear(text: str) -> None:
    assert period(text, MONDAY) == UNCLEAR


def test_equal_dates_resolve_that_day() -> None:
    assert period("el sábado 12 de diciembre", MONDAY) == day(SATURDAY)
    assert period("en dos días y el sábado", date(2026, 12, 10)) == day(SATURDAY)


def test_expression_length_counts_the_tokens_of_the_date() -> None:
    assert find_date_expression_length(tokens("en dos días"), 0) == 3
    assert find_date_expression_length(tokens("en enero"), 0) == 2
    assert find_date_expression_length(tokens("en una semana"), 0) == 3
    assert find_date_expression_length(tokens("en los próximos días"), 0) == 4
    assert find_date_expression_length(tokens("en la tarde"), 0) == 3


@pytest.mark.parametrize("text", ["en familia", "en casa", "en bici", "en Narnia"])
def test_expression_length_is_zero_for_words_that_are_not_dates(text: str) -> None:
    assert find_date_expression_length(tokens(text), 0) == 0


def test_expression_length_is_zero_past_the_end() -> None:
    assert find_date_expression_length(tokens("hoy"), 5) == 0


def test_number_words_share_one_vocabulary() -> None:
    assert find_number_word_value("un") == 1
    assert find_number_word_value("dieciseis") == 16
    assert find_number_word_value("treinta") == 30
    assert find_number_word_value("cuarenta") is None
    assert find_number_word_value("casa") is None

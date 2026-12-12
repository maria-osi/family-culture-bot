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
    interpret_activity_question_phrases,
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


def interpret(question: str, today: date = MONDAY, home_area: str | None = None):
    return interpret_activity_question(
        question, today=today, area_map=AREA_MAP, home_area=home_area
    )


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
        "este",
        "próximo",
        "31/02",
        "31/04",
        "29/02",
        "hoy o mañana",
        "hoy y este sábado",
        "este jueves y 20/12",
        "de hoy a mañana",
        "esta semana, este lunes",
        "esta semana y mañana",
        "la semana que viene y hoy",
        "esta semana y la semana que viene",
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
        ("esta semana", MONDAY, MONDAY, SUNDAY),
        ("esta semana", SATURDAY, SATURDAY, SUNDAY),
        ("la semana que viene", MONDAY, date(2026, 12, 14), date(2026, 12, 20)),
        ("semana que viene", FRIDAY, date(2026, 12, 14), date(2026, 12, 20)),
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


def test_this_week_in_my_area_runs_from_today_to_sunday_in_home_district() -> None:
    result = interpret("¿Qué hay esta semana en mi zona?", MONDAY, "Pinar del Rey")

    assert result == ActivityQuestion(MONDAY, SUNDAY, "Hortaleza")


def test_this_week_on_sunday_is_only_today() -> None:
    result = interpret("esta semana", SUNDAY)

    assert result == ActivityQuestion(SUNDAY, SUNDAY, None)


@pytest.mark.parametrize("today", [MONDAY, SATURDAY, SUNDAY])
def test_next_week_in_my_neighbourhood_runs_monday_to_sunday(today: date) -> None:
    result = interpret("la semana que viene en mi barrio", today, "Retiro")

    assert result == ActivityQuestion(date(2026, 12, 14), date(2026, 12, 20), "Retiro")


def test_this_week_with_named_area() -> None:
    result = interpret("esta semana en Hortaleza")

    assert result == ActivityQuestion(MONDAY, SUNDAY, "Hortaleza")


def test_week_with_another_date_is_unclear() -> None:
    assert interpret("esta semana y mañana") == clarification(
        ClarificationReason.UNCLEAR_DATE
    )


def test_home_neighbourhood_resolves_to_its_district() -> None:
    result = interpret("hoy en mi zona", MONDAY, "Valdebebas")

    assert result == ActivityQuestion(MONDAY, MONDAY, "Hortaleza")


def test_home_area_outside_map_is_used_as_written() -> None:
    result = interpret("hoy en mi barrio", MONDAY, "  Zona-Ficticia ")

    assert result == ActivityQuestion(MONDAY, MONDAY, "Zona-Ficticia")


def test_home_area_in_two_districts_is_ambiguous() -> None:
    assert interpret("hoy en mi zona", MONDAY, "Pinar") == clarification(
        ClarificationReason.AMBIGUOUS_AREA
    )


@pytest.mark.parametrize("home_area", [None, "", "   "])
@pytest.mark.parametrize("question", ["hoy en mi zona", "mi barrio hoy"])
def test_my_area_without_home_area_is_missing_home_area(
    question: str, home_area: str | None
) -> None:
    assert interpret(question, MONDAY, home_area) == clarification(
        ClarificationReason.MISSING_HOME_AREA
    )


def test_missing_home_area_wins_over_missing_date() -> None:
    assert interpret("¿Qué hay en mi zona?") == clarification(
        ClarificationReason.MISSING_HOME_AREA
    )


def test_my_area_with_other_district_is_ambiguous() -> None:
    assert interpret("hoy en mi zona y en Sol", MONDAY, "Valdebebas") == clarification(
        ClarificationReason.AMBIGUOUS_AREA
    )


def test_my_area_with_same_district_searches_in_it() -> None:
    result = interpret("hoy en mi zona o en Hortaleza", MONDAY, "Valdebebas")

    assert result == ActivityQuestion(MONDAY, MONDAY, "Hortaleza")


def test_my_without_zona_or_barrio_is_unknown_area_after_en() -> None:
    assert interpret("hoy en mi casa", MONDAY, "Retiro") == clarification(
        ClarificationReason.UNKNOWN_AREA
    )
    assert interpret("hoy en mi", MONDAY, "Retiro") == clarification(
        ClarificationReason.UNKNOWN_AREA
    )


def test_my_area_does_not_apply_without_the_expression() -> None:
    assert interpret("hoy", MONDAY, "Retiro") == ActivityQuestion(MONDAY, MONDAY, None)


@pytest.mark.parametrize(
    "question", ["esta semana y este finde", "esta semana y este fin de semana"]
)
def test_this_week_and_this_weekend_are_two_dates(question: str) -> None:
    assert interpret(question) == clarification(ClarificationReason.UNCLEAR_DATE)


def interpret_phrases(
    question: str,
    area_phrase: str | None,
    date_phrase: str | None,
    home_area: str | None = None,
    today: date = MONDAY,
):
    return interpret_activity_question_phrases(
        question,
        area_phrase=area_phrase,
        date_phrase=date_phrase,
        today=today,
        area_map=AREA_MAP,
        home_area=home_area,
    )


def test_phrases_resolve_area_and_date_with_local_rules() -> None:
    result = interpret_phrases(
        "el sábado que viene por el centro", "centro", "próximo sábado"
    )

    assert result == ActivityQuestion(SATURDAY, SATURDAY, "Centro")


def test_phrases_unknown_area_asks_area() -> None:
    result = interpret_phrases("hoy en Narnia", "Narnia", "hoy")

    assert result == clarification(ClarificationReason.UNKNOWN_AREA)


def test_phrases_area_missing_from_question_asks_area() -> None:
    result = interpret_phrases("¿Qué hay hoy?", "Retiro", "hoy")

    assert result == clarification(ClarificationReason.UNKNOWN_AREA)


def test_phrases_area_must_match_whole_words_in_question() -> None:
    result = interpret_phrases("Planes en Retiros hoy", "Retiro", "hoy")

    assert result == clarification(ClarificationReason.UNKNOWN_AREA)


def test_phrases_ambiguous_area_asks_area() -> None:
    result = interpret_phrases("Algo en Pinar hoy", "Pinar", "hoy")

    assert result == clarification(ClarificationReason.AMBIGUOUS_AREA)


def test_phrases_area_matches_normalised_text() -> None:
    result = interpret_phrases("¿¡Algo en VALDÉBEBAS!? hoy", "valdebebas", "hoy")

    assert result == ActivityQuestion(MONDAY, MONDAY, "Hortaleza")


def test_phrases_past_date_asks_date() -> None:
    result = interpret_phrases("Algo en Retiro el 1/12/2026", "Retiro", "1/12/2026")

    assert result == clarification(ClarificationReason.PAST_DATE)


@pytest.mark.parametrize("date_phrase", ["hoy y mañana", "algún día"])
def test_phrases_unsupported_date_asks_date(date_phrase: str) -> None:
    result = interpret_phrases("Algo en Retiro", "Retiro", date_phrase)

    assert result == clarification(ClarificationReason.UNCLEAR_DATE)


@pytest.mark.parametrize("area_phrase", ["mi zona", "Mi Barrio", "  MI ZONA. "])
def test_phrases_my_area_uses_home_area(area_phrase: str) -> None:
    result = interpret_phrases(
        "¿Qué hay hoy en mi zona?", area_phrase, "hoy", home_area="Retiro"
    )

    assert result == ActivityQuestion(MONDAY, MONDAY, "Retiro")


def test_phrases_my_area_without_home_area_asks_home_area() -> None:
    result = interpret_phrases("hoy en mi zona", "mi zona", "hoy")

    assert result == clarification(ClarificationReason.MISSING_HOME_AREA)


@pytest.mark.parametrize("blank", [None, "", "   ", "?!. "])
def test_phrases_blank_fields(blank: str | None) -> None:
    assert interpret_phrases("Algo en Retiro hoy", blank, "hoy") == ActivityQuestion(
        MONDAY, MONDAY, None
    )
    assert interpret_phrases("Algo en Retiro hoy", "Retiro", blank) == clarification(
        ClarificationReason.UNCLEAR_DATE
    )


def test_phrases_both_blank_asks_date() -> None:
    assert interpret_phrases("Algo", None, None) == clarification(
        ClarificationReason.UNCLEAR_DATE
    )


def test_phrases_area_failure_wins_over_date_failure() -> None:
    result = interpret_phrases("Algo en Narnia", "Narnia", None)

    assert result == clarification(ClarificationReason.UNKNOWN_AREA)


NEW_MAP = AreaMap(
    {
        "Hortaleza": ("Sanchinarro",),
        "Centro": ("Sol",),
        "Retiro": (),
    }
)


def interpret_new(question: str, today: date = FRIDAY, home_area: str | None = None):
    return interpret_activity_question(
        question, today=today, area_map=NEW_MAP, home_area=home_area
    )


def question_in(district: str | None, start: date, end: date | None = None):
    return ActivityQuestion(start, end or start, district)


@pytest.mark.parametrize(
    "question",
    [
        "sábado por Sanchinarro",
        "sábado cerca de Sanchinarro",
        "sábado alrededor de Sanchinarro",
        "sábado por la zona de Sanchinarro",
        "sábado en el barrio de Sanchinarro",
        "sábado en el distrito de Hortaleza",
        "sábado zona de Sanchinarro",
        "sábado barrio de Sanchinarro",
        "sábado distrito de Hortaleza",
        "Sanchinarro el sábado",
    ],
)
def test_area_formulas_resolve_to_district(question: str) -> None:
    assert interpret_new(question) == question_in("Hortaleza", SATURDAY)


@pytest.mark.parametrize(
    "word",
    [
        "familia",
        "casa",
        "bici",
        "bicicleta",
        "metro",
        "coche",
        "autobús",
        "bus",
        "tren",
        "grupo",
        "inglés",
        "español",
        "francés",
        "directo",
        "vivo",
        "aquí",
    ],
)
def test_non_area_words_after_en_are_not_unknown(word: str) -> None:
    assert interpret_new(f"algo en {word} el sábado") == question_in(None, SATURDAY)
    assert interpret_new(f"algo en la {word} el sábado") == question_in(None, SATURDAY)


@pytest.mark.parametrize(
    ("question", "start", "end"),
    [
        ("algo en dos días", date(2026, 12, 13), None),
        ("algo en 3 días", date(2026, 12, 14), None),
        ("algo en una semana", date(2026, 12, 18), None),
        ("algo en enero", date(2027, 1, 1), date(2027, 1, 31)),
        ("algo en los próximos días", FRIDAY, date(2026, 12, 17)),
        ("algo en un par de días", date(2026, 12, 13), None),
    ],
)
def test_date_expression_after_en_is_not_an_unknown_area(
    question: str, start: date, end: date | None
) -> None:
    assert interpret_new(question) == question_in(None, start, end)


@pytest.mark.parametrize(
    "question",
    [
        "algo por la tarde",
        "algo mañana por favor",
        "algo por Navidad el sábado",
        "algo el sábado por la mañana",
    ],
)
def test_por_alone_does_not_announce_area(question: str) -> None:
    result = interpret_new(question)

    assert result != clarification(ClarificationReason.UNKNOWN_AREA)


def test_por_with_part_of_day_resolves_without_area() -> None:
    assert interpret_new("algo esta tarde por favor") == question_in(None, FRIDAY)
    assert interpret_new("algo el sábado por Navidad") == question_in(None, SATURDAY)


@pytest.mark.parametrize(
    "question",
    [
        "sábado cerca de Narnia",
        "sábado alrededor de Narnia",
        "sábado en la zona de Narnia",
        "sábado zona de Narnia",
        "sábado barrio de Narnia",
        "sábado distrito de Narnia",
        "sábado en el barrio de Narnia",
        "sábado en el distrito de Narnia",
        "sábado en Narnia",
    ],
)
def test_area_formulas_with_unknown_word_ask_area(question: str) -> None:
    assert interpret_new(question) == clarification(ClarificationReason.UNKNOWN_AREA)


def test_unknown_area_is_reported_before_unclear_date() -> None:
    assert interpret_new("cerca de Narnia") == clarification(
        ClarificationReason.UNKNOWN_AREA
    )


@pytest.mark.parametrize(
    "question",
    [
        "esta tarde por mi zona",
        "esta tarde por mi barrio",
        "esta tarde cerca de mi zona",
    ],
)
def test_my_area_with_new_formulas_uses_home_district(question: str) -> None:
    assert interpret_new(question, home_area="Sanchinarro") == question_in(
        "Hortaleza", FRIDAY
    )


def test_my_neighbourhood_near_formula_on_a_weekday() -> None:
    assert interpret_new(
        "el sábado cerca de mi barrio", home_area="Sanchinarro"
    ) == question_in("Hortaleza", SATURDAY)


@pytest.mark.parametrize(
    ("date_phrase", "expected"),
    [
        ("pasado mañana", (date(2026, 12, 13), date(2026, 12, 13))),
        ("del 20 al 22 de diciembre", (date(2026, 12, 20), date(2026, 12, 22))),
        ("en enero", (date(2027, 1, 1), date(2027, 1, 31))),
    ],
)
def test_phrases_accept_new_date_forms(date_phrase: str, expected) -> None:
    result = interpret_activity_question_phrases(
        "pregunta ficticia con Sanchinarro",
        area_phrase="Sanchinarro",
        date_phrase=date_phrase,
        today=FRIDAY,
        area_map=NEW_MAP,
        home_area=None,
    )

    assert result == question_in("Hortaleza", *expected)


@pytest.mark.parametrize(
    ("question", "area_phrase", "district"),
    [
        ("algo en familia mañana", "familia", None),
        ("algo en familia mañana", "en familia", None),
        ("algo en familia mañana", "la familia", None),
        ("algo en casa mañana", "casa", None),
        ("algo en bici mañana", "bici", None),
        ("algo en familia mañana", "", None),
        ("algo en familia mañana", "   ", None),
        ("algo cerca de Sanchinarro mañana", "cerca de Sanchinarro", "Hortaleza"),
        ("algo por Sanchinarro mañana", "por Sanchinarro", "Hortaleza"),
        ("algo en el barrio de Sanchinarro", "barrio de Sanchinarro", "Hortaleza"),
    ],
)
def test_phrases_area_without_place_searches_all_areas(
    question: str, area_phrase: str, district: str | None
) -> None:
    result = interpret_activity_question_phrases(
        question,
        area_phrase=area_phrase,
        date_phrase="mañana",
        today=FRIDAY,
        area_map=NEW_MAP,
        home_area=None,
    )

    assert result == question_in(district, date(2026, 12, 12))

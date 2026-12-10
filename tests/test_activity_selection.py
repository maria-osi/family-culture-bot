from dataclasses import replace
from datetime import date, time
from decimal import Decimal

import pytest

from family_culture_bot.domain.models import CulturalActivity, SearchFilters
from family_culture_bot.domain.select_cultural_activities import (
    select_cultural_activities,
)

REFERENCE_DAY = date(2026, 12, 12)
PREVIOUS_DAY = date(2026, 12, 11)
NEXT_DAY = date(2026, 12, 13)
LATER_DAY = date(2026, 12, 14)
WINDOW_START = date(2026, 12, 11)
WINDOW_END = date(2026, 12, 13)
WINDOW = {"start_date": WINDOW_START, "end_date": WINDOW_END}
ACTIVITY = CulturalActivity(
    title="Taller de papel",
    start_date=REFERENCE_DAY,
    venue="Centro cultural",
    area="Villa de Vallecas",
    source="Agenda municipal de ejemplo",
    source_url="https://example.org/taller",
)


@pytest.mark.parametrize(
    ("activity_fields", "filter_fields", "eligible"),
    [
        ({}, {"areas": ("Centro", " VILLA  DE VALLECAS ")}, True),
        ({}, {"areas": ("Vallecas",)}, False),
        ({"start_date": PREVIOUS_DAY}, {}, False),
        ({"start_date": PREVIOUS_DAY, "end_date": REFERENCE_DAY}, {}, True),
        ({"end_date": NEXT_DAY}, {"start_date": NEXT_DAY}, True),
        ({}, {"start_date": NEXT_DAY}, False),
        ({"start_date": NEXT_DAY}, {"end_date": NEXT_DAY}, True),
        ({"start_date": LATER_DAY}, {"end_date": NEXT_DAY}, False),
        (
            {"start_date": NEXT_DAY},
            {"start_date": NEXT_DAY, "end_date": NEXT_DAY},
            True,
        ),
        ({}, {"end_date": PREVIOUS_DAY}, False),
        ({"start_date": PREVIOUS_DAY}, {"start_date": PREVIOUS_DAY}, False),
        ({"min_age_years": 6, "max_age_years": 10}, {"age_years": 6}, True),
        ({"min_age_years": 6, "max_age_years": 10}, {"age_years": 10}, True),
        ({"min_age_years": 6, "max_age_years": 10}, {"age_years": 5}, False),
        ({"min_age_years": 6, "max_age_years": 10}, {"age_years": 11}, False),
        ({"price_eur": Decimal("4.50")}, {"max_budget_eur": Decimal("4.50")}, True),
        ({"price_eur": Decimal("4.51")}, {"max_budget_eur": Decimal("4.50")}, False),
        (
            {"min_age_years": 6, "price_eur": Decimal(5)},
            {
                "areas": ("Villa de Vallecas",),
                "age_years": 6,
                "max_budget_eur": Decimal(4),
            },
            False,
        ),
    ],
)
def test_selects_compatible_activities(
    activity_fields: dict[str, object], filter_fields: dict[str, object], eligible: bool
) -> None:
    activity = replace(ACTIVITY, **activity_fields)

    selected = select_cultural_activities(
        (activity,), SearchFilters(**filter_fields), reference_date=REFERENCE_DAY
    )

    assert selected == ((activity,) if eligible else ())


def test_combines_filters_for_a_mixed_agenda() -> None:
    compatible = replace(
        ACTIVITY,
        start_date=REFERENCE_DAY,
        end_date=NEXT_DAY,
        min_age_years=6,
        price_eur=Decimal("4.50"),
    )
    activities = (
        replace(compatible, title="Otro distrito", area="Centro"),
        replace(
            compatible, title="Caducada", start_date=PREVIOUS_DAY, end_date=PREVIOUS_DAY
        ),
        compatible,
        replace(compatible, title="Otra edad", min_age_years=7),
        replace(compatible, title="Sobre presupuesto", price_eur=Decimal("4.51")),
    )
    filters = SearchFilters(
        areas=("Villa de Vallecas",),
        start_date=REFERENCE_DAY,
        end_date=NEXT_DAY,
        age_years=6,
        max_budget_eur=Decimal("4.50"),
    )

    assert select_cultural_activities(
        activities, filters, reference_date=REFERENCE_DAY
    ) == (compatible,)


@pytest.mark.parametrize(
    ("activity_fields", "filter_fields", "eligible"),
    [
        ({}, {}, True),
        ({}, {"age_years": 6}, False),
        ({}, {"max_budget_eur": Decimal(5)}, False),
        ({"is_free": False}, {"max_budget_eur": Decimal(5)}, False),
        ({"is_free": True}, {"max_budget_eur": Decimal(0)}, True),
        ({"price_eur": Decimal(0)}, {"max_budget_eur": Decimal(0)}, True),
        ({"min_age_years": 6}, {"age_years": 6}, True),
        ({"min_age_years": 6}, {"age_years": 5}, False),
        ({"max_age_years": 8}, {"age_years": 8}, True),
        ({"max_age_years": 8}, {"age_years": 9}, False),
    ],
)
def test_handles_unconfirmed_activity_fields(
    activity_fields: dict[str, object], filter_fields: dict[str, object], eligible: bool
) -> None:
    activity = replace(ACTIVITY, **activity_fields)

    selected = select_cultural_activities(
        (activity,), SearchFilters(**filter_fields), reference_date=REFERENCE_DAY
    )

    assert selected == ((activity,) if eligible else ())


@pytest.mark.parametrize("prefer_free", [True, False, None])
@pytest.mark.parametrize("age_years", [6, None])
def test_ranks_activities_independently_of_input_order(
    prefer_free: bool | None, age_years: int | None
) -> None:
    confirmed_age = replace(
        ACTIVITY,
        title="Visita al museo",
        start_date=NEXT_DAY,
        min_age_years=5,
        max_age_years=8,
        price_eur=Decimal(8),
    )
    one_age_limit = replace(ACTIVITY, min_age_years=5)
    free = replace(one_age_limit, title="Títeres", is_free=True)
    zero_price = replace(one_age_limit, title="Teatro", price_eur=Decimal(0))
    low_price = replace(one_age_limit, title="Música", price_eur=Decimal(2))
    high_price = replace(one_age_limit, title="Cine", price_eur=Decimal(4))
    unknown_price = replace(
        one_age_limit,
        title="Cuentos",
        address="Calle de Ejemplo",
        ticket_method="En sala",
    )

    expected = (
        (confirmed_age, zero_price, free, low_price, high_price, unknown_price)
        if age_years is not None
        else (zero_price, free, low_price, high_price, confirmed_age, unknown_price)
    )
    activities = (high_price, free, unknown_price, low_price, confirmed_age, zero_price)
    filters = SearchFilters(age_years=age_years, prefer_free=prefer_free)

    for ordering in (activities, reversed(activities)):
        assert (
            select_cultural_activities(ordering, filters, reference_date=REFERENCE_DAY)
            == expected
        )


def test_uses_completeness_then_public_fields_to_break_ranking_ties() -> None:
    complete_later = replace(
        ACTIVITY,
        start_date=NEXT_DAY,
        address="Calle de Ejemplo",
        ticket_method="En sala",
    )
    unknown_time = replace(ACTIVITY, address="Calle de Ejemplo")
    morning = replace(ACTIVITY, start_time=time(10))
    afternoon = replace(morning, start_time=time(16))
    first_title = replace(morning, title="Cuentos", source_url="https://example.org/z")
    first_venue = replace(
        morning, venue="Biblioteca", source_url="https://example.org/z"
    )
    first_area = replace(morning, area="Centro", source_url="https://example.org/z")
    expected = (
        complete_later,
        first_title,
        first_venue,
        first_area,
        morning,
        afternoon,
        unknown_time,
    )

    for ordering in (expected, reversed(expected)):
        assert (
            select_cultural_activities(
                ordering, SearchFilters(), reference_date=REFERENCE_DAY
            )
            == expected
        )


def test_deduplicates_activities_and_keeps_distinct_sessions() -> None:
    morning = replace(ACTIVITY, start_time=time(10))
    complete = replace(
        morning,
        title="  TALLER   de  PAPEL ",
        venue=" centro   CULTURAL",
        area=" VILLA  DE  vallecas ",
        address="Calle de Ejemplo",
        is_free=True,
        source="Segunda ficha de la agenda municipal",
        source_url="https://example.org/ficha-completa",
    )
    afternoon = replace(morning, start_time=time(16))
    midnight = replace(morning, start_time=time(0))
    next_day = replace(morning, start_date=NEXT_DAY)
    unknown_time = ACTIVITY
    duplicate_unknown_time = replace(ACTIVITY, source_url="https://example.org/z")
    activities = (
        morning,
        duplicate_unknown_time,
        complete,
        afternoon,
        midnight,
        next_day,
        unknown_time,
    )
    expected = (complete, midnight, afternoon, next_day, unknown_time)

    for ordering in (activities, reversed(activities)):
        assert (
            select_cultural_activities(
                ordering, SearchFilters(), reference_date=REFERENCE_DAY
            )
            == expected
        )


def test_breaks_representative_ties_even_when_links_match() -> None:
    first = replace(ACTIVITY, address="Calle de Ejemplo 1")
    second = replace(ACTIVITY, address="Calle de Ejemplo 2")

    selected = select_cultural_activities(
        (first, second), SearchFilters(), reference_date=REFERENCE_DAY
    )

    assert selected in ((first,), (second,))
    assert (
        select_cultural_activities(
            (second, first), SearchFilters(), reference_date=REFERENCE_DAY
        )
        == selected
    )


def test_selects_an_eligible_representative_before_deduplicating() -> None:
    eligible = replace(ACTIVITY, is_free=True)
    ineligible = replace(ACTIVITY, address="Calle de Ejemplo", ticket_method="En sala")

    assert select_cultural_activities(
        (ineligible, eligible),
        SearchFilters(max_budget_eur=Decimal(0)),
        reference_date=REFERENCE_DAY,
    ) == (eligible,)


@pytest.mark.parametrize(
    ("activity_fields", "eligible"),
    [
        ({"start_date": date(2026, 7, 7), "end_date": date(2027, 1, 20)}, False),
        ({"start_date": date(2026, 12, 10)}, False),
        ({"start_date": date(2026, 12, 14)}, False),
        ({"start_date": date(2026, 12, 12)}, True),
        ({"start_date": date(2026, 12, 12), "end_date": date(2027, 1, 20)}, True),
        ({"start_date": WINDOW_START}, True),
        ({"start_date": WINDOW_END}, True),
        ({"start_date": date(2026, 12, 10), "end_date": WINDOW_START}, False),
        ({"start_date": date(2026, 12, 10), "end_date": WINDOW_END}, False),
    ],
)
def test_window_requires_occurrence_inside_window(
    activity_fields: dict[str, object], eligible: bool
) -> None:
    activity = replace(ACTIVITY, **activity_fields)

    selected = select_cultural_activities(
        (activity,), SearchFilters(**WINDOW), reference_date=WINDOW_START
    )

    assert selected == ((activity,) if eligible else ())


@pytest.mark.parametrize(
    ("activity_fields", "filter_fields", "eligible"),
    [
        (
            {"start_date": date(2026, 12, 10), "end_date": WINDOW_START},
            {"start_date": WINDOW_START},
            True,
        ),
        (
            {"start_date": date(2026, 12, 10), "end_date": date(2026, 12, 10)},
            {"start_date": WINDOW_START},
            False,
        ),
        (
            {"start_date": date(2026, 12, 12), "end_date": date(2027, 1, 20)},
            {"end_date": WINDOW_END},
            True,
        ),
        (
            {"start_date": date(2026, 12, 14)},
            {"end_date": WINDOW_END},
            False,
        ),
    ],
)
def test_single_ended_window_keeps_overlap(
    activity_fields: dict[str, object], filter_fields: dict[str, object], eligible: bool
) -> None:
    activity = replace(ACTIVITY, **activity_fields)

    selected = select_cultural_activities(
        (activity,), SearchFilters(**filter_fields), reference_date=WINDOW_START
    )

    assert selected == ((activity,) if eligible else ())


def test_ongoing_activity_is_not_expired_without_window() -> None:
    ongoing = replace(
        ACTIVITY, start_date=date(2026, 12, 11), end_date=date(2026, 12, 13)
    )
    expired = replace(
        ACTIVITY,
        title="Caducada",
        start_date=date(2026, 12, 9),
        end_date=date(2026, 12, 11),
    )

    selected = select_cultural_activities(
        (ongoing, expired), SearchFilters(), reference_date=date(2026, 12, 12)
    )

    assert selected == (ongoing,)

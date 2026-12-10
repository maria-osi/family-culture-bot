from dataclasses import replace
from datetime import date, time
from decimal import Decimal

import pytest

from family_culture_bot.domain.models import CulturalActivity, SearchFilters
from family_culture_bot.domain.select_cultural_activities import (
    find_proximity_level,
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
        ({"min_age_years": 3}, {"age_bands": ((3, 5),)}, True),
        ({"min_age_years": 2, "max_age_years": 6}, {"age_bands": ((3, 5),)}, True),
        ({"min_age_years": 4, "max_age_years": 4}, {"age_bands": ((3, 5),)}, True),
        ({"max_age_years": 3}, {"age_bands": ((3, 5),)}, True),
        ({"min_age_years": 5, "max_age_years": 9}, {"age_bands": ((3, 5),)}, True),
        ({"min_age_years": 6, "max_age_years": 12}, {"age_bands": ((3, 5),)}, False),
        ({"min_age_years": 14}, {"age_bands": ((3, 5),)}, False),
        ({"max_age_years": 2}, {"age_bands": ((3, 5),)}, False),
        ({}, {"age_bands": ((3, 5),)}, False),
        ({"min_age_years": 8}, {"age_bands": ((3, 5), (8, 8))}, True),
        ({}, {}, True),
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
        first_title,
        first_venue,
        first_area,
        morning,
        afternoon,
        unknown_time,
        complete_later,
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
    expected = (complete, midnight, afternoon, unknown_time, next_day)

    for ordering in (activities, reversed(activities)):
        assert (
            select_cultural_activities(
                ordering, SearchFilters(), reference_date=REFERENCE_DAY
            )
            == expected
        )


def test_orders_by_date_first_then_by_proximity_within_each_date() -> None:
    def make(title: str, area: str, day: date) -> CulturalActivity:
        return replace(ACTIVITY, title=title, area=area, start_date=day)

    far_early = make("Lejos temprano", "Otra", REFERENCE_DAY)
    home_late = make("Casa tarde", "Centro", NEXT_DAY)
    nearby_early = make("Cerca temprano", "Retiro", REFERENCE_DAY)
    home_early = make("Casa temprano", "Centro", REFERENCE_DAY)
    far_late = make("Lejos tarde", "Otra", NEXT_DAY)
    filters = SearchFilters(home_area="Centro", nearby_areas=("Retiro",))

    selected = select_cultural_activities(
        (far_late, home_late, far_early, nearby_early, home_early),
        filters,
        reference_date=REFERENCE_DAY,
    )

    assert selected == (home_early, nearby_early, far_early, home_late, far_late)
    assert [find_proximity_level(a, filters) for a in selected] == [0, 1, 2, 0, 2]
    assert find_proximity_level(far_early, SearchFilters()) is None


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


HOME = "Distrito Uno"
NEARBY = ("Distrito Dos", "Distrito Tres")


def _in_area(title: str, area: str, **fields: object) -> CulturalActivity:
    return replace(ACTIVITY, title=title, area=area, **fields)


def _titles(activities: tuple[CulturalActivity, ...]) -> list[str]:
    return [activity.title for activity in activities]


def test_orders_activities_by_area_proximity_levels() -> None:
    far = _in_area("Lejos", "Distrito Cinco")
    nearby = _in_area("Cerca", " DISTRITO  tres ")
    home = _in_area("Casa", " distrito uno ")
    filters = SearchFilters(home_area=HOME, nearby_areas=NEARBY)

    for ordering in ((far, nearby, home), (home, nearby, far), (nearby, far, home)):
        selected = select_cultural_activities(
            ordering, filters, reference_date=REFERENCE_DAY
        )

        assert _titles(selected) == ["Casa", "Cerca", "Lejos"]


def test_keeps_relevance_order_within_each_proximity_level() -> None:
    def pair(area: str) -> tuple[CulturalActivity, CulturalActivity]:
        return (
            _in_area(f"{area} cara", area, price_eur=Decimal(9)),
            _in_area(f"{area} barata", area, price_eur=Decimal(1)),
        )

    home_pair, nearby_pair, far_pair = (
        pair(HOME),
        pair(NEARBY[0]),
        pair("Distrito Cinco"),
    )
    filters = SearchFilters(home_area=HOME, nearby_areas=NEARBY)
    without_zones = SearchFilters()

    for ordering in (
        (*far_pair, *nearby_pair, *home_pair),
        (*reversed(home_pair), *reversed(far_pair), *reversed(nearby_pair)),
    ):
        selected = select_cultural_activities(
            ordering, filters, reference_date=REFERENCE_DAY
        )
        for level in (home_pair, nearby_pair, far_pair):
            baseline = select_cultural_activities(
                level, without_zones, reference_date=REFERENCE_DAY
            )
            assert [a for a in selected if a in level] == list(baseline)
        assert _titles(selected) == [
            "Distrito Uno barata",
            "Distrito Uno cara",
            "Distrito Dos barata",
            "Distrito Dos cara",
            "Distrito Cinco barata",
            "Distrito Cinco cara",
        ]


def test_unmatched_area_goes_last_without_dropping_activity() -> None:
    unmatched = _in_area("Sin coincidencia", "Distrito Lejano", price_eur=Decimal(0))
    nearby = _in_area("Cerca", NEARBY[0], price_eur=Decimal(9))
    home = _in_area("Casa", HOME, price_eur=Decimal(9))
    filters = SearchFilters(home_area=HOME, nearby_areas=NEARBY)

    selected = select_cultural_activities(
        (unmatched, nearby, home), filters, reference_date=REFERENCE_DAY
    )

    assert _titles(selected) == ["Casa", "Cerca", "Sin coincidencia"]


def test_without_profile_areas_order_is_unchanged() -> None:
    activities = (
        _in_area("Cara", HOME, price_eur=Decimal(9)),
        _in_area("Barata", "Distrito Cinco", price_eur=Decimal(1)),
        _in_area("Gratis", NEARBY[0], price_eur=Decimal(0)),
    )

    selected = select_cultural_activities(
        activities, SearchFilters(), reference_date=REFERENCE_DAY
    )
    explicit_empty = select_cultural_activities(
        activities,
        SearchFilters(home_area=None, nearby_areas=()),
        reference_date=REFERENCE_DAY,
    )

    assert _titles(selected) == ["Gratis", "Barata", "Cara"]
    assert explicit_empty == selected


def test_area_in_home_and_nearby_counts_as_home() -> None:
    nearby_only = _in_area("Cerca", NEARBY[1], price_eur=Decimal(0))
    repeated = _in_area("Repetida", HOME, price_eur=Decimal(9))
    filters = SearchFilters(home_area=HOME, nearby_areas=(NEARBY[1], HOME.upper()))

    selected = select_cultural_activities(
        (nearby_only, repeated), filters, reference_date=REFERENCE_DAY
    )

    assert _titles(selected) == ["Repetida", "Cerca"]


def test_uses_only_the_level_that_exists_in_the_profile() -> None:
    home = _in_area("Casa", HOME, price_eur=Decimal(9))
    nearby = _in_area("Cerca", NEARBY[0], price_eur=Decimal(5))
    far = _in_area("Lejos", "Distrito Cinco", price_eur=Decimal(0))

    only_home = select_cultural_activities(
        (far, nearby, home),
        SearchFilters(home_area=HOME),
        reference_date=REFERENCE_DAY,
    )
    only_nearby = select_cultural_activities(
        (far, home, nearby),
        SearchFilters(nearby_areas=NEARBY),
        reference_date=REFERENCE_DAY,
    )

    assert _titles(only_home) == ["Casa", "Lejos", "Cerca"]
    assert _titles(only_nearby) == ["Cerca", "Lejos", "Casa"]

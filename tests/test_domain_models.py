from dataclasses import replace
from datetime import date, time
from decimal import Decimal
from traceback import format_exception

import pytest

from family_culture_bot.domain.errors import DomainError
from family_culture_bot.domain.models import CulturalActivity, SearchFilters

DAY = date(2026, 12, 12)
PREVIOUS_DAY = date(2026, 12, 11)
ACTIVITY = CulturalActivity(
    title="Taller de papel",
    start_date=DAY,
    venue="Centro cultural de ejemplo",
    area="Madrid",
    source="Agenda de ejemplo",
    source_url="https://example.org/taller",
)


def test_search_filters_keep_explicit_values() -> None:
    filters = SearchFilters(
        areas=("Madrid",),
        start_date=DAY,
        end_date=DAY,
        age_years=0,
        max_distance_km=1.5,
        max_budget_eur=Decimal(0),
        prefer_free=False,
        interests=("papel",),
    )

    assert filters.areas == ("Madrid",)
    assert filters.start_date == filters.end_date == DAY
    assert filters.age_years == 0
    assert filters.max_distance_km == 1.5
    assert filters.max_budget_eur == Decimal(0)
    assert filters.prefer_free is False
    assert filters.interests == ("papel",)
    assert SearchFilters().max_budget_eur is None


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"start_date": DAY, "end_date": PREVIOUS_DAY}, "dates"),
        ({"age_years": -1}, "age"),
        ({"age_years": True}, "age"),
        ({"max_distance_km": 0.0}, "distance"),
        ({"max_distance_km": float("inf")}, "distance"),
        ({"max_distance_km": True}, "distance"),
        ({"max_budget_eur": Decimal("-0.01")}, "budget"),
        ({"max_budget_eur": Decimal("NaN")}, "budget"),
        ({"max_budget_eur": True}, "budget"),
        ({"prefer_free": 1}, "prefer_free"),
        ({"areas": ("Madrid", " ")}, "areas"),
        ({"interests": ("",)}, "interests"),
        ({"home_area": " "}, "proximity"),
        ({"home_area": 3}, "proximity"),
        ({"nearby_areas": ("Zona B", "")}, "proximity"),
    ],
)
def test_search_filters_reject_inconsistent_values(
    fields: dict[str, object], code: str
) -> None:
    with pytest.raises(DomainError) as error:
        SearchFilters(**fields)

    assert error.value.code == f"filters.{code}.invalid"


def test_cultural_activity_keeps_source_and_distinguishes_unknown_fields() -> None:
    confirmed = replace(
        ACTIVITY,
        end_date=DAY,
        start_time=time(10, 30),
        address="Calle de Ejemplo 1",
        ticket_method="Inscripción en línea",
        registration_deadline=PREVIOUS_DAY,
        eligibility_rules="Acompañamiento adulto",
        short_description="Plegado de papel",
        min_age_years=0,
        price_eur=Decimal(0),
        is_free=True,
    )

    assert confirmed.source == "Agenda de ejemplo"
    assert confirmed.source_url == "https://example.org/taller"
    assert confirmed.end_date == DAY
    assert confirmed.start_time == time(10, 30)
    assert confirmed.address == "Calle de Ejemplo 1"
    assert confirmed.ticket_method == "Inscripción en línea"
    assert confirmed.registration_deadline == PREVIOUS_DAY
    assert confirmed.eligibility_rules == "Acompañamiento adulto"
    assert confirmed.short_description == "Plegado de papel"
    assert confirmed.min_age_years == 0
    assert confirmed.max_age_years is None
    assert confirmed.price_eur == Decimal(0)
    assert confirmed.is_free is True
    assert ACTIVITY.min_age_years is None
    assert ACTIVITY.price_eur is None
    assert ACTIVITY.is_free is None


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"title": " "}, "text"),
        ({"end_date": PREVIOUS_DAY}, "dates"),
        ({"start_time": "10:30"}, "start_time"),
        ({"min_age_years": -1}, "age"),
        ({"min_age_years": 9, "max_age_years": 5}, "age"),
        ({"price_eur": Decimal("-0.01")}, "price"),
        ({"price_eur": Decimal(1), "is_free": True}, "price"),
        ({"source_url": "ftp://example.org/taller"}, "source_url"),
        ({"source_url": "https:///taller"}, "source_url"),
    ],
)
def test_cultural_activity_rejects_inconsistent_values(
    fields: dict[str, object], code: str
) -> None:
    with pytest.raises(DomainError) as error:
        replace(ACTIVITY, **fields)

    assert error.value.code == f"activity.{code}.invalid"


def test_cultural_activity_keeps_the_url_parser_failure_private() -> None:
    with pytest.raises(DomainError) as caught:
        replace(ACTIVITY, source_url="https://[example.org/taller")

    error = caught.value
    assert error.code == "activity.source_url.invalid"
    assert isinstance(error.cause, ValueError)
    assert str(error.cause) not in "".join(format_exception(error))


def test_search_filters_proximity_error_and_repr_hide_the_area_values() -> None:
    marker = "zona-secreta-unica"
    filters = SearchFilters(home_area=marker, nearby_areas=(marker,))

    assert marker not in repr(filters)
    with pytest.raises(DomainError) as error:
        SearchFilters(home_area=marker, nearby_areas=(marker, " "))

    assert error.value.code == "filters.proximity.invalid"
    assert marker not in str(error.value)

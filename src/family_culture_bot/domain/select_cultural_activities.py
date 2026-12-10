from collections.abc import Iterable
from datetime import date, time
from decimal import Decimal

from .models import CulturalActivity, SearchFilters

type _ActivitySession = tuple[str, str, str, date, time | None]


def _normalized_text(value: str) -> str:
    return " ".join(value.casefold().split())


def _effective_price(activity: CulturalActivity) -> Decimal | None:
    if activity.is_free is True:
        return Decimal(0)
    return activity.price_eur


def _matches_age(activity: CulturalActivity, age: int) -> bool:
    minimum = activity.min_age_years
    maximum = activity.max_age_years
    return (
        (minimum is not None or maximum is not None)
        and (minimum is None or minimum <= age)
        and (maximum is None or age <= maximum)
    )


def _overlaps_age_bands(
    activity: CulturalActivity, bands: tuple[tuple[int, int], ...]
) -> bool:
    minimum = activity.min_age_years
    maximum = activity.max_age_years
    if minimum is None and maximum is None:
        return False
    return any(
        (minimum is None or minimum <= high) and (maximum is None or low <= maximum)
        for low, high in bands
    )


def _is_in_period(
    activity: CulturalActivity, filters: SearchFilters, earliest_end: date
) -> bool:
    if filters.start_date is not None and filters.end_date is not None:
        return earliest_end <= activity.start_date <= filters.end_date
    if (activity.end_date or activity.start_date) < earliest_end:
        return False
    return filters.end_date is None or activity.start_date <= filters.end_date


def _is_eligible(
    activity: CulturalActivity,
    filters: SearchFilters,
    areas: set[str],
    earliest_end: date,
) -> bool:
    if areas and _normalized_text(activity.area) not in areas:
        return False
    if not _is_in_period(activity, filters, earliest_end):
        return False
    if filters.age_years is not None and not _matches_age(activity, filters.age_years):
        return False
    if filters.age_bands and not _overlaps_age_bands(activity, filters.age_bands):
        return False
    if filters.max_budget_eur is not None:
        price = _effective_price(activity)
        return price is not None and price <= filters.max_budget_eur
    return True


def _session_key(activity: CulturalActivity) -> _ActivitySession:
    return (
        _normalized_text(activity.title),
        _normalized_text(activity.venue),
        _normalized_text(activity.area),
        activity.start_date,
        activity.start_time,
    )


def _optional_fields(activity: CulturalActivity) -> tuple:
    return (
        activity.min_age_years,
        activity.max_age_years,
        activity.price_eur,
        activity.is_free,
        activity.end_date,
        activity.start_time,
        activity.address,
        activity.ticket_method,
        activity.registration_deadline,
        activity.eligibility_rules,
        activity.short_description,
    )


def _completeness(activity: CulturalActivity) -> int:
    return sum(value is not None for value in _optional_fields(activity))


def _public_order(activity: CulturalActivity) -> tuple:
    title, venue, area, start_date, start_time = _session_key(activity)
    return (
        start_date,
        start_time is None,
        start_time.isoformat() if start_time is not None else "",
        title,
        venue,
        area,
        activity.source_url,
        activity.title,
        activity.venue,
        activity.area,
        activity.source,
        tuple((value is None, str(value)) for value in _optional_fields(activity)),
        start_time.fold if start_time is not None else 0,
    )


def _representative_order(activity: CulturalActivity) -> tuple:
    return -_completeness(activity), _public_order(activity)


def _proximity_level(
    activity: CulturalActivity, home_area: str | None, nearby_areas: frozenset[str]
) -> int:
    area = _normalized_text(activity.area)
    if home_area is not None and area == home_area:
        return 0
    return 1 if area in nearby_areas else 2


def find_proximity_level(
    activity: CulturalActivity, filters: SearchFilters
) -> int | None:
    """0 en la zona de residencia, 1 en zonas cercanas, 2 el resto.

    Devuelve None si el perfil no define zonas.
    """
    if filters.home_area is None and not filters.nearby_areas:
        return None
    home_area = (
        _normalized_text(filters.home_area) if filters.home_area is not None else None
    )
    nearby_areas = frozenset(_normalized_text(area) for area in filters.nearby_areas)
    return _proximity_level(activity, home_area, nearby_areas)


def _relevance_order(
    activity: CulturalActivity,
    filters: SearchFilters,
    home_area: str | None,
    nearby_areas: frozenset[str],
) -> tuple:
    age_limits = 0
    if filters.age_years is not None:
        age_limits = sum(
            value is not None
            for value in (activity.min_age_years, activity.max_age_years)
        )
    price = _effective_price(activity)
    # Todas las fichas comparten el nivel de confianza de la agenda municipal.
    return (
        activity.start_date,
        _proximity_level(activity, home_area, nearby_areas),
        -age_limits,
        filters.prefer_free is True and price != 0,
        price is None,
        price,
        -_completeness(activity),
        _public_order(activity),
    )


def select_cultural_activities(
    activities: Iterable[CulturalActivity],
    filters: SearchFilters,
    *,
    reference_date: date,
) -> tuple[CulturalActivity, ...]:
    areas = {_normalized_text(area) for area in filters.areas}
    earliest_end = max(reference_date, filters.start_date or reference_date)
    representatives: dict[_ActivitySession, CulturalActivity] = {}
    for activity in activities:
        if not _is_eligible(activity, filters, areas, earliest_end):
            continue
        session = _session_key(activity)
        current = representatives.get(session)
        if current is None or _representative_order(activity) < _representative_order(
            current
        ):
            representatives[session] = activity

    home_area = (
        _normalized_text(filters.home_area) if filters.home_area is not None else None
    )
    nearby_areas = frozenset(_normalized_text(area) for area in filters.nearby_areas)
    return tuple(
        sorted(
            representatives.values(),
            key=lambda activity: _relevance_order(
                activity, filters, home_area, nearby_areas
            ),
        )
    )

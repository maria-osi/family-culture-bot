from dataclasses import dataclass, field
from datetime import date, time
from decimal import Decimal
from math import isfinite
from urllib.parse import urlsplit

from .errors import ErrorLabel, ErrorReason, domain_error


def _has_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _valid_date_range(start: date | None, end: date | None) -> bool:
    return (
        (start is None or type(start) is date)
        and (end is None or type(end) is date)
        and (start is None or end is None or start <= end)
    )


def _valid_age(value: int | None) -> bool:
    return value is None or (type(value) is int and value >= 0)


def _valid_age_bands(values: tuple[tuple[int, int], ...]) -> bool:
    return isinstance(values, tuple) and all(
        isinstance(band, tuple)
        and len(band) == 2
        and all(type(value) is int and value >= 0 for value in band)
        and band[0] <= band[1]
        for band in values
    )


def _valid_euros(value: Decimal | None) -> bool:
    return value is None or (
        isinstance(value, Decimal) and value.is_finite() and value >= 0
    )


def _valid_distance(value: float | None) -> bool:
    if value is None:
        return True
    if type(value) is int:
        return value > 0
    return isinstance(value, float) and isfinite(value) and value > 0


def _valid_terms(values: tuple[str, ...]) -> bool:
    return isinstance(values, tuple) and all(_has_text(value) for value in values)


def _validate_web_url(url: str) -> None:
    if not isinstance(url, str) or any(
        char.isspace() or ord(char) < 32 for char in url
    ):
        raise domain_error(ErrorLabel.ACTIVITY_SOURCE_URL, ErrorReason.INVALID)
    try:
        parts = urlsplit(url)
        valid = parts.scheme in {"http", "https"} and bool(parts.hostname)
    except ValueError as cause:
        raise domain_error(
            ErrorLabel.ACTIVITY_SOURCE_URL, ErrorReason.INVALID, cause=cause
        ) from None
    if not valid:
        raise domain_error(ErrorLabel.ACTIVITY_SOURCE_URL, ErrorReason.INVALID)


@dataclass(frozen=True, slots=True, init=False)
class FamilyProfile:
    display_name: str = field(repr=False)

    def __init__(self, display_name: object) -> None:
        if not isinstance(display_name, str) or not display_name.strip():
            raise domain_error(ErrorLabel.PROFILE_DISPLAY_NAME, ErrorReason.INVALID)
        object.__setattr__(self, "display_name", display_name.strip())


@dataclass(frozen=True, slots=True, kw_only=True)
class SearchFilters:
    areas: tuple[str, ...] = ()
    start_date: date | None = None
    end_date: date | None = None
    age_years: int | None = None
    age_bands: tuple[tuple[int, int], ...] = ()
    max_distance_km: float | None = None
    max_budget_eur: Decimal | None = None
    prefer_free: bool | None = None
    interests: tuple[str, ...] = ()
    home_area: str | None = field(default=None, repr=False)
    nearby_areas: tuple[str, ...] = field(default=(), repr=False)

    def __post_init__(self) -> None:
        if not _valid_date_range(self.start_date, self.end_date):
            raise domain_error(ErrorLabel.FILTERS_DATES, ErrorReason.INVALID)
        if not _valid_age(self.age_years):
            raise domain_error(ErrorLabel.FILTERS_AGE, ErrorReason.INVALID)
        if not _valid_age_bands(self.age_bands):
            raise domain_error(ErrorLabel.FILTERS_AGE, ErrorReason.INVALID)
        if not _valid_distance(self.max_distance_km):
            raise domain_error(ErrorLabel.FILTERS_DISTANCE, ErrorReason.INVALID)
        if not _valid_euros(self.max_budget_eur):
            raise domain_error(ErrorLabel.FILTERS_BUDGET, ErrorReason.INVALID)
        if self.prefer_free is not None and type(self.prefer_free) is not bool:
            raise domain_error(ErrorLabel.FILTERS_PREFER_FREE, ErrorReason.INVALID)
        if not _valid_terms(self.areas):
            raise domain_error(ErrorLabel.FILTERS_AREAS, ErrorReason.INVALID)
        if not _valid_terms(self.interests):
            raise domain_error(ErrorLabel.FILTERS_INTERESTS, ErrorReason.INVALID)
        if (self.home_area is not None and not _has_text(self.home_area)) or (
            not _valid_terms(self.nearby_areas)
        ):
            raise domain_error(ErrorLabel.FILTERS_PROXIMITY, ErrorReason.INVALID)


@dataclass(frozen=True, slots=True, kw_only=True)
class CulturalActivity:
    title: str
    start_date: date
    venue: str
    area: str
    source: str
    source_url: str
    min_age_years: int | None = None
    max_age_years: int | None = None
    price_eur: Decimal | None = None
    is_free: bool | None = None
    end_date: date | None = None
    start_time: time | None = None
    address: str | None = None
    ticket_method: str | None = None
    registration_deadline: date | None = None
    eligibility_rules: str | None = None
    short_description: str | None = None

    def __post_init__(self) -> None:
        required_text = (self.title, self.venue, self.area, self.source)
        optional_text = (
            self.address,
            self.ticket_method,
            self.eligibility_rules,
            self.short_description,
        )
        if not all(map(_has_text, required_text)) or not all(
            value is None or _has_text(value) for value in optional_text
        ):
            raise domain_error(ErrorLabel.ACTIVITY_TEXT, ErrorReason.INVALID)
        if (
            self.start_date is None
            or not _valid_date_range(self.start_date, self.end_date)
            or (
                self.registration_deadline is not None
                and type(self.registration_deadline) is not date
            )
        ):
            raise domain_error(ErrorLabel.ACTIVITY_DATES, ErrorReason.INVALID)
        if self.start_time is not None and not isinstance(self.start_time, time):
            raise domain_error(ErrorLabel.ACTIVITY_START_TIME, ErrorReason.INVALID)
        if (
            not _valid_age(self.min_age_years)
            or not _valid_age(self.max_age_years)
            or (
                self.min_age_years is not None
                and self.max_age_years is not None
                and self.min_age_years > self.max_age_years
            )
        ):
            raise domain_error(ErrorLabel.ACTIVITY_AGE, ErrorReason.INVALID)
        if (
            not _valid_euros(self.price_eur)
            or (self.is_free is not None and type(self.is_free) is not bool)
            or (
                self.price_eur is not None
                and self.is_free is not None
                and self.is_free != (self.price_eur == 0)
            )
        ):
            raise domain_error(ErrorLabel.ACTIVITY_PRICE, ErrorReason.INVALID)
        _validate_web_url(self.source_url)

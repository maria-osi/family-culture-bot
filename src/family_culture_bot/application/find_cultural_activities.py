from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True, slots=True, kw_only=True)
class CulturalActivitySummary:
    title: str
    start_date: date
    venue: str
    area: str
    source: str
    source_url: str
    end_date: date | None = None
    start_time: time | None = None
    min_age_years: int | None = None
    max_age_years: int | None = None
    price_eur: Decimal | None = None
    is_free: bool | None = None


@dataclass(frozen=True, slots=True)
class ActivitySearchResult:
    activities: tuple[CulturalActivitySummary, ...]
    rejected_count: int


class ActivitySourceError(RuntimeError):
    def __init__(self, *, cause: BaseException | None = None) -> None:
        super().__init__("No se pudo consultar la fuente de actividades.")
        self.cause = cause


class ActivitySource(Protocol):
    def find_cultural_activities(self) -> ActivitySearchResult: ...


def find_cultural_activities(source: ActivitySource) -> ActivitySearchResult:
    return source.find_cultural_activities()

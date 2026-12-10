import json
from dataclasses import replace
from datetime import date, time
from decimal import Decimal

from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchFilters,
    ActivitySearchResult,
    ActivitySourceError,
    CulturalActivitySummary,
    find_cultural_activities,
)
from family_culture_bot.infrastructure.sources.madrid_activity_source import (
    MadridActivitySource,
)

REFERENCE_DAY = date(2026, 12, 12)
NEXT_DAY = date(2026, 12, 13)
ACTIVITY = CulturalActivitySummary(
    title="Taller ficticio",
    venue="Centro cultural de ejemplo",
    area="Centro",
    start_date=REFERENCE_DAY,
    end_date=NEXT_DAY,
    start_time=time(10),
    source="Ayuntamiento de Madrid",
    source_url="https://www.madrid.es/taller-ficticio",
    min_age_years=6,
    max_age_years=10,
    price_eur=Decimal("4.50"),
    is_free=False,
)


class Agenda:
    def __init__(self, result: ActivitySearchResult) -> None:
        self.result = result

    def find_cultural_activities(self) -> ActivitySearchResult:
        return self.result


def test_returns_selected_summaries_and_source_rejected_count() -> None:
    free_activity = replace(
        ACTIVITY,
        title="Lectura ficticia",
        source_url="https://www.madrid.es/lectura-ficticia",
        price_eur=None,
        is_free=True,
    )
    agenda = Agenda(
        ActivitySearchResult(
            activities=(
                ACTIVITY,
                replace(ACTIVITY, title="Otro distrito", area="Retiro"),
                replace(
                    ACTIVITY,
                    title="Fuera de ventana por antes",
                    start_date=date(2026, 12, 11),
                    end_date=None,
                ),
                replace(
                    ACTIVITY,
                    title="Fuera de ventana",
                    start_date=date(2026, 12, 14),
                    end_date=None,
                ),
                replace(ACTIVITY, title="Otra edad", min_age_years=7),
                replace(ACTIVITY, title="Sobre presupuesto", price_eur=Decimal("4.51")),
                free_activity,
            ),
            rejected_count=3,
        )
    )
    filters = ActivitySearchFilters(
        areas=(" centro ",),
        start_date=REFERENCE_DAY,
        end_date=NEXT_DAY,
        age_years=6,
        max_budget_eur=Decimal("4.50"),
        prefer_free=True,
    )

    result = find_cultural_activities(agenda, filters, reference_date=REFERENCE_DAY)

    assert result == ActivitySearchResult((free_activity, ACTIVITY), 3)


def test_selects_from_madrid_agenda() -> None:
    event = {
        "title": ACTIVITY.title,
        "dtstart": "2026-12-12 00:00:00",
        "dtend": "2026-12-13 00:00:00",
        "time": "10:00",
        "event-location": ACTIVITY.venue,
        "address": {
            "district": {"@id": "https://datos.madrid.es/territorio/Distrito/Centro"}
        },
        "link": ACTIVITY.source_url,
        "free": 1,
    }
    entries = [
        event,
        event.copy(),
        {**event, "title": "Precio desconocido", "free": 0},
        {},
    ]
    payload = json.dumps({"@graph": entries}).encode()
    filters = ActivitySearchFilters(
        areas=("Centro",), start_date=NEXT_DAY, max_budget_eur=Decimal(0)
    )

    result = find_cultural_activities(
        MadridActivitySource(lambda: payload), filters, reference_date=REFERENCE_DAY
    )

    expected = replace(
        ACTIVITY, min_age_years=None, max_age_years=None, price_eur=None, is_free=True
    )
    assert result == ActivitySearchResult((expected,), 1)


def test_returns_empty_results_for_no_matches() -> None:
    filters = ActivitySearchFilters(areas=("Retiro",))
    empty_agenda = Agenda(ActivitySearchResult((), 0))
    incompatible_agenda = Agenda(ActivitySearchResult((ACTIVITY,), 0))

    assert find_cultural_activities(
        empty_agenda, filters, reference_date=REFERENCE_DAY
    ) == ActivitySearchResult((), 0, agenda_was_empty=True)
    assert find_cultural_activities(
        incompatible_agenda, filters, reference_date=REFERENCE_DAY
    ) == ActivitySearchResult((), 0, agenda_was_empty=False)


def test_preserves_source_error() -> None:
    cause = TimeoutError("Tiempo de espera de la agenda ficticia")
    error = ActivitySourceError(cause=cause)

    class UnavailableAgenda:
        def find_cultural_activities(self) -> ActivitySearchResult:
            raise error

    try:
        find_cultural_activities(
            UnavailableAgenda(),
            ActivitySearchFilters(areas=("Centro",)),
            reference_date=REFERENCE_DAY,
        )
    except ActivitySourceError as caught:
        assert caught is error
        assert caught.cause is cause
    else:
        raise AssertionError("La búsqueda debe propagar el fallo de la agenda")


def test_accepts_source_as_the_only_argument() -> None:
    future_activity = replace(ACTIVITY, start_date=date.max, end_date=None)
    agenda = Agenda(ActivitySearchResult((future_activity,), 0))

    assert find_cultural_activities(agenda) == ActivitySearchResult(
        (future_activity,), 0
    )


def test_only_dates_inside_window_are_kept() -> None:
    link = "https://www.madrid.es/misma-actividad"
    entries = [
        {
            "title": "Taller repetido",
            "dtstart": f"2026-12-{day} 00:00:00",
            "event-location": "Centro cultural de ejemplo",
            "address": {
                "district": {
                    "@id": "https://datos.madrid.es/territorio/Distrito/Centro"
                }
            },
            "link": link,
            "free": 1,
        }
        for day in ("05", "12", "21")
    ]
    payload = json.dumps({"@graph": entries}).encode()
    filters = ActivitySearchFilters(
        start_date=date(2026, 12, 11), end_date=date(2026, 12, 13)
    )

    result = find_cultural_activities(
        MadridActivitySource(lambda: payload),
        filters,
        reference_date=date(2026, 12, 11),
    )

    assert [(a.source_url, a.start_date) for a in result.activities] == [
        (link, date(2026, 12, 12))
    ]


def test_search_filters_carry_home_and_nearby_areas_to_the_ordering() -> None:
    far = replace(ACTIVITY, title="Lejos", area="Otra", source_url="https://x.es/a")
    near = replace(ACTIVITY, title="Cerca", area="Retiro", source_url="https://x.es/b")
    home = replace(ACTIVITY, title="Casa", area="Centro", source_url="https://x.es/c")
    agenda = Agenda(ActivitySearchResult((far, near, home), 0))

    result = find_cultural_activities(
        agenda,
        ActivitySearchFilters(
            start_date=REFERENCE_DAY,
            end_date=NEXT_DAY,
            home_area="centro ",
            nearby_areas=("RETIRO",),
        ),
        reference_date=REFERENCE_DAY,
    )

    assert [a.title for a in result.activities] == ["Casa", "Cerca", "Lejos"]


def test_search_filters_hide_areas_from_repr() -> None:
    filters = ActivitySearchFilters(home_area="Zona Uno", nearby_areas=("Zona Dos",))

    assert "Zona" not in repr(filters)


def test_proximity_areas_do_not_exclude_activities() -> None:
    other = replace(ACTIVITY, area="Otra", source_url="https://x.es/o")
    agenda = Agenda(ActivitySearchResult((other,), 0))

    result = find_cultural_activities(
        agenda,
        ActivitySearchFilters(home_area="Centro", nearby_areas=("Retiro",)),
        reference_date=REFERENCE_DAY,
    )

    assert len(result.activities) == 1

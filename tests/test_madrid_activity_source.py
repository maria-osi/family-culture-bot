import json
from datetime import date
from traceback import format_exception

import pytest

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


def test_normalizes_madrid_activities() -> None:
    municipal_link = "https://www.madrid.es/actividad-ficticia"
    event = {
        "title": "Taller ficticio",
        "dtstart": "2026-12-19 00:00:00",
        "event-location": "Centro cultural de ejemplo",
        "address": {
            "district": {"@id": "https://datos.madrid.es/territorio/Distrito/Centro"}
        },
        "link": municipal_link,
        "free": 1,
    }
    entries = [
        event,
        {**event, "title": ""},
        {**event, "link": "https://example.org/actividad-ficticia"},
    ]
    payload = json.dumps({"@graph": entries}).encode()

    result = find_cultural_activities(
        MadridActivitySource(lambda: payload), reference_date=date(2026, 12, 19)
    )

    assert result == ActivitySearchResult(
        activities=(
            CulturalActivitySummary(
                title="Taller ficticio",
                start_date=date(2026, 12, 19),
                venue="Centro cultural de ejemplo",
                area="Centro",
                source="Ayuntamiento de Madrid",
                source_url=municipal_link,
                is_free=True,
            ),
        ),
        rejected_count=2,
    )


def test_accepts_empty_madrid_agenda() -> None:
    result = find_cultural_activities(MadridActivitySource(lambda: b'{"@graph": []}'))

    assert result == ActivitySearchResult(
        activities=(), rejected_count=0, agenda_was_empty=True
    )


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(TimeoutError("detalle-sintetico"), id="transport"),
        pytest.param(b'{"@graph": "detalle-sintetico"}', id="invalid-structure"),
        pytest.param(
            b'{"@graph": [{"title": "detalle-sintetico"}]}', id="all-rejected"
        ),
    ],
)
def test_reports_madrid_source_failure(response: bytes | TimeoutError) -> None:
    def download() -> bytes:
        if isinstance(response, TimeoutError):
            raise response
        return response

    with pytest.raises(ActivitySourceError) as caught:
        find_cultural_activities(MadridActivitySource(download))

    assert caught.value.cause is not None
    assert "detalle-sintetico" not in str(caught.value)
    assert "detalle-sintetico" not in "".join(format_exception(caught.value))


def test_keeps_date_range_and_search_excludes_started_series() -> None:
    event = {
        "title": "Serie ficticia",
        "dtstart": "2026-07-07 00:00:00",
        "dtend": "2027-01-20 00:00:00",
        "event-location": "Centro cultural de ejemplo",
        "address": {
            "district": {"@id": "https://datos.madrid.es/territorio/Distrito/Centro"}
        },
        "link": "https://www.madrid.es/serie-ficticia",
        "free": 1,
    }
    payload = json.dumps({"@graph": [event]}).encode()
    source = MadridActivitySource(lambda: payload)
    window = ActivitySearchFilters(
        start_date=date(2026, 12, 11), end_date=date(2026, 12, 13)
    )

    kept = find_cultural_activities(source, reference_date=date(2026, 7, 7))
    searched = find_cultural_activities(
        source, window, reference_date=date(2026, 12, 11)
    )

    assert kept.activities[0].start_date == date(2026, 7, 7)
    assert kept.activities[0].end_date == date(2027, 1, 20)
    assert searched.activities == ()

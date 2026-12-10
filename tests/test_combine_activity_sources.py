import json
from datetime import date

import pytest

from family_culture_bot.application.combine_activity_sources import (
    CombinedActivitySource,
)
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchFilters,
    ActivitySearchResult,
    ActivitySourceError,
    CulturalActivitySummary,
    find_cultural_activities,
)
from family_culture_bot.infrastructure.sources.madrid_activity_source import (
    MadridActivitySource,
    madrid_libraries_source,
)

DAY = date(2026, 12, 19)


def agenda_entry(**changes: object) -> dict[str, object]:
    return {
        "title": "Cuentacuentos ficticio",
        "dtstart": "2026-12-19 00:00:00.0",
        "event-location": "Biblioteca de ejemplo",
        "address": {
            "district": {"@id": "https://datos.madrid.es/territorio/Distrito/Centro"}
        },
        "link": "http://www.madrid.es/actividad-ficticia",
        "free": 1,
        **changes,
    }


def payload(*entries: dict[str, object]) -> bytes:
    return json.dumps({"@graph": list(entries)}).encode()


class FailingSource:
    def find_cultural_activities(self) -> ActivitySearchResult:
        raise ActivitySourceError(cause=TimeoutError("detalle-sintetico"))


def test_libraries_activities_use_the_same_format_and_their_own_provenance() -> None:
    source = madrid_libraries_source(lambda: payload(agenda_entry()))

    result = find_cultural_activities(source, reference_date=DAY)

    assert result.activities == (
        CulturalActivitySummary(
            title="Cuentacuentos ficticio",
            start_date=DAY,
            venue="Biblioteca de ejemplo",
            area="Centro",
            source="Bibliotecas Municipales de Madrid",
            source_url="http://www.madrid.es/actividad-ficticia",
            is_free=True,
        ),
    )


def test_combined_sources_pass_through_window_and_selection() -> None:
    inside = agenda_entry()
    outside = agenda_entry(title="Taller fuera", dtstart="2026-12-30 00:00:00.0")
    combined = CombinedActivitySource(
        (
            MadridActivitySource(lambda: payload(inside)),
            madrid_libraries_source(lambda: payload(outside)),
        )
    )

    result = find_cultural_activities(
        combined,
        ActivitySearchFilters(start_date=DAY, end_date=DAY),
        reference_date=DAY,
    )

    assert [activity.title for activity in result.activities] == [
        "Cuentacuentos ficticio"
    ]
    assert result.failed_source_count == 0


def test_a_failing_source_does_not_block_the_others() -> None:
    combined = CombinedActivitySource(
        (FailingSource(), madrid_libraries_source(lambda: payload(agenda_entry())))
    )

    result = find_cultural_activities(combined, reference_date=DAY)

    assert len(result.activities) == 1
    assert result.failed_source_count == 1
    assert not result.agenda_was_empty


def test_all_sources_failing_is_a_source_failure() -> None:
    combined = CombinedActivitySource((FailingSource(), FailingSource()))

    with pytest.raises(ActivitySourceError) as error:
        combined.find_cultural_activities()

    assert isinstance(error.value.cause, TimeoutError)


def test_same_activity_in_two_sources_appears_once() -> None:
    entry = agenda_entry()
    combined = CombinedActivitySource(
        (
            MadridActivitySource(lambda: payload(entry)),
            madrid_libraries_source(lambda: payload(entry)),
        )
    )

    result = find_cultural_activities(combined, reference_date=DAY)

    assert len(result.activities) == 1


def test_counts_rejections_and_empty_agendas_across_sources() -> None:
    combined = CombinedActivitySource(
        (
            MadridActivitySource(lambda: payload()),
            madrid_libraries_source(
                lambda: payload(agenda_entry(), agenda_entry(title=""))
            ),
        )
    )

    result = combined.find_cultural_activities()

    assert result.rejected_count == 1
    assert not result.agenda_was_empty

    empty = CombinedActivitySource(
        (
            MadridActivitySource(lambda: payload()),
            madrid_libraries_source(lambda: payload()),
        )
    ).find_cultural_activities()
    assert empty.agenda_was_empty
    assert empty.failed_source_count == 0


def test_requires_at_least_one_source() -> None:
    with pytest.raises(ValueError):
        CombinedActivitySource(())

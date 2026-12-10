from collections.abc import Sequence

from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    ActivitySource,
    ActivitySourceError,
)


class CombinedActivitySource:
    """Reúne varias fuentes en una sola y tolera que alguna falle.

    Si al menos una responde, devuelve sus fichas y cuenta las que han fallado.
    Si todas fallan, propaga el fallo de la fuente.
    """

    def __init__(self, sources: Sequence[ActivitySource]) -> None:
        if not sources:
            raise ValueError("Se necesita al menos una fuente de actividades.")
        self._sources = tuple(sources)

    def find_cultural_activities(self) -> ActivitySearchResult:
        results: list[ActivitySearchResult] = []
        last_failure: ActivitySourceError | None = None
        for source in self._sources:
            try:
                results.append(source.find_cultural_activities())
            except ActivitySourceError as error:
                last_failure = error
        if not results:
            raise ActivitySourceError(
                cause=last_failure.cause if last_failure else None
            ) from None

        activities = tuple(
            activity for result in results for activity in result.activities
        )
        rejected_count = sum(result.rejected_count for result in results)
        return ActivitySearchResult(
            activities=activities,
            rejected_count=rejected_count,
            agenda_was_empty=not activities and rejected_count == 0,
            failed_source_count=len(self._sources)
            - len(results)
            + sum(result.failed_source_count for result in results),
        )

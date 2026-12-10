from datetime import date
from enum import Enum
from typing import Protocol

from family_culture_bot.application.compose_weekly_digest import (
    WeeklyDigestKind,
    compose_weekly_digest,
)
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchFilters,
    ActivitySource,
    ActivitySourceError,
    find_cultural_activities,
)
from family_culture_bot.application.rich_message import RichMessage
from family_culture_bot.domain.weekly_delivery import (
    find_activity_fingerprint,
    find_delivery_window,
    find_retention_cutoff,
)


class MessageDeliveryError(RuntimeError):
    def __init__(self, *, cause: BaseException | None = None) -> None:
        super().__init__("No se pudo entregar el mensaje.")
        self.cause = cause


class MessageSender(Protocol):
    def send_message(self, message: RichMessage) -> None: ...


class DeliveryLog(Protocol):
    def find_confirmed_delivery(self, friday: date) -> bool: ...

    def find_delivered_fingerprints(self) -> frozenset[str]: ...

    def record_confirmed_delivery(
        self, friday: date, fingerprints: tuple[str, ...]
    ) -> None: ...

    def purge_expired_deliveries(self, before: date) -> None: ...


class WeeklyDeliveryOutcome(Enum):
    ACTIVITIES = "ACTIVITIES"
    NO_MATCHES = "NO_MATCHES"
    NOTHING_NEW = "NOTHING_NEW"
    EMPTY_AGENDA = "EMPTY_AGENDA"
    SOURCE_FAILURE = "SOURCE_FAILURE"
    ALREADY_DELIVERED = "ALREADY_DELIVERED"


def send_weekly_recommendations(
    source: ActivitySource,
    sender: MessageSender,
    log: DeliveryLog,
    delivery_date: date,
    *,
    home_area: str | None = None,
    nearby_areas: tuple[str, ...] = (),
    child_age_bands: tuple[tuple[int, int], ...] = (),
) -> WeeklyDeliveryOutcome:
    window_start, window_end = find_delivery_window(delivery_date)
    log.purge_expired_deliveries(find_retention_cutoff(delivery_date))
    if log.find_confirmed_delivery(delivery_date):
        return WeeklyDeliveryOutcome.ALREADY_DELIVERED

    try:
        result = find_cultural_activities(
            source,
            ActivitySearchFilters(
                start_date=window_start,
                end_date=window_end,
                age_bands=child_age_bands,
                home_area=home_area,
                nearby_areas=nearby_areas,
            ),
            reference_date=window_start,
        )
    except ActivitySourceError:
        kind = WeeklyDigestKind.SOURCE_FAILURE
        activities = ()
        partial_failure = False
    else:
        partial_failure = result.failed_source_count > 0
        delivered = log.find_delivered_fingerprints()
        activities = tuple(
            activity
            for activity in result.activities
            if find_activity_fingerprint(activity.source_url, activity.start_date)
            not in delivered
        )
        if activities:
            kind = WeeklyDigestKind.ACTIVITIES
        elif result.agenda_was_empty:
            kind = WeeklyDigestKind.EMPTY_AGENDA
        elif result.activities:
            kind = WeeklyDigestKind.NOTHING_NEW
        else:
            kind = WeeklyDigestKind.NO_MATCHES

    digest = compose_weekly_digest(
        kind, activities, delivery_date, partial_failure=partial_failure
    )
    sender.send_message(digest.message)
    log.record_confirmed_delivery(
        delivery_date,
        tuple(
            find_activity_fingerprint(activity.source_url, activity.start_date)
            for activity in digest.included
        ),
    )
    return WeeklyDeliveryOutcome(kind.value)

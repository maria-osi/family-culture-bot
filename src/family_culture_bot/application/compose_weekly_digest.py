from dataclasses import dataclass
from datetime import date
from enum import Enum

from family_culture_bot.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_culture_bot.application.format_activity_cards import (
    PARTIAL_FAILURE_NOTICE,
    TELEGRAM_MESSAGE_LIMIT,
    format_activity_cards,
    format_short_range,
)
from family_culture_bot.application.rich_message import RichMessage, TextSpan
from family_culture_bot.domain.weekly_delivery import find_delivery_window

_FIXED_TEXTS = {
    "NO_MATCHES": "Estos días no hay actividades que coincidan con tu búsqueda.",
    "NOTHING_NEW": (
        "Estos días no hay novedades: ya te envié todas las actividades que encajan."
    ),
    "EMPTY_AGENDA": "La agenda cultural no tiene actividades publicadas por ahora.",
    "SOURCE_FAILURE": (
        "No he podido consultar la agenda cultural esta semana. "
        "Volveré a intentarlo la próxima semana."
    ),
}


class WeeklyDigestKind(Enum):
    ACTIVITIES = "ACTIVITIES"
    NO_MATCHES = "NO_MATCHES"
    NOTHING_NEW = "NOTHING_NEW"
    EMPTY_AGENDA = "EMPTY_AGENDA"
    SOURCE_FAILURE = "SOURCE_FAILURE"


@dataclass(frozen=True, slots=True)
class WeeklyDigest:
    kind: WeeklyDigestKind
    message: RichMessage
    included: tuple[CulturalActivitySummary, ...] = ()

    @property
    def text(self) -> str:
        return self.message.plain_text


def compose_weekly_digest(
    kind: WeeklyDigestKind,
    activities: tuple[CulturalActivitySummary, ...],
    delivery_date: date,
    *,
    partial_failure: bool = False,
) -> WeeklyDigest:
    notice = (
        (TextSpan("\n\n" + PARTIAL_FAILURE_NOTICE),)
        if partial_failure and kind is not WeeklyDigestKind.SOURCE_FAILURE
        else ()
    )
    if kind is not WeeklyDigestKind.ACTIVITIES:
        return WeeklyDigest(
            kind, RichMessage((TextSpan(_FIXED_TEXTS[kind.value]),) + notice)
        )
    if not activities:
        raise ValueError("Un resumen con fichas necesita al menos una ficha.")

    window_start, window_end = find_delivery_window(delivery_date)
    message, included = format_activity_cards(
        (
            TextSpan(
                "Actividades este finde "
                f"({format_short_range(window_start, window_end)})",
                bold=True,
            ),
        ),
        activities,
        notice=notice,
        limit=TELEGRAM_MESSAGE_LIMIT,
    )
    return WeeklyDigest(kind, message, included)

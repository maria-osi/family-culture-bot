from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

from family_culture_bot.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_culture_bot.application.rich_message import (
    RichMessage,
    TextSpan,
    measure_length,
)

TELEGRAM_MESSAGE_LIMIT = 4096

_UNCONFIRMED = "sin confirmar"
_ELLIPSIS = "…"
_MAX_TITLE = 120
_MAX_VENUE = 100
_MAX_URL = 2048
_UNDETECTED = "sin detectar"
_LINK_LABEL = "Más información"
_ALLOWED_SCHEMES = ("http://", "https://")
_DATE_SYMBOL = "📅"
_VENUE_SYMBOL = "📍"
_PRICE_SYMBOL = "💶"
_AGE_SYMBOL = "👶"
_LINK_SYMBOL = "🔗"
_PROXIMITY_HEADINGS = ("🏠 En tu zona", "🚶 Zonas cercanas", "🚇 Más lejos")

_MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
_WEEKDAYS = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)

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


_PARTIAL_FAILURE_NOTICE = (
    "Aviso: no he podido consultar alguna de las agendas, "
    "así que puede faltar alguna actividad."
)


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


def _truncate(value: str, limit: int) -> str:
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + _ELLIPSIS


def _format_date(day: date) -> str:
    return f"{_WEEKDAYS[day.weekday()]} {day.day} de {_MONTHS[day.month - 1]}"


def _format_when(activity: CulturalActivitySummary) -> str:
    text = _format_date(activity.start_date)
    if activity.start_time is not None:
        text += f", {activity.start_time:%H:%M}"
    return text


def _format_euros(value: Decimal) -> str:
    return f"{value:.2f}".replace(".", ",") + " €"


def _format_price(activity: CulturalActivitySummary) -> str:
    if activity.is_free is True:
        return "gratuito"
    if activity.price_eur is not None:
        return _format_euros(activity.price_eur)
    return _UNCONFIRMED


def _format_age(activity: CulturalActivitySummary) -> str:
    low, high = activity.min_age_years, activity.max_age_years
    if low is None and high is None:
        return _UNDETECTED
    if low is None:
        return f"hasta {high} años"
    if high is None:
        return f"a partir de {low} años"
    if low == high:
        return f"{low} {'año' if low == 1 else 'años'}"
    return f"de {low} a {high} años"


def _is_linkable(url: str) -> bool:
    return len(url) <= _MAX_URL and url.lower().startswith(_ALLOWED_SCHEMES)


def _activity_spans(activity: CulturalActivitySummary) -> tuple[TextSpan, ...]:
    spans = [
        TextSpan(_truncate(activity.title, _MAX_TITLE), bold=True),
        TextSpan(
            f"\n{_DATE_SYMBOL} {_format_when(activity)}"
            f"\n{_VENUE_SYMBOL} {_truncate(activity.venue, _MAX_VENUE)}"
            f"\n{_PRICE_SYMBOL} {_format_price(activity)}"
            f"\n{_AGE_SYMBOL} {_format_age(activity)}"
        ),
    ]
    if _is_linkable(activity.source_url):
        spans.append(TextSpan(f"\n{_LINK_SYMBOL} "))
        spans.append(TextSpan(_LINK_LABEL, url=activity.source_url))
    return tuple(spans)


def compose_weekly_digest(
    kind: WeeklyDigestKind,
    activities: tuple[CulturalActivitySummary, ...],
    delivery_date: date,
    *,
    partial_failure: bool = False,
) -> WeeklyDigest:
    notice = (
        (TextSpan("\n\n" + _PARTIAL_FAILURE_NOTICE),)
        if partial_failure and kind is not WeeklyDigestKind.SOURCE_FAILURE
        else ()
    )
    if kind is not WeeklyDigestKind.ACTIVITIES:
        return WeeklyDigest(
            kind, RichMessage((TextSpan(_FIXED_TEXTS[kind.value]),) + notice)
        )
    if not activities:
        raise ValueError("Un resumen con fichas necesita al menos una ficha.")

    spans: tuple[TextSpan, ...] = (
        TextSpan(
            f"Actividades desde el {_format_date(delivery_date)}:",
            bold=True,
        ),
    )
    included: list[CulturalActivitySummary] = []
    previous: tuple[date, int | None] | None = None
    for activity in activities:
        group = (activity.start_date, activity.proximity)
        heading: tuple[TextSpan, ...] = ()
        if activity.proximity is not None and group != previous:
            heading = (
                TextSpan("\n\n"),
                TextSpan(_PROXIMITY_HEADINGS[activity.proximity], bold=True),
            )
        candidate = spans + heading + (TextSpan("\n\n"),) + _activity_spans(activity)
        full_text = RichMessage(candidate + notice).plain_text
        if measure_length(full_text) > TELEGRAM_MESSAGE_LIMIT:
            break
        spans = candidate
        previous = group
        included.append(activity)
    return WeeklyDigest(kind, RichMessage(spans + notice), tuple(included))

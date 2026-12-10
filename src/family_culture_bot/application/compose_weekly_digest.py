from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

from family_culture_bot.application.find_cultural_activities import (
    CulturalActivitySummary,
)

TELEGRAM_MESSAGE_LIMIT = 4096

_UNCONFIRMED = "sin confirmar"
_ELLIPSIS = "…"
_MAX_TITLE = 120
_MAX_VENUE = 100
_MAX_URL = 200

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
    "NO_MATCHES": "Este fin de semana no hay actividades que coincidan con tu búsqueda.",
    "NOTHING_NEW": (
        "Este fin de semana no hay novedades: ya te envié todas las actividades "
        "que encajan."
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
    text: str
    included: tuple[CulturalActivitySummary, ...] = ()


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
    minimum = activity.min_age_years
    maximum = activity.max_age_years
    if minimum is None and maximum is None:
        return _UNCONFIRMED
    if minimum is None:
        return f"hasta {maximum} años"
    if maximum is None:
        return f"desde {minimum} años"
    if minimum == maximum:
        return f"{minimum} años"
    return f"{minimum} a {maximum} años"


def _format_activity(activity: CulturalActivitySummary) -> str:
    return "\n".join(
        (
            _truncate(activity.title, _MAX_TITLE),
            f"Fecha: {_format_when(activity)}",
            f"Lugar: {_truncate(activity.venue, _MAX_VENUE)}",
            f"Precio: {_format_price(activity)}",
            f"Edad: {_format_age(activity)}",
            f"Fuente: {_truncate(activity.source_url, _MAX_URL)}",
        )
    )


def compose_weekly_digest(
    kind: WeeklyDigestKind,
    activities: tuple[CulturalActivitySummary, ...],
    delivery_date: date,
) -> WeeklyDigest:
    if kind is not WeeklyDigestKind.ACTIVITIES:
        return WeeklyDigest(kind, _FIXED_TEXTS[kind.value])
    if not activities:
        raise ValueError("Un resumen con fichas necesita al menos una ficha.")

    text = f"Actividades para el fin de semana del {_format_date(delivery_date)}:"
    included: list[CulturalActivitySummary] = []
    for activity in activities:
        candidate = text + "\n\n" + _format_activity(activity)
        if len(candidate) > TELEGRAM_MESSAGE_LIMIT:
            break
        text = candidate
        included.append(activity)
    return WeeklyDigest(kind, text, tuple(included))

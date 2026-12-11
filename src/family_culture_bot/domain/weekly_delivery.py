from datetime import date, timedelta
from hashlib import sha256

from .errors import ErrorLabel, ErrorReason, domain_error

DELIVERY_RETENTION_DAYS = 56

_FRIDAY = 4
_DELIVERY_WINDOW_DAYS = 3


def find_delivery_window(delivery_date: date) -> tuple[date, date]:
    if type(delivery_date) is not date or delivery_date.weekday() != _FRIDAY:
        raise domain_error(ErrorLabel.DELIVERY_DATE, ErrorReason.INVALID)
    return delivery_date, delivery_date + timedelta(days=_DELIVERY_WINDOW_DAYS - 1)


def find_next_delivery_date(day: date) -> date:
    """Devuelve el primer viernes igual o posterior a `day`."""
    if type(day) is not date:
        raise domain_error(ErrorLabel.DELIVERY_DATE, ErrorReason.INVALID)
    return day + timedelta(days=(_FRIDAY - day.weekday()) % 7)


def find_activity_fingerprint(source_url: str, start_date: date) -> str:
    material = f"{source_url}\n{start_date.isoformat()}"
    return sha256(material.encode("utf-8")).hexdigest()


def find_retention_cutoff(delivery_date: date) -> date:
    return delivery_date - timedelta(days=DELIVERY_RETENTION_DAYS)

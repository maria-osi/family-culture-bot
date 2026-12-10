import json
from collections.abc import Callable
from datetime import date, datetime, time
from http import HTTPStatus
from http.client import HTTPException, HTTPSConnection
from urllib.parse import unquote, urlsplit

from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    ActivitySourceError,
    CulturalActivitySummary,
)
from family_culture_bot.domain.detect_recommended_age import detect_recommended_age
from family_culture_bot.domain.models import CulturalActivity

_AGENDA_HOST = "datos.madrid.es"
_CITY_AGENDA_PATH = (
    "/dataset/206974-0-agenda-eventos-culturales-100"
    "/resource/206974-0-agenda-eventos-culturales-100-json"
    "/download/206974-0-agenda-eventos-culturales-100-json.json"
)
_LIBRARIES_AGENDA_PATH = (
    "/dataset/206717-0-agenda-eventos-bibliotecas"
    "/resource/206717-1-agenda-eventos-bibliotecas-json"
    "/download/206717-0-agenda-eventos-bibliotecas.json"
)
_ACTIVITY_HOST = "www.madrid.es"
_CITY_SOURCE_NAME = "Ayuntamiento de Madrid"
_LIBRARIES_SOURCE_NAME = "Bibliotecas Municipales de Madrid"
_TIMEOUT_SECONDS = 10
_MAX_RESPONSE_BYTES = 8 * 1024 * 1024


def _download_madrid_agenda(path: str) -> bytes:
    connection = HTTPSConnection(_AGENDA_HOST, timeout=_TIMEOUT_SECONDS)
    try:
        connection.request("GET", path, headers={"Accept": "application/json"})
        with connection.getresponse() as response:
            if response.status != HTTPStatus.OK:
                raise HTTPException(f"La agenda respondió con HTTP {response.status}.")
            return response.read(_MAX_RESPONSE_BYTES + 1)
    finally:
        connection.close()


def _agenda_object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError("Se esperaba un objeto de la agenda.")
    return value


def _required_text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Falta un campo de texto de la actividad.")
    return value.strip()


def _local_date(value: object) -> date:
    date_time = datetime.fromisoformat(_required_text(value))
    if date_time.tzinfo is not None:
        raise ValueError("Se esperaba una fecha local de la agenda.")
    return date_time.date()


def _end_date(value: object, start_date: date) -> date | None:
    try:
        end_date = _local_date(value)
    except ValueError:
        return None
    return end_date if end_date >= start_date else None


def _start_time(value: object) -> time | None:
    if not isinstance(value, str):
        return None
    try:
        start_time = time.fromisoformat(value.strip())
    except ValueError:
        return None
    return start_time if start_time.tzinfo is None else None


def _district(value: object) -> str:
    address = _agenda_object(value)
    district = _agenda_object(address.get("district"))
    district_id = _required_text(district.get("@id"))
    path = urlsplit(district_id).path.rstrip("/")
    hierarchy, _, name = path.rpartition("/")
    if not hierarchy.endswith("/Distrito"):
        raise ValueError("El identificador del distrito no es válido.")
    return _required_text(unquote(name, errors="strict"))


def _municipal_link(value: object) -> str:
    link = _required_text(value)
    if "\\" in link or any(
        char.isspace() or ord(char) < 32 or ord(char) == 127 for char in link
    ):
        raise ValueError("El enlace de la actividad no es válido.")
    parts = urlsplit(link)
    default_port = {"http": 80, "https": 443}.get(parts.scheme)
    if (
        default_port is None
        or parts.hostname != _ACTIVITY_HOST
        or parts.username is not None
        or parts.port not in (None, default_port)
    ):
        raise ValueError("El enlace de la actividad no es municipal.")
    return link


def _activity_summary(entry: object, source_name: str) -> CulturalActivitySummary:
    event = _agenda_object(entry)
    start_date = _local_date(event.get("dtstart"))
    free = event.get("free")
    title = _required_text(event.get("title"))
    description = event.get("description")
    age = detect_recommended_age(
        title, description if isinstance(description, str) else None
    )
    activity = CulturalActivity(
        title=title,
        start_date=start_date,
        venue=_required_text(event.get("event-location")),
        area=_district(event.get("address")),
        source=source_name,
        source_url=_municipal_link(event.get("link")),
        end_date=_end_date(event.get("dtend"), start_date),
        start_time=_start_time(event.get("time")),
        is_free=True if type(free) is int and free == 1 else None,
        min_age_years=age.min_years if age else None,
        max_age_years=age.max_years if age else None,
    )
    return CulturalActivitySummary(
        title=activity.title,
        start_date=activity.start_date,
        venue=activity.venue,
        area=activity.area,
        source=activity.source,
        source_url=activity.source_url,
        end_date=activity.end_date,
        start_time=activity.start_time,
        is_free=activity.is_free,
        min_age_years=activity.min_age_years,
        max_age_years=activity.max_age_years,
    )


def _reject_json_constant(_: str) -> None:
    raise ValueError("La agenda contiene un valor que no es JSON.")


class MadridActivitySource:
    """Agenda del portal de datos abiertos del Ayuntamiento de Madrid.

    Todas las agendas del portal comparten estructura. Cada instancia consulta una
    y etiqueta sus fichas con el nombre de su procedencia.
    """

    def __init__(
        self,
        download_agenda: Callable[[], bytes] | None = None,
        *,
        agenda_path: str = _CITY_AGENDA_PATH,
        source_name: str = _CITY_SOURCE_NAME,
    ) -> None:
        self._download_agenda = download_agenda or (
            lambda: _download_madrid_agenda(agenda_path)
        )
        self._source_name = source_name

    def find_cultural_activities(self) -> ActivitySearchResult:
        try:
            payload = self._download_agenda()
            if len(payload) > _MAX_RESPONSE_BYTES:
                raise ValueError("La agenda supera el límite de tamaño.")
            document = _agenda_object(
                json.loads(payload, parse_constant=_reject_json_constant)
            )
            entries = document.get("@graph")
            if not isinstance(entries, list):
                raise TypeError("Falta la lista de actividades de la agenda.")
        except (OSError, HTTPException, TypeError, ValueError, RecursionError) as cause:
            raise ActivitySourceError(cause=cause) from None

        activities = []
        rejected_count = 0
        last_rejection = None
        for entry in entries:
            try:
                activities.append(_activity_summary(entry, self._source_name))
            except (TypeError, ValueError) as cause:
                rejected_count += 1
                last_rejection = cause

        if entries and not activities:
            raise ActivitySourceError(cause=last_rejection) from None
        return ActivitySearchResult(tuple(activities), rejected_count)


def madrid_libraries_source(
    download_agenda: Callable[[], bytes] | None = None,
) -> MadridActivitySource:
    return MadridActivitySource(
        download_agenda,
        agenda_path=_LIBRARIES_AGENDA_PATH,
        source_name=_LIBRARIES_SOURCE_NAME,
    )

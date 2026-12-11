import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from types import MappingProxyType

from .errors import ErrorLabel, ErrorReason, domain_error


def normalize_question_text(text: str) -> str:
    """Pasa a minúsculas, quita tildes y signos y colapsa espacios.

    Conserva la barra entre cifras para las fechas `d/m`.
    """
    decomposed = unicodedata.normalize("NFD", text.lower())
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    chars: list[str] = []
    for index, char in enumerate(stripped):
        between_digits = (
            char == "/"
            and 0 < index < len(stripped) - 1
            and stripped[index - 1].isdigit()
            and stripped[index + 1].isdigit()
        )
        chars.append(char if char.isalnum() or between_digits else " ")
    return " ".join("".join(chars).split())


def _has_text(value: object) -> bool:
    return isinstance(value, str) and bool(normalize_question_text(value))


@dataclass(frozen=True, init=False)
class AreaMap:
    _index: Mapping[str, frozenset[str]] = field(repr=False)

    def __init__(self, districts: Mapping[str, tuple[str, ...]]) -> None:
        if not isinstance(districts, Mapping):
            raise domain_error(ErrorLabel.AREA_MAP, ErrorReason.INVALID_SHAPE)
        index: dict[str, set[str]] = {}
        for district, neighborhoods in districts.items():
            if (
                not _has_text(district)
                or not isinstance(neighborhoods, (tuple, list))
                or not all(_has_text(name) for name in neighborhoods)
            ):
                raise domain_error(ErrorLabel.AREA_MAP, ErrorReason.INVALID_SHAPE)
            for name in (district, *neighborhoods):
                index.setdefault(normalize_question_text(name), set()).add(district)
        frozen = {name: frozenset(found) for name, found in index.items()}
        object.__setattr__(self, "_index", MappingProxyType(frozen))

    def find_area_districts(self, name_normalized: str) -> frozenset[str]:
        return self._index.get(name_normalized, frozenset())

    def find_area_names(self) -> tuple[str, ...]:
        return tuple(self._index)


@dataclass(frozen=True)
class ActivityQuestion:
    start_date: date
    end_date: date
    district: str | None = field(default=None, repr=False)


class ClarificationReason(Enum):
    UNKNOWN_AREA = "unknown_area"
    AMBIGUOUS_AREA = "ambiguous_area"
    UNCLEAR_DATE = "unclear_date"
    PAST_DATE = "past_date"
    MISSING_HOME_AREA = "missing_home_area"


@dataclass(frozen=True)
class QuestionClarification:
    reason: ClarificationReason

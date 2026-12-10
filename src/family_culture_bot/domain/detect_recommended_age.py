import re
import unicodedata
from dataclasses import dataclass

_MAX_AGE = 18
_YEARS = r"a(?:n|ñ)os"
_NOT_DURATION = r"(?!\s+de\s+(?!edad))"
_NUMBER = r"(\d{1,2})"
_RANGE = re.compile(
    rf"\b(?:de|entre|desde)\s+(?:los\s+)?{_NUMBER}\s*(?:a|y|-)\s*{_NUMBER}\s+{_YEARS}\b"
    rf"{_NOT_DURATION}"
)
_COMPACT_RANGE = re.compile(rf"\b{_NUMBER}\s*-\s*{_NUMBER}\s+{_YEARS}\b{_NOT_DURATION}")
_MINIMUM = re.compile(
    rf"\b(?:a\s+partir\s+de|desde|mayores?\s+de)\s+(?:los\s+)?{_NUMBER}\s+{_YEARS}\b"
    rf"{_NOT_DURATION}"
)
_MAXIMUM = re.compile(
    rf"\b(?:hasta|menores?\s+de)\s+(?:los\s+)?{_NUMBER}\s+{_YEARS}\b{_NOT_DURATION}"
)
_SINGLE = re.compile(
    r"\b(?:ni(?:n|ñ)(?:o|a)s?|peques?|bebes?)\s+(?:y\s+ni(?:n|ñ)(?:o|a)s\s+)?"
    rf"(?:de|con)\s+{_NUMBER}\s+{_YEARS}\b{_NOT_DURATION}"
)
_TAG = re.compile(r"<[^>]*>")


@dataclass(frozen=True, slots=True)
class RecommendedAge:
    min_years: int | None
    max_years: int | None


def _normalize(text: str) -> str:
    # Conserva la ñ (se trata en los patrones) y quita el resto de acentos.
    decomposed = unicodedata.normalize("NFD", _TAG.sub(" ", text).lower())
    kept = [
        char for char in decomposed if unicodedata.category(char) != "Mn" or char == "̃"
    ]
    return unicodedata.normalize("NFC", "".join(kept))


def _candidates(text: str) -> set[RecommendedAge]:
    found = set()
    for match in _RANGE.finditer(text):
        low, high = int(match[1]), int(match[2])
        found.add(RecommendedAge(low, high))
    for match in _COMPACT_RANGE.finditer(text):
        found.add(RecommendedAge(int(match[1]), int(match[2])))
    for match in _MINIMUM.finditer(text):
        found.add(RecommendedAge(int(match[1]), None))
    for match in _MAXIMUM.finditer(text):
        found.add(RecommendedAge(None, int(match[1])))
    for match in _SINGLE.finditer(text):
        found.add(RecommendedAge(int(match[1]), int(match[1])))
    return found


def _is_plausible(age: RecommendedAge) -> bool:
    values = [v for v in (age.min_years, age.max_years) if v is not None]
    ordered = (
        age.min_years is None or age.max_years is None or age.min_years <= age.max_years
    )
    return ordered and all(0 <= value <= _MAX_AGE for value in values)


def detect_recommended_age(*texts: str | None) -> RecommendedAge | None:
    """Detecta la edad recomendada en el título y la descripción.

    Devuelve None si no hay edad, si es ambigua o si los textos se contradicen.
    """
    normalized = " . ".join(_normalize(text) for text in texts if text)
    plausible = {age for age in _candidates(normalized) if _is_plausible(age)}
    if len(plausible) != 1:
        return None
    return next(iter(plausible))

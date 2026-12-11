import calendar
import re
from collections.abc import Callable
from datetime import date, timedelta

from .activity_question import ClarificationReason, QuestionClarification

ARTICLES = frozenset({"el", "la", "los", "las"})

_WEEKDAYS = {
    "lunes": 0,
    "martes": 1,
    "miercoles": 2,
    "jueves": 3,
    "viernes": 4,
    "sabado": 5,
    "domingo": 6,
}
_MONTHS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}
_NUMBER_WORDS = {
    "un": 1,
    "uno": 1,
    "una": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
    "once": 11,
    "doce": 12,
    "trece": 13,
    "catorce": 14,
    "quince": 15,
    "dieciseis": 16,
    "diecisiete": 17,
    "dieciocho": 18,
    "diecinueve": 19,
    "veinte": 20,
    "veintiun": 21,
    "veintiuno": 21,
    "veintiuna": 21,
    "veintidos": 22,
    "veintitres": 23,
    "veinticuatro": 24,
    "veinticinco": 25,
    "veintiseis": 26,
    "veintisiete": 27,
    "veintiocho": 28,
    "veintinueve": 29,
    "treinta": 30,
}
_LARGE_NUMBER_WORDS = frozenset(
    {"cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa", "cien"}
)
_DAY_PARTS = frozenset({"manana", "tarde", "noche"})
_SATURDAY = 5
_SUNDAY = 6
_MAX_RELATIVE_DAYS = 60
_MAX_RELATIVE_WEEKS = 8
_UPCOMING_DAYS = 7
_MONTHS_AHEAD_FOR_DAY = 14
_DATE_PATTERN = re.compile(r"(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?")
_REFERENCE_DAY = date(2024, 1, 1)

_Period = tuple[date, date]
_PAST = "past"
_UNCLEAR = "unclear"
_Outcome = _Period | str
_Match = tuple[_Outcome, int]
_Parts = tuple[int, int, int | None]
_Matcher = Callable[[list[str], int, date], _Match | None]


def find_number_word_value(token: str) -> int | None:
    return _NUMBER_WORDS.get(token)


def is_number_word(token: str) -> bool:
    return token in _NUMBER_WORDS or token in _LARGE_NUMBER_WORDS


def find_question_period(
    tokens: list[str], today: date
) -> _Period | QuestionClarification:
    outcomes = _find_date_outcomes(tokens, today)
    distinct = set(outcomes)
    if len(distinct) != 1:
        return QuestionClarification(ClarificationReason.UNCLEAR_DATE)
    outcome = next(iter(distinct))
    if outcome == _PAST:
        return QuestionClarification(ClarificationReason.PAST_DATE)
    if isinstance(outcome, str):
        return QuestionClarification(ClarificationReason.UNCLEAR_DATE)
    return outcome


def find_date_expression_length(tokens: list[str], index: int) -> int:
    """Cuenta los tokens de la expresión de fecha que empieza en `index`.

    Si empieza en «en», admite artículos entre «en» y la fecha. Devuelve 0 si
    no empieza ninguna.
    """
    if index >= len(tokens):
        return 0
    found = _match(tokens, index, _REFERENCE_DAY)
    if found is not None:
        return found[1]
    if tokens[index] != "en":
        return 0
    position = index + 1
    while position < len(tokens):
        found = _match(tokens, position, _REFERENCE_DAY)
        if found is not None:
            return position - index + found[1]
        if tokens[position] in _DAY_PARTS and tokens[position - 1] == "la":
            return position - index + 1
        if tokens[position] not in ARTICLES:
            return 0
        position += 1
    return 0


def _find_date_outcomes(tokens: list[str], today: date) -> list[_Outcome]:
    outcomes: list[_Outcome] = []
    index = 0
    while index < len(tokens):
        found = _match(tokens, index, today)
        if found is None:
            index += 1
        else:
            outcomes.append(found[0])
            index += found[1]
    return outcomes


def _match(tokens: list[str], index: int, today: date) -> _Match | None:
    token = tokens[index]
    matcher = _TOKEN_MATCHERS.get(token)
    if matcher is not None:
        found = matcher(tokens, index, today)
        if found is not None:
            return found
    if "/" in token and any(char.isdigit() for char in token):
        return _find_explicit_date(token, today), 1
    if token == "del":
        return _match_range(tokens, index, today)
    return _match_day_and_month(tokens, index, today)


def _read_number(tokens: list[str], index: int) -> tuple[int, int] | None:
    if index >= len(tokens):
        return None
    token = tokens[index]
    if token.isdigit():
        return int(token), 1
    if tokens[index : index + 3] == ["un", "par", "de"]:
        return 2, 3
    value = _NUMBER_WORDS.get(token)
    return None if value is None else (value, 1)


def _is_year(token: str) -> bool:
    return token.isdigit() and len(token) == 4


def _read_year(tokens: list[str], index: int) -> int | None:
    if (
        tokens[index : index + 1] == ["de"]
        and index + 1 < len(tokens)
        and _is_year(tokens[index + 1])
    ):
        return int(tokens[index + 1])
    return None


def _match_offset(tokens: list[str], index: int, today: date) -> _Match | None:
    start = index + 1
    if tokens[index] == "dentro":
        if tokens[start : start + 1] != ["de"]:
            return None
        start += 1
    number = _read_number(tokens, start)
    if number is None:
        return None
    value, used = number
    unit_index = start + used
    unit = tokens[unit_index] if unit_index < len(tokens) else ""
    consumed = unit_index + 1 - index
    if unit in ("dia", "dias"):
        if 1 <= value <= _MAX_RELATIVE_DAYS:
            day = today + timedelta(days=value)
            return (day, day), consumed
        return _UNCLEAR, consumed
    if unit in ("semana", "semanas"):
        if 1 <= value <= _MAX_RELATIVE_WEEKS:
            day = today + timedelta(days=7 * value)
            return (day, day), consumed
        return _UNCLEAR, consumed
    return None


def _match_day_after_tomorrow(
    tokens: list[str], index: int, today: date
) -> _Match | None:
    if tokens[index + 1 : index + 2] != ["manana"]:
        return None
    day = today + timedelta(days=2)
    return (day, day), 2


def _match_today(tokens: list[str], index: int, today: date) -> _Match | None:
    return (today, today), 1


def _match_tomorrow(tokens: list[str], index: int, today: date) -> _Match | None:
    if index and tokens[index - 1] == "la":
        return None
    tomorrow = today + timedelta(days=1)
    return (tomorrow, tomorrow), 1


def _match_yesterday(tokens: list[str], index: int, today: date) -> _Match | None:
    return _PAST, 1


def _match_before_yesterday(
    tokens: list[str], index: int, today: date
) -> _Match | None:
    if tokens[index + 1 : index + 3] != ["de", "ayer"]:
        return None
    return _PAST, 3


def _match_this(tokens: list[str], index: int, today: date) -> _Match | None:
    following = tokens[index + 1 : index + 4]
    first = following[:1]
    if first and first[0] in _WEEKDAYS:
        target = _WEEKDAYS[first[0]]
        if target < today.weekday():
            return _PAST, 2
        day = today + timedelta(days=target - today.weekday())
        return (day, day), 2
    if first == ["finde"]:
        return _weekend_period(today), 2
    if following == ["fin", "de", "semana"]:
        return _weekend_period(today), 4
    if first == ["semana"]:
        return _this_week_period(today), 2
    if first == ["mes"]:
        return (today, _last_day_of_month(today.year, today.month)), 2
    if first and first[0] in _DAY_PARTS:
        return (today, today), 2
    return None


def _match_next(tokens: list[str], index: int, today: date) -> _Match | None:
    following = tokens[index + 1 : index + 4]
    first = following[:1]
    if first and first[0] in _WEEKDAYS:
        return _next_weekday(_WEEKDAYS[first[0]], today), 2
    if first == ["finde"]:
        return _next_weekend_period(today), 2
    if following == ["fin", "de", "semana"]:
        return _next_weekend_period(today), 4
    if first == ["semana"]:
        return _next_week_period(today), 2
    if first == ["mes"]:
        return _next_month_period(today), 2
    return None


def _match_upcoming_days(tokens: list[str], index: int, today: date) -> _Match | None:
    if tokens[index + 1 : index + 2] == ["dias"]:
        return (today, today + timedelta(days=_UPCOMING_DAYS - 1)), 2
    number = _read_number(tokens, index + 1)
    if number is None:
        return None
    value, used = number
    unit_index = index + 1 + used
    if tokens[unit_index : unit_index + 1] != ["dias"]:
        return None
    consumed = used + 2
    if 1 <= value <= _MAX_RELATIVE_DAYS:
        return (today, today + timedelta(days=value - 1)), consumed
    return _UNCLEAR, consumed


def _match_weekday(tokens: list[str], index: int, today: date) -> _Match | None:
    target = _WEEKDAYS[tokens[index]]
    if tokens[index + 1 : index + 3] == ["que", "viene"]:
        return _next_weekday(target, today), 3
    if tokens[index + 1 : index + 2] in (["proximo"], ["proxima"]):
        return _next_weekday(target, today), 2
    day = today + timedelta(days=(target - today.weekday()) % 7)
    return (day, day), 1


def _match_weekend(tokens: list[str], index: int, today: date) -> _Match | None:
    size = 1
    if tokens[index] == "fin":
        if tokens[index + 1 : index + 3] != ["de", "semana"]:
            return None
        size = 3
    if tokens[index + size : index + size + 2] == ["que", "viene"]:
        return _next_weekend_period(today), size + 2
    return _weekend_period(today), size


def _match_week(tokens: list[str], index: int, today: date) -> _Match | None:
    consumed = _count_following_next(tokens, index)
    if consumed is None:
        return None
    return _next_week_period(today), consumed


def _match_month_ahead(tokens: list[str], index: int, today: date) -> _Match | None:
    consumed = _count_following_next(tokens, index)
    if consumed is None:
        return None
    return _next_month_period(today), consumed


def _count_following_next(tokens: list[str], index: int) -> int | None:
    if tokens[index + 1 : index + 3] == ["que", "viene"]:
        return 3
    if tokens[index + 1 : index + 2] in (["proxima"], ["proximo"]):
        return 2
    return None


def _match_day_of_month(tokens: list[str], index: int, today: date) -> _Match | None:
    position = index + 1
    if tokens[index] == "el" and tokens[position : position + 1] == ["dia"]:
        position += 1
    if position >= len(tokens) or not tokens[position].isdigit():
        return None
    combined = _match_day_and_month(tokens, position, today)
    if combined is not None:
        return combined[0], combined[1] + position - index
    return _next_day_of_month(int(tokens[position]), today), position - index + 1


def _match_day_and_month(tokens: list[str], index: int, today: date) -> _Match | None:
    parts = _read_day_and_month(tokens, index)
    if parts is None:
        return None
    (day, month, year), consumed = parts
    return _resolve_calendar_date(day, month, year, today), consumed


def _read_day_and_month(tokens: list[str], index: int) -> tuple[_Parts, int] | None:
    number = _read_number(tokens, index)
    if number is None or number[1] != 1:
        return None
    day = number[0]
    position = index + 1
    if tokens[position : position + 1] != ["de"]:
        return None
    month = _MONTHS.get(tokens[position + 1]) if position + 1 < len(tokens) else None
    if month is None:
        return None
    position += 2
    year = _read_year(tokens, position)
    if year is not None:
        position += 2
    return (day, month, year), position - index


def _match_month(tokens: list[str], index: int, today: date) -> _Match | None:
    month = _MONTHS[tokens[index]]
    year = _read_year(tokens, index + 1)
    consumed = 1 if year is None else 3
    return _resolve_month(month, year, today), consumed


def _match_range(tokens: list[str], index: int, today: date) -> _Match | None:
    explicit = _read_explicit_range(tokens, index)
    parts = explicit or _read_worded_range(tokens, index)
    if parts is None:
        return None
    start, end, consumed = parts
    return _resolve_range(start, end, today), consumed


def _read_explicit_range(
    tokens: list[str], index: int
) -> tuple[_Parts, _Parts, int] | None:
    window = tokens[index + 1 : index + 4]
    if len(window) < 3 or window[1] != "al":
        return None
    first, last = _DATE_PATTERN.fullmatch(window[0]), _DATE_PATTERN.fullmatch(window[2])
    if first is None or last is None:
        return None
    return _slash_parts(first), _slash_parts(last), 4


def _slash_parts(match: re.Match[str]) -> _Parts:
    year_text = match[3]
    year = None
    if year_text is not None:
        year = int(year_text) + (2000 if len(year_text) == 2 else 0)
    return int(match[1]), int(match[2]), year


def _read_worded_range(
    tokens: list[str], index: int
) -> tuple[_Parts, _Parts, int] | None:
    first = _read_number(tokens, index + 1)
    if first is None or first[1] != 1:
        return None
    position = index + 2
    start_month = None
    start_year = None
    if tokens[position : position + 1] == ["de"] and position + 1 < len(tokens):
        start_month = _MONTHS.get(tokens[position + 1])
        if start_month is None:
            return None
        position += 2
        start_year = _read_year(tokens, position)
        if start_year is not None:
            position += 2
    if tokens[position : position + 1] != ["al"]:
        return None
    last = _read_number(tokens, position + 1)
    if last is None or last[1] != 1:
        return None
    position += 2
    if tokens[position : position + 1] != ["de"] or position + 1 >= len(tokens):
        return None
    end_month = _MONTHS.get(tokens[position + 1])
    if end_month is None:
        return None
    position += 2
    end_year = _read_year(tokens, position)
    if end_year is not None:
        position += 2
    start = (first[0], start_month or end_month, start_year)
    return start, (last[0], end_month, end_year), position - index


def _resolve_range(start: _Parts, end: _Parts, today: date) -> _Outcome:
    (start_day, start_month, start_year) = start
    (end_day, end_month, end_year) = end
    crosses_year = end_month < start_month
    if start_year is None and end_year is None:
        for base in (today.year - 1, today.year, today.year + 1):
            built = _build_range(
                (start_day, start_month, base),
                (end_day, end_month, base + (1 if crosses_year else 0)),
            )
            if built is not None and built[1] >= today:
                return max(built[0], today), built[1]
        return _UNCLEAR
    shift = 1 if crosses_year else 0
    if end_year is None and start_year is not None:
        end_year = start_year + shift
    elif start_year is None and end_year is not None:
        start_year = end_year - shift
    if start_year is None or end_year is None:
        return _UNCLEAR
    built = _build_range(
        (start_day, start_month, start_year), (end_day, end_month, end_year)
    )
    if built is None:
        return _UNCLEAR
    if built[1] < today:
        return _PAST
    return max(built[0], today), built[1]


def _build_range(
    start: tuple[int, int, int], end: tuple[int, int, int]
) -> _Period | None:
    first = _build_date(start[2], start[1], start[0])
    last = _build_date(end[2], end[1], end[0])
    if first is None or last is None or last < first:
        return None
    return first, last


def _resolve_month(month: int, year: int | None, today: date) -> _Outcome:
    if year is None:
        year = today.year + (1 if month < today.month else 0)
    first = date(year, month, 1)
    last = _last_day_of_month(year, month)
    if last < today:
        return _PAST
    return max(first, today), last


def _next_month_period(today: date) -> _Period:
    if today.month == 12:
        year, month = today.year + 1, 1
    else:
        year, month = today.year, today.month + 1
    return date(year, month, 1), _last_day_of_month(year, month)


def _last_day_of_month(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def _next_day_of_month(day: int, today: date) -> _Outcome:
    if not 1 <= day <= 31:
        return _UNCLEAR
    for offset in range(_MONTHS_AHEAD_FOR_DAY):
        year, month_index = divmod(today.year * 12 + today.month - 1 + offset, 12)
        found = _build_date(year, month_index + 1, day)
        if found is not None and found >= today:
            return found, found
    return _UNCLEAR


def _weekend_period(today: date) -> _Period:
    weekday = today.weekday()
    if weekday == _SUNDAY:
        return today, today
    if weekday == _SATURDAY:
        return today, today + timedelta(days=1)
    saturday = today + timedelta(days=_SATURDAY - weekday)
    return saturday, saturday + timedelta(days=1)


def _next_weekend_period(today: date) -> _Period:
    saturday = today + timedelta(days=(_SATURDAY - today.weekday()) % 7 or 7)
    return saturday, saturday + timedelta(days=1)


def _this_week_period(today: date) -> _Period:
    return today, today + timedelta(days=_SUNDAY - today.weekday())


def _next_week_period(today: date) -> _Period:
    monday = today + timedelta(days=7 - today.weekday())
    return monday, monday + timedelta(days=_SUNDAY)


def _next_weekday(target: int, today: date) -> _Period:
    delta = (target - today.weekday()) % 7 or 7
    day = today + timedelta(days=delta)
    return day, day


def _find_explicit_date(token: str, today: date) -> _Outcome:
    match = _DATE_PATTERN.fullmatch(token)
    if match is None:
        return _UNCLEAR
    day, month, year = _slash_parts(match)
    return _resolve_calendar_date(day, month, year, today)


def _resolve_calendar_date(
    day: int, month: int, year: int | None, today: date
) -> _Outcome:
    if year is not None:
        found = _build_date(year, month, day)
        if found is None:
            return _UNCLEAR
        return _PAST if found < today else (found, found)
    found = _build_date(today.year, month, day)
    if found is None:
        return _UNCLEAR
    if found < today:
        found = _build_date(today.year + 1, month, day)
        if found is None:
            return _UNCLEAR
    return found, found


def _build_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


_TOKEN_MATCHERS: dict[str, _Matcher] = {
    "en": _match_offset,
    "dentro": _match_offset,
    "pasado": _match_day_after_tomorrow,
    "hoy": _match_today,
    "manana": _match_tomorrow,
    "ayer": _match_yesterday,
    "anteayer": _match_yesterday,
    "antes": _match_before_yesterday,
    "este": _match_this,
    "esta": _match_this,
    "proximo": _match_next,
    "proxima": _match_next,
    "proximos": _match_upcoming_days,
    "finde": _match_weekend,
    "fin": _match_weekend,
    "semana": _match_week,
    "mes": _match_month_ahead,
    "el": _match_day_of_month,
    "dia": _match_day_of_month,
    **dict.fromkeys(_WEEKDAYS, _match_weekday),
    **dict.fromkeys(_MONTHS, _match_month),
}

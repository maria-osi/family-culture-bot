import re
from datetime import date, timedelta

from .activity_question import (
    ActivityQuestion,
    AreaMap,
    ClarificationReason,
    QuestionClarification,
    normalize_question_text,
)

_WEEKDAYS = {
    "lunes": 0,
    "martes": 1,
    "miercoles": 2,
    "jueves": 3,
    "viernes": 4,
    "sabado": 5,
    "domingo": 6,
}
_SATURDAY = 5
_SUNDAY = 6
_DATE_PATTERN = re.compile(r"(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?")
_ARTICLES = frozenset({"el", "la", "los", "las"})
_DATE_WORDS = frozenset(
    {"hoy", "manana", "este", "esta", "proximo", "finde", "fin", "pasado", "semana"}
    | set(_WEEKDAYS)
)

_Period = tuple[date, date]
_PAST = "past"
_UNCLEAR = "unclear"
_Outcome = _Period | str


def interpret_activity_question(
    question: str,
    *,
    today: date,
    area_map: AreaMap,
    home_area: str | None = None,
) -> ActivityQuestion | QuestionClarification:
    tokens = normalize_question_text(question).split()
    mentions_home, tokens = _split_home_area_mentions(tokens)
    area = find_question_district(tokens, area_map)
    if isinstance(area, QuestionClarification):
        return area
    if mentions_home:
        area = _find_home_district(home_area, area, area_map)
        if isinstance(area, QuestionClarification):
            return area
    period = find_question_period(tokens, today)
    if isinstance(period, QuestionClarification):
        return period
    return ActivityQuestion(start_date=period[0], end_date=period[1], district=area)


def interpret_activity_question_phrases(
    question: str,
    *,
    area_phrase: str | None,
    date_phrase: str | None,
    today: date,
    area_map: AreaMap,
    home_area: str | None = None,
) -> ActivityQuestion | QuestionClarification:
    area = _find_phrase_district(question, area_phrase, area_map, home_area)
    if isinstance(area, QuestionClarification):
        return area
    date_tokens = normalize_question_text(date_phrase or "").split()
    if not date_tokens:
        return QuestionClarification(ClarificationReason.UNCLEAR_DATE)
    period = find_question_period(date_tokens, today)
    if isinstance(period, QuestionClarification):
        return period
    return ActivityQuestion(start_date=period[0], end_date=period[1], district=area)


def _find_phrase_district(
    question: str,
    area_phrase: str | None,
    area_map: AreaMap,
    home_area: str | None,
) -> str | None | QuestionClarification:
    phrase_tokens = normalize_question_text(area_phrase or "").split()
    if not phrase_tokens:
        return None
    mentions_home, remaining = _split_home_area_mentions(phrase_tokens)
    if mentions_home and not remaining:
        return _find_home_district(home_area, None, area_map)
    question_tokens = normalize_question_text(question).split()
    if not _contains_tokens(question_tokens, phrase_tokens):
        return QuestionClarification(ClarificationReason.UNKNOWN_AREA)
    district = find_question_district(phrase_tokens, area_map)
    if district is None:
        return QuestionClarification(ClarificationReason.UNKNOWN_AREA)
    return district


def _contains_tokens(tokens: list[str], sought: list[str]) -> bool:
    size = len(sought)
    return any(
        tokens[index : index + size] == sought
        for index in range(len(tokens) - size + 1)
    )


def _split_home_area_mentions(tokens: list[str]) -> tuple[bool, list[str]]:
    remaining: list[str] = []
    found = False
    index = 0
    while index < len(tokens):
        if tokens[index] == "mi" and tokens[index + 1 : index + 2] in (
            ["zona"],
            ["barrio"],
        ):
            found = True
            index += 2
        else:
            remaining.append(tokens[index])
            index += 1
    return found, remaining


def _find_home_district(
    home_area: str | None, named_district: str | None, area_map: AreaMap
) -> str | QuestionClarification:
    if home_area is None or not home_area.strip():
        return QuestionClarification(ClarificationReason.MISSING_HOME_AREA)
    districts = area_map.find_area_districts(normalize_question_text(home_area))
    if len(districts) > 1:
        return QuestionClarification(ClarificationReason.AMBIGUOUS_AREA)
    home_district = next(iter(districts)) if districts else home_area.strip()
    if named_district is not None and named_district != home_district:
        return QuestionClarification(ClarificationReason.AMBIGUOUS_AREA)
    return home_district


def find_question_district(
    tokens: list[str], area_map: AreaMap
) -> str | None | QuestionClarification:
    names = [name.split() for name in area_map.find_area_names()]
    districts: set[str] = set()
    index = 0
    while index < len(tokens):
        length = _find_longest_name_length(tokens, index, names)
        if length:
            joined = " ".join(tokens[index : index + length])
            districts |= area_map.find_area_districts(joined)
            index += length
        else:
            index += 1
    if len(districts) > 1:
        return QuestionClarification(ClarificationReason.AMBIGUOUS_AREA)
    if districts:
        return next(iter(districts))
    if _has_unknown_area_after_en(tokens):
        return QuestionClarification(ClarificationReason.UNKNOWN_AREA)
    return None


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


def _find_longest_name_length(
    tokens: list[str], index: int, names: list[list[str]]
) -> int:
    best = 0
    for name in names:
        size = len(name)
        if size > best and tokens[index : index + size] == name:
            best = size
    return best


def _has_unknown_area_after_en(tokens: list[str]) -> bool:
    for index, token in enumerate(tokens):
        if token != "en":
            continue
        position = index + 1
        while position < len(tokens) and tokens[position] in _ARTICLES:
            position += 1
        if position >= len(tokens):
            continue
        candidate = tokens[position]
        if candidate not in _DATE_WORDS and not any(c.isdigit() for c in candidate):
            return True
    return False


def _find_date_outcomes(tokens: list[str], today: date) -> list[_Outcome]:
    outcomes: list[_Outcome] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        following = tokens[index + 1 : index + 4]
        consumed = 1
        if token == "hoy":
            outcomes.append((today, today))
        elif token == "manana":
            previous = tokens[index - 1] if index else ""
            if previous == "pasado":
                outcomes.append(_UNCLEAR)
            elif previous != "la":
                tomorrow = today + timedelta(days=1)
                outcomes.append((tomorrow, tomorrow))
        elif token in ("este", "esta"):
            consumed = _append_this_expression(outcomes, following, today)
        elif token == "proximo":
            if following[:1] and following[0] in _WEEKDAYS:
                outcomes.append(_next_weekday(_WEEKDAYS[following[0]], today))
                consumed = 2
            else:
                outcomes.append(_UNCLEAR)
        elif token in _WEEKDAYS or token == "finde":
            outcomes.append(_UNCLEAR)
        elif (token, *following[:2]) == ("semana", "que", "viene"):
            outcomes.append(_next_week_period(today))
            consumed = 3
        elif (token, *following[:2]) == ("fin", "de", "semana"):
            outcomes.append(_UNCLEAR)
            consumed = 3
        elif "/" in token and any(char.isdigit() for char in token):
            outcomes.append(_find_explicit_date(token, today))
        index += consumed
    return outcomes


def _append_this_expression(
    outcomes: list[_Outcome], following: list[str], today: date
) -> int:
    if following[:1] and following[0] in _WEEKDAYS:
        target = _WEEKDAYS[following[0]]
        if target < today.weekday():
            outcomes.append(_PAST)
        else:
            day = today + timedelta(days=target - today.weekday())
            outcomes.append((day, day))
        return 2
    if following[:1] == ["finde"]:
        outcomes.append(_weekend_period(today))
        return 2
    if following[:3] == ["fin", "de", "semana"]:
        outcomes.append(_weekend_period(today))
        return 4
    if following[:1] == ["semana"]:
        outcomes.append(_this_week_period(today))
        return 2
    return 1


def _weekend_period(today: date) -> _Period:
    weekday = today.weekday()
    if weekday == _SUNDAY:
        return today, today
    if weekday == _SATURDAY:
        return today, today + timedelta(days=1)
    saturday = today + timedelta(days=_SATURDAY - weekday)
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
    day, month, year_text = int(match[1]), int(match[2]), match[3]
    if year_text is not None:
        year = int(year_text) + (2000 if len(year_text) == 2 else 0)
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

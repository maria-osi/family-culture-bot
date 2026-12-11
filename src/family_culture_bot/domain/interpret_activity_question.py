from datetime import date

from .activity_question import (
    ActivityQuestion,
    AreaMap,
    ClarificationReason,
    QuestionClarification,
    normalize_question_text,
)
from .question_period import (
    ARTICLES,
    find_date_expression_length,
    find_question_period,
    is_number_word,
)

_AREA_INTRODUCERS = (
    ("en",),
    ("cerca", "de"),
    ("alrededor", "de"),
    ("zona", "de"),
    ("barrio", "de"),
    ("distrito", "de"),
)
_AREA_FORMULA_WORDS = frozenset(
    {"en", "por", "cerca", "alrededor", "de", "zona", "barrio", "distrito"}
)
_NON_AREA_WORDS = frozenset(
    {
        "familia",
        "casa",
        "bici",
        "bicicleta",
        "metro",
        "coche",
        "autobus",
        "bus",
        "tren",
        "grupo",
        "ingles",
        "espanol",
        "frances",
        "directo",
        "vivo",
        "aqui",
    }
)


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
    if _has_only_non_area_words(remaining):
        return None
    question_tokens = normalize_question_text(question).split()
    if not _contains_tokens(question_tokens, phrase_tokens):
        return QuestionClarification(ClarificationReason.UNKNOWN_AREA)
    district = find_question_district(phrase_tokens, area_map)
    if district is None:
        return QuestionClarification(ClarificationReason.UNKNOWN_AREA)
    return district


def _has_only_non_area_words(tokens: list[str]) -> bool:
    words = [
        token
        for token in tokens
        if token not in ARTICLES and token not in _AREA_FORMULA_WORDS
    ]
    return all(word in _NON_AREA_WORDS for word in words)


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
    if _has_unknown_area(tokens):
        return QuestionClarification(ClarificationReason.UNKNOWN_AREA)
    return None


def _find_longest_name_length(
    tokens: list[str], index: int, names: list[list[str]]
) -> int:
    best = 0
    for name in names:
        size = len(name)
        if size > best and tokens[index : index + size] == name:
            best = size
    return best


def _has_unknown_area(tokens: list[str]) -> bool:
    for index in range(len(tokens)):
        for introducer in _AREA_INTRODUCERS:
            size = len(introducer)
            if tuple(tokens[index : index + size]) != introducer:
                continue
            if _is_unknown_area_after(tokens, index, size):
                return True
    return False


def _is_unknown_area_after(tokens: list[str], index: int, size: int) -> bool:
    if tokens[index] == "en" and find_date_expression_length(tokens, index):
        return False
    position = index + size
    while position < len(tokens) and tokens[position] in ARTICLES:
        position += 1
    if position >= len(tokens):
        return False
    candidate = tokens[position]
    if candidate in _NON_AREA_WORDS or any(char.isdigit() for char in candidate):
        return False
    if is_number_word(candidate):
        return False
    return find_date_expression_length(tokens, position) == 0

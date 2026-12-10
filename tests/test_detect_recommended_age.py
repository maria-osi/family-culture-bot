import pytest

from family_culture_bot.domain.detect_recommended_age import (
    RecommendedAge,
    detect_recommended_age,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a partir de 3 años", RecommendedAge(3, None)),
        ("Desde los 4 años", RecommendedAge(4, None)),
        ("Mayores de 12 años", RecommendedAge(12, None)),
        ("de 3 a 5 años", RecommendedAge(3, 5)),
        ("Entre 3 y 5 años", RecommendedAge(3, 5)),
        ("Para 3-5 años", RecommendedAge(3, 5)),
        ("hasta 5 años", RecommendedAge(None, 5)),
        ("Niños de 4 años", RecommendedAge(4, 4)),
        ("<p>Para NIÑOS y niñas de 3 a 5 AÑOS</p>", RecommendedAge(3, 5)),
        ("a partir de 3 anos", RecommendedAge(3, None)),
    ],
)
def test_detects_age(text: str, expected: RecommendedAge) -> None:
    assert detect_recommended_age(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "familiar",
        "adultos",
        "",
        "3 años de historia",
        "de 10 a 20 años de experiencia",
        "de 3 a 5 años y a partir de 8 años",
        "de 5 a 3 años",
        "a partir de 99 años",
        "a partir de 3 meses",
    ],
)
def test_ambiguous_or_missing_age_is_not_detected(text: str) -> None:
    assert detect_recommended_age(text) is None


def test_reads_title_and_description_and_ignores_none() -> None:
    assert detect_recommended_age("Taller", None) is None
    assert detect_recommended_age("Taller", "de 6 a 8 años") == RecommendedAge(6, 8)
    assert detect_recommended_age("Taller a partir de 3 años", "de 6 a 8 años") is None

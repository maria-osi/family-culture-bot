from dataclasses import replace
from datetime import date, time
from decimal import Decimal

from family_culture_bot.application.compose_weekly_digest import (
    TELEGRAM_MESSAGE_LIMIT,
    WeeklyDigestKind,
    compose_weekly_digest,
)
from family_culture_bot.application.find_cultural_activities import (
    CulturalActivitySummary,
)

FRIDAY = date(2026, 12, 11)
ACTIVITY = CulturalActivitySummary(
    title="Taller ficticio",
    venue="Centro cultural de ejemplo",
    area="Centro",
    start_date=date(2026, 12, 12),
    start_time=time(10, 30),
    source="Ayuntamiento de Madrid",
    source_url="https://www.madrid.es/taller-ficticio",
    min_age_years=6,
    max_age_years=10,
    price_eur=Decimal("4.50"),
    is_free=False,
)
UNCONFIRMED = "sin confirmar"


def test_digest_shows_all_fields() -> None:
    digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, (ACTIVITY,), FRIDAY)

    assert digest.kind is WeeklyDigestKind.ACTIVITIES
    assert digest.included == (ACTIVITY,)
    assert "Taller ficticio" in digest.text
    assert "sábado 12 de diciembre" in digest.text
    assert "10:30" in digest.text
    assert "Centro cultural de ejemplo" in digest.text
    assert "4,50" in digest.text
    assert "6 a 10 años" in digest.text
    assert "https://www.madrid.es/taller-ficticio" in digest.text
    assert UNCONFIRMED not in digest.text


def test_digest_marks_missing_data_as_unconfirmed() -> None:
    bare = replace(
        ACTIVITY,
        min_age_years=None,
        max_age_years=None,
        price_eur=None,
        is_free=None,
        start_time=None,
    )

    digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, (bare,), FRIDAY)

    assert digest.text.count(UNCONFIRMED) == 2
    assert "gratuit" not in digest.text.lower()
    assert "0,00" not in digest.text
    assert "10:30" not in digest.text


def test_each_outcome_has_distinct_text() -> None:
    texts = {
        kind: compose_weekly_digest(kind, (), FRIDAY).text
        for kind in WeeklyDigestKind
        if kind is not WeeklyDigestKind.ACTIVITIES
    }
    texts[WeeklyDigestKind.ACTIVITIES] = compose_weekly_digest(
        WeeklyDigestKind.ACTIVITIES, (ACTIVITY,), FRIDAY
    ).text

    assert len(texts) == 5
    assert len(set(texts.values())) == 5
    assert all(text for text in texts.values())


def test_digest_respects_message_limit() -> None:
    many = tuple(
        replace(ACTIVITY, title=f"Taller {number}", source_url=f"https://x.es/{number}")
        for number in range(200)
    )

    digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, many, FRIDAY)

    assert len(digest.text) <= TELEGRAM_MESSAGE_LIMIT
    assert TELEGRAM_MESSAGE_LIMIT == 4096
    assert 0 < len(digest.included) < len(many)
    assert digest.included == many[: len(digest.included)]
    for activity in digest.included:
        assert activity.title in digest.text
        assert activity.source_url in digest.text
    for activity in many[len(digest.included) :]:
        assert f"{activity.title}\n" not in digest.text


def test_long_fields_do_not_exceed_limit() -> None:
    huge = replace(
        ACTIVITY,
        title="T" * 10000,
        venue="L" * 10000,
        source_url="https://x.es/" + "u" * 10000,
    )

    digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, (huge,), FRIDAY)

    assert len(digest.text) <= TELEGRAM_MESSAGE_LIMIT
    assert digest.included == (huge,)
    assert "…" in digest.text


def test_digest_excludes_profile_data() -> None:
    name = "Nombre Sintetico Perfil"
    for kind in WeeklyDigestKind:
        activities = (ACTIVITY,) if kind is WeeklyDigestKind.ACTIVITIES else ()
        digest = compose_weekly_digest(kind, activities, FRIDAY)
        assert name not in digest.text
        assert "Sintetico" not in digest.text

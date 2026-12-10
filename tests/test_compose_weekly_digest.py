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
from family_culture_bot.application.rich_message import measure_length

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
    assert "SÁBADO 12 DE DICIEMBRE" in digest.text
    assert "10:30" in digest.text
    assert "Centro cultural de ejemplo" in digest.text
    assert "4,50" in digest.text
    assert "de 6 a 10 años" in digest.text
    assert "Más información" in digest.text
    assert "https://www.madrid.es/taller-ficticio" not in digest.text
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

    assert digest.text.count(UNCONFIRMED) == 1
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


def test_digest_formats_activity_with_bold_title_symbols_and_link() -> None:
    other = replace(ACTIVITY, title="Otro taller", source_url="https://x.es/otro")

    digest = compose_weekly_digest(
        WeeklyDigestKind.ACTIVITIES, (ACTIVITY, other), FRIDAY
    )

    spans = digest.message.spans
    assert spans[0].bold and spans[0].text.startswith(
        "Actividades este finde (11-13 dic)"
    )
    bold = [span.text for span in spans if span.bold]
    assert bold == [
        spans[0].text,
        "📅 SÁBADO 12 DE DICIEMBRE",
        "Taller ficticio",
        "Otro taller",
    ]
    first, second = digest.text.split("\n\n")[2:]
    lines = first.split("\n")
    assert lines[0] == "Taller ficticio"
    assert lines[1] == "🕐 10:30"
    assert lines[2].startswith("📍") and "Centro cultural de ejemplo" in lines[2]
    assert lines[3].startswith("💶") and "4,50" in lines[3]
    assert lines[4].startswith("👶")
    assert lines[5].startswith("🔗") and "Más información" in lines[5]
    assert len(lines) == 6
    assert second.split("\n")[0] == "Otro taller"


def _age_line(activity: CulturalActivitySummary) -> str:
    digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, (activity,), FRIDAY)
    return next(line for line in digest.text.split("\n") if line.startswith("👶"))


def test_age_line_shows_detected_age() -> None:
    bare = replace(ACTIVITY, min_age_years=None, max_age_years=None)
    cases = (
        (ACTIVITY, "👶 de 6 a 10 años"),
        (replace(bare, min_age_years=3), "👶 a partir de 3 años"),
        (replace(bare, max_age_years=5), "👶 hasta 5 años"),
        (replace(bare, min_age_years=4, max_age_years=4), "👶 4 años"),
        (replace(bare, min_age_years=1, max_age_years=1), "👶 1 año"),
    )
    for activity, expected in cases:
        assert _age_line(activity) == expected


def test_age_line_is_undetected_without_age_and_ignores_title_and_url() -> None:
    activity = replace(
        ACTIVITY,
        min_age_years=None,
        max_age_years=None,
        title="Taller para 5 a 8 años",
        source_url="https://x.es/ninos-de-7-anos",
    )

    assert _age_line(activity) == "👶 sin detectar"


def test_source_is_link_span_without_visible_url() -> None:
    long_url = "https://www.madrid.es/" + "a" * 500 + "?x=1&y=2"
    activity = replace(ACTIVITY, source_url=long_url)

    digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, (activity,), FRIDAY)

    links = [span for span in digest.message.spans if span.url is not None]
    assert [(span.text, span.url) for span in links] == [("Más información", long_url)]
    assert "madrid.es" not in digest.text
    assert "http" not in digest.text
    assert "…" not in links[0].text


def test_unlinkable_urls_omit_only_the_link_line() -> None:
    too_long = "https://x.es/" + "u" * 2048
    boundary = "https://x.es/" + "u" * (2048 - len("https://x.es/"))
    for url in ("ftp://x.es/a", "javascript:alert(1)", "x.es/sin-esquema", too_long):
        activity = replace(ACTIVITY, source_url=url)
        digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, (activity,), FRIDAY)

        assert digest.included == (activity,)
        assert "🔗" not in digest.text
        assert "Más información" not in digest.text
        assert all(span.url is None for span in digest.message.spans)
        assert "Taller ficticio" in digest.text and "👶 de 6 a 10 años" in digest.text
    ok = compose_weekly_digest(
        WeeklyDigestKind.ACTIVITIES, (replace(ACTIVITY, source_url=boundary),), FRIDAY
    )
    assert "🔗" in ok.text


def test_digest_respects_message_limit_in_utf16() -> None:
    many = tuple(
        replace(
            ACTIVITY,
            title=f"Taller {number} 🎨🎨🎨",
            source_url=f"https://x.es/{number}",
        )
        for number in range(200)
    )

    digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, many, FRIDAY)

    assert TELEGRAM_MESSAGE_LIMIT == 4096
    assert measure_length(digest.text) <= TELEGRAM_MESSAGE_LIMIT
    assert len(digest.text) < measure_length(digest.text)
    assert 0 < len(digest.included) < len(many)
    assert digest.included == many[: len(digest.included)]
    for activity in digest.included:
        assert f"{activity.title}\n" in digest.text
    for activity in many[len(digest.included) :]:
        assert f"{activity.title}\n" not in digest.text
    extended = compose_weekly_digest(
        WeeklyDigestKind.ACTIVITIES, many[: len(digest.included) + 1], FRIDAY
    )
    assert extended.included == digest.included


def test_measure_length_counts_utf16_units() -> None:
    assert measure_length("abc") == 3
    assert measure_length("🎨") == 2
    assert measure_length("📅 á") == 4


def test_long_fields_do_not_exceed_limit() -> None:
    huge = replace(
        ACTIVITY,
        title="T" * 10000,
        venue="L" * 10000,
        source_url="https://x.es/" + "u" * 1000,
    )

    digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, (huge,), FRIDAY)

    assert measure_length(digest.text) <= TELEGRAM_MESSAGE_LIMIT
    assert digest.included == (huge,)
    assert "T" * 119 + "…" in digest.text
    assert "L" * 99 + "…" in digest.text
    assert "T" * 120 not in digest.text
    link = next(span for span in digest.message.spans if span.url)
    assert link.url == huge.source_url


def test_first_activity_that_does_not_fit_leaves_none_included() -> None:
    from family_culture_bot.application import compose_weekly_digest as module

    original = module.TELEGRAM_MESSAGE_LIMIT
    module.TELEGRAM_MESSAGE_LIMIT = 50
    try:
        digest = compose_weekly_digest(WeeklyDigestKind.ACTIVITIES, (ACTIVITY,), FRIDAY)
    finally:
        module.TELEGRAM_MESSAGE_LIMIT = original

    assert digest.included == ()
    assert digest.text.startswith("Actividades este finde (11-13 dic)")
    assert "Taller ficticio" not in digest.text


def test_fixed_messages_are_single_plain_span() -> None:
    for kind in WeeklyDigestKind:
        if kind is WeeklyDigestKind.ACTIVITIES:
            continue
        digest = compose_weekly_digest(kind, (), FRIDAY)

        assert len(digest.message.spans) == 1
        span = digest.message.spans[0]
        assert not span.bold and span.url is None
        assert digest.included == ()


def test_digest_excludes_profile_data() -> None:
    name = "Nombre Sintetico Perfil"
    for kind in WeeklyDigestKind:
        activities = (ACTIVITY,) if kind is WeeklyDigestKind.ACTIVITIES else ()
        digest = compose_weekly_digest(kind, activities, FRIDAY)
        assert name not in digest.text
        assert "Sintetico" not in digest.text


def test_message_never_mentions_weekend() -> None:
    for kind in WeeklyDigestKind:
        activities = (ACTIVITY,) if kind is WeeklyDigestKind.ACTIVITIES else ()

        digest = compose_weekly_digest(kind, activities, FRIDAY)

        assert "fin de semana" not in digest.text.lower()


def test_digest_warns_when_a_source_failed() -> None:
    digest = compose_weekly_digest(
        WeeklyDigestKind.ACTIVITIES, (ACTIVITY,), FRIDAY, partial_failure=True
    )

    assert digest.included == (ACTIVITY,)
    assert digest.text.endswith("puede faltar alguna actividad.")
    assert "Aviso" in digest.text


def test_fixed_digests_also_carry_the_warning() -> None:
    digest = compose_weekly_digest(
        WeeklyDigestKind.NO_MATCHES, (), FRIDAY, partial_failure=True
    )

    assert "Aviso" in digest.text


def test_total_source_failure_has_no_extra_warning() -> None:
    digest = compose_weekly_digest(
        WeeklyDigestKind.SOURCE_FAILURE, (), FRIDAY, partial_failure=True
    )

    assert "Aviso" not in digest.text


def test_warning_never_pushes_the_digest_over_the_limit() -> None:
    many = tuple(replace(ACTIVITY, title=f"Taller {index}") for index in range(200))

    digest = compose_weekly_digest(
        WeeklyDigestKind.ACTIVITIES, many, FRIDAY, partial_failure=True
    )

    assert measure_length(digest.text) <= TELEGRAM_MESSAGE_LIMIT
    assert "Aviso" in digest.text

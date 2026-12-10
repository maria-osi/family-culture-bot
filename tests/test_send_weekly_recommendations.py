import json
from dataclasses import replace
from datetime import date, time

import pytest

from family_culture_bot.application.compose_weekly_digest import (
    TELEGRAM_MESSAGE_LIMIT,
    WeeklyDigestKind,
    compose_weekly_digest,
)
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    ActivitySourceError,
    CulturalActivitySummary,
)
from family_culture_bot.application.rich_message import RichMessage, measure_length
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
    WeeklyDeliveryOutcome,
    send_weekly_recommendations,
)
from family_culture_bot.domain.weekly_delivery import (
    find_activity_fingerprint,
    find_retention_cutoff,
)
from family_culture_bot.infrastructure.sources.madrid_activity_source import (
    MadridActivitySource,
)

FRIDAY = date(2026, 12, 11)
SUNDAY = date(2026, 12, 13)
ACTIVITY = CulturalActivitySummary(
    title="Taller ficticio",
    venue="Centro cultural de ejemplo",
    area="Centro",
    start_date=FRIDAY,
    start_time=time(10),
    source="Ayuntamiento de Madrid",
    source_url="https://www.madrid.es/taller-ficticio",
)


def make(title: str, day: date = FRIDAY) -> CulturalActivitySummary:
    return replace(
        ACTIVITY, title=title, start_date=day, source_url=f"https://x.es/{title}"
    )


def fingerprint(activity: CulturalActivitySummary) -> str:
    return find_activity_fingerprint(activity.source_url, activity.start_date)


class Source:
    def __init__(self, result: ActivitySearchResult | None = None) -> None:
        self.result = result or ActivitySearchResult((), 0)
        self.calls = 0

    def find_cultural_activities(self) -> ActivitySearchResult:
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class FailingSource:
    def find_cultural_activities(self) -> ActivitySearchResult:
        raise ActivitySourceError(cause=ValueError("secreto"))


class Sender:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[str] = []

    def send_message(self, message: RichMessage) -> None:
        if self.fail:
            raise MessageDeliveryError()
        self.sent.append(message.plain_text)


class Log:
    def __init__(self) -> None:
        self.confirmed: dict[date, tuple[str, ...]] = {}
        self.purged: list[date] = []
        self.events: list[str] = []

    def find_confirmed_delivery(self, friday: date) -> bool:
        self.events.append("find_confirmed")
        return friday in self.confirmed

    def find_delivered_fingerprints(self) -> frozenset[str]:
        return frozenset(f for values in self.confirmed.values() for f in values)

    def record_confirmed_delivery(
        self, friday: date, fingerprints: tuple[str, ...]
    ) -> None:
        self.events.append("record")
        self.confirmed[friday] = fingerprints

    def purge_expired_deliveries(self, before: date) -> None:
        self.events.append("purge")
        self.purged.append(before)


def result(*activities: CulturalActivitySummary) -> ActivitySearchResult:
    return ActivitySearchResult(tuple(activities), 0)


def test_search_uses_delivery_window() -> None:
    inside = (make("viernes"), make("domingo", SUNDAY))
    outside = (
        make("anterior", date(2026, 12, 4)),
        make("lunes", date(2026, 12, 21)),
    )
    source = Source(result(*inside, *outside))
    sender, log = Sender(), Log()

    outcome = send_weekly_recommendations(source, sender, log, FRIDAY)

    assert outcome is WeeklyDeliveryOutcome.ACTIVITIES
    assert "viernes" in sender.sent[0]
    assert "domingo" in sender.sent[0]
    assert "anterior" not in sender.sent[0]
    assert "lunes" not in sender.sent[0]
    assert log.confirmed[FRIDAY] == tuple(fingerprint(a) for a in inside)


def test_only_included_activities_are_recorded() -> None:
    many = tuple(make(f"Taller{number}") for number in range(200))
    sender, log = Sender(), Log()

    send_weekly_recommendations(Source(result(*many)), sender, log, FRIDAY)

    text = sender.sent[0]
    recorded = log.confirmed[FRIDAY]
    in_text = {a for a in many if a.title + "\n" in text}
    assert measure_length(text) <= TELEGRAM_MESSAGE_LIMIT
    assert 0 < len(in_text) < len(many)
    assert set(recorded) == {fingerprint(a) for a in in_text}
    assert len(recorded) == len(in_text)


def test_confirmed_delivery_is_not_repeated() -> None:
    source, sender, log = Source(result(make("a"))), Sender(), Log()

    first = send_weekly_recommendations(source, sender, log, FRIDAY)
    second = send_weekly_recommendations(source, sender, log, FRIDAY)

    assert first is WeeklyDeliveryOutcome.ACTIVITIES
    assert second is WeeklyDeliveryOutcome.ALREADY_DELIVERED
    assert len(sender.sent) == 1
    assert source.calls == 1


def test_unconfirmed_delivery_is_retried() -> None:
    source, log = Source(result(make("a"))), Log()

    with pytest.raises(MessageDeliveryError):
        send_weekly_recommendations(source, Sender(fail=True), log, FRIDAY)
    assert log.confirmed == {}

    sender = Sender()
    outcome = send_weekly_recommendations(source, sender, log, FRIDAY)

    assert outcome is WeeklyDeliveryOutcome.ACTIVITIES
    assert len(sender.sent) == 1
    assert FRIDAY in log.confirmed


def test_delivered_activities_are_not_repeated() -> None:
    sent = make("a")
    log = Log()
    log.confirmed[date(2026, 12, 4)] = (fingerprint(sent),)
    changed = replace(sent, title="Titulo cambiado", venue="Otro lugar")
    new = make("nueva")
    sender = Sender()

    outcome = send_weekly_recommendations(
        Source(result(changed, new)), sender, log, FRIDAY
    )

    assert outcome is WeeklyDeliveryOutcome.ACTIVITIES
    assert "Titulo cambiado" not in sender.sent[0]
    assert "nueva" in sender.sent[0]
    assert log.confirmed[FRIDAY] == (fingerprint(new),)


def test_nothing_new_when_all_already_delivered() -> None:
    sent = make("a")
    log = Log()
    log.confirmed[date(2026, 12, 4)] = (fingerprint(sent),)
    sender = Sender()

    outcome = send_weekly_recommendations(Source(result(sent)), sender, log, FRIDAY)

    assert outcome is WeeklyDeliveryOutcome.NOTHING_NEW
    assert sender.sent == [
        compose_weekly_digest(WeeklyDigestKind.NOTHING_NEW, (), FRIDAY).text
    ]
    assert log.confirmed[FRIDAY] == ()


def test_each_result_has_its_outcome() -> None:
    cases = {
        WeeklyDeliveryOutcome.EMPTY_AGENDA: Source(ActivitySearchResult((), 0)),
        WeeklyDeliveryOutcome.NO_MATCHES: Source(
            result(make("lunes", date(2026, 12, 21)))
        ),
        WeeklyDeliveryOutcome.SOURCE_FAILURE: FailingSource(),
    }
    texts = set()
    for expected, source in cases.items():
        sender = Sender()
        assert send_weekly_recommendations(source, sender, Log(), FRIDAY) is expected
        texts.add(sender.sent[0])
    assert len(texts) == 3


def test_source_failure_sends_degraded_notice() -> None:
    sender, log = Sender(), Log()

    outcome = send_weekly_recommendations(FailingSource(), sender, log, FRIDAY)

    assert outcome is WeeklyDeliveryOutcome.SOURCE_FAILURE
    assert sender.sent == [
        compose_weekly_digest(WeeklyDigestKind.SOURCE_FAILURE, (), FRIDAY).text
    ]
    assert "secreto" not in sender.sent[0]
    assert log.confirmed == {FRIDAY: ()}
    assert send_weekly_recommendations(FailingSource(), sender, log, FRIDAY) is (
        WeeklyDeliveryOutcome.ALREADY_DELIVERED
    )


def test_purges_expired_before_checking_and_records_after_sending() -> None:
    log = Log()

    send_weekly_recommendations(Source(result(make("a"))), Sender(), log, FRIDAY)

    assert log.purged == [find_retention_cutoff(FRIDAY)]
    assert log.events == ["purge", "find_confirmed", "record"]


def test_purge_runs_even_when_already_delivered() -> None:
    log = Log()
    log.confirmed[FRIDAY] = ()

    send_weekly_recommendations(Source(), Sender(), log, FRIDAY)

    assert log.purged == [find_retention_cutoff(FRIDAY)]


def test_non_friday_is_rejected_without_side_effects() -> None:
    from family_culture_bot.domain.errors import DomainError

    sender, log = Sender(), Log()
    with pytest.raises(DomainError):
        send_weekly_recommendations(Source(), sender, log, date(2026, 12, 12))
    assert sender.sent == []
    assert log.confirmed == {}


def test_delivery_error_hides_cause_in_message() -> None:
    error = MessageDeliveryError(cause=ValueError("token-secreto"))
    assert "token-secreto" not in str(error)
    assert isinstance(error.cause, ValueError)


def test_fingerprints_do_not_depend_on_message_format() -> None:
    activities = (make("a"), make("b", SUNDAY))
    sender, log = Sender(), Log()

    send_weekly_recommendations(Source(result(*activities)), sender, log, FRIDAY)

    expected = tuple(
        find_activity_fingerprint(a.source_url, a.start_date) for a in activities
    )
    assert log.confirmed[FRIDAY] == expected
    assert expected == tuple(fingerprint(a) for a in activities)
    for value in log.confirmed[FRIDAY]:
        assert value not in sender.sent[0]
        assert "Taller" not in value and "Más información" not in value
    reformatted = tuple(
        replace(a, venue="Otro lugar", title="Otro") for a in activities
    )
    other_log = Log()
    send_weekly_recommendations(
        Source(result(*reformatted)), Sender(), other_log, FRIDAY
    )
    assert other_log.confirmed[FRIDAY] == expected


def test_sender_receives_rich_message_from_digest() -> None:
    received: list[object] = []

    class Capturing:
        def send_message(self, message: RichMessage) -> None:
            received.append(message)

    send_weekly_recommendations(Source(result(make("a"))), Capturing(), Log(), FRIDAY)

    assert isinstance(received[0], RichMessage)
    assert any(span.bold for span in received[0].spans)


def madrid_source(*events: dict[str, str]) -> MadridActivitySource:
    entries = [
        {
            "event-location": "Centro cultural de ejemplo",
            "address": {
                "district": {
                    "@id": "https://datos.madrid.es/territorio/Distrito/Centro"
                }
            },
            "free": 1,
            **event,
        }
        for event in events
    ]
    payload = json.dumps({"@graph": entries}).encode()
    return MadridActivitySource(lambda: payload)


def test_series_started_before_window_is_excluded() -> None:
    source = madrid_source(
        {
            "title": "Serie ficticia",
            "dtstart": "2026-07-07 00:00:00",
            "dtend": "2027-01-20 00:00:00",
            "link": "https://www.madrid.es/serie-ficticia",
        }
    )
    sender, log = Sender(), Log()

    outcome = send_weekly_recommendations(source, sender, log, FRIDAY)

    assert outcome is WeeklyDeliveryOutcome.NO_MATCHES
    assert "Serie ficticia" not in sender.sent[0]
    assert log.confirmed[FRIDAY] == ()


def test_only_window_dates_are_shown() -> None:
    def event(title: str, start: str, end: str | None = None) -> dict[str, str]:
        fields = {
            "title": title,
            "dtstart": f"{start} 00:00:00",
            "link": f"https://www.madrid.es/{title}",
        }
        return {**fields, "dtend": f"{end} 00:00:00"} if end else fields

    source = madrid_source(
        event("Sabado", "2026-12-12"),
        event("Domingo", "2026-12-13", "2027-01-20"),
        event("Jueves", "2026-12-10"),
        event("Lunes", "2026-12-14"),
    )
    sender, log = Sender(), Log()

    send_weekly_recommendations(source, sender, log, FRIDAY)

    text = sender.sent[0]
    assert "sábado 12 de diciembre" in text and "Sabado" in text
    assert "domingo 13 de diciembre" in text and "Domingo" in text
    assert "Jueves" not in text and "Lunes" not in text
    assert len(log.confirmed[FRIDAY]) == 2


def test_repeated_link_records_only_dates_inside_window() -> None:
    link = "https://www.madrid.es/misma-actividad"
    source = madrid_source(
        *(
            {"title": "Repetida", "dtstart": f"2026-12-{day} 00:00:00", "link": link}
            for day in ("05", "12", "21")
        )
    )
    sender, log = Sender(), Log()

    send_weekly_recommendations(source, sender, log, FRIDAY)

    assert log.confirmed[FRIDAY] == (
        find_activity_fingerprint(link, date(2026, 12, 12)),
    )
    assert "sábado 12 de diciembre" in sender.sent[0]


def test_digest_cut_keeps_the_nearest_activities() -> None:
    far = tuple(
        replace(make(f"Lejana{n}", FRIDAY), area="Otra", start_time=time(9))
        for n in range(200)
    )
    near = tuple(
        replace(make(f"Cercana{n}", FRIDAY), area="Centro", start_time=time(20))
        for n in range(3)
    )
    sender, log = Sender(), Log()

    send_weekly_recommendations(
        Source(result(*far, *near)), sender, log, FRIDAY, home_area="Centro"
    )

    recorded = log.confirmed[FRIDAY]
    assert len(recorded) < len(far) + len(near)
    for activity in near:
        assert fingerprint(activity) in recorded
        assert activity.title in sender.sent[0]
    assert fingerprint(far[-1]) not in recorded
    assert far[-1].title not in sender.sent[0]
    assert set(recorded) <= {fingerprint(a) for a in (*far, *near)}


def test_digest_cut_prefers_home_then_nearby_over_the_rest() -> None:
    rest = tuple(replace(make(f"Resto{n}"), area="Otra") for n in range(200))
    nearby = replace(make("Vecina", FRIDAY), area="Retiro")
    home = replace(make("Propia", FRIDAY), area="Centro")
    sender, log = Sender(), Log()

    send_weekly_recommendations(
        Source(result(*rest, nearby, home)),
        sender,
        log,
        FRIDAY,
        home_area="Centro",
        nearby_areas=("Retiro",),
    )

    recorded = log.confirmed[FRIDAY]
    assert recorded[:2] == (fingerprint(home), fingerprint(nearby))


def test_child_age_bands_keep_only_compatible_activities() -> None:
    fits = replace(make("Encaja"), min_age_years=3)
    older = replace(make("Mayores"), min_age_years=6, max_age_years=12)
    teens = replace(make("Adolescentes"), min_age_years=14)
    unknown = make("SinEdad")
    sender, log = Sender(), Log()

    outcome = send_weekly_recommendations(
        Source(result(fits, older, teens, unknown)),
        sender,
        log,
        FRIDAY,
        child_age_bands=((3, 5),),
    )

    assert outcome is WeeklyDeliveryOutcome.ACTIVITIES
    assert log.confirmed[FRIDAY] == (fingerprint(fits),)
    assert "Encaja" in sender.sent[0]
    for title in ("Mayores", "Adolescentes", "SinEdad"):
        assert title not in sender.sent[0]


def test_child_age_bands_without_matches_send_the_no_matches_message() -> None:
    older = replace(make("Mayores"), min_age_years=6, max_age_years=12)
    sender, log = Sender(), Log()

    outcome = send_weekly_recommendations(
        Source(result(older, make("SinEdad"))),
        sender,
        log,
        FRIDAY,
        child_age_bands=((3, 5),),
    )

    assert outcome is WeeklyDeliveryOutcome.NO_MATCHES


def test_without_child_age_bands_the_weekly_send_does_not_filter_by_age() -> None:
    older = replace(make("Mayores"), min_age_years=6, max_age_years=12)
    unknown = make("SinEdad")
    sender, log = Sender(), Log()

    send_weekly_recommendations(Source(result(older, unknown)), sender, log, FRIDAY)

    assert set(log.confirmed[FRIDAY]) == {fingerprint(older), fingerprint(unknown)}


def test_digest_is_sorted_by_date_and_groups_proximity_within_each_date() -> None:
    sunday_home = replace(make("DomingoCasa", SUNDAY), area="Centro")
    friday_far = replace(make("ViernesLejos", FRIDAY), area="Otra")
    friday_home = replace(make("ViernesCasa", FRIDAY), area="Centro")
    friday_nearby = replace(make("ViernesCerca", FRIDAY), area="Retiro")
    sender, log = Sender(), Log()

    send_weekly_recommendations(
        Source(result(sunday_home, friday_far, friday_nearby, friday_home)),
        sender,
        log,
        FRIDAY,
        home_area="Centro",
        nearby_areas=("Retiro",),
    )

    text = sender.sent[0]
    order = ["ViernesCasa", "ViernesCerca", "ViernesLejos", "DomingoCasa"]
    assert [text.index(title) for title in order] == sorted(
        text.index(title) for title in order
    )
    assert text.count("En tu zona") == 2
    assert "Centro" not in text.replace("Centro cultural", "")


def test_without_areas_the_weekly_order_is_unchanged() -> None:
    first = replace(make("Primera"), area="Otra")
    second = replace(make("Segunda"), area="Centro")
    sender, log = Sender(), Log()

    send_weekly_recommendations(Source(result(first, second)), sender, log, FRIDAY)

    assert log.confirmed[FRIDAY] == (fingerprint(first), fingerprint(second))


def test_areas_are_keyword_only_and_never_reach_message_or_log() -> None:
    activity = replace(make("Taller"), area="Zona Unica")
    sender, log = Sender(), Log()

    send_weekly_recommendations(
        Source(result(activity)),
        sender,
        log,
        FRIDAY,
        home_area="Zona Unica",
        nearby_areas=("Zona Vecina",),
    )

    assert "Zona Vecina" not in sender.sent[0]
    assert "Zona Unica" not in repr(log.confirmed)
    with pytest.raises(TypeError):
        send_weekly_recommendations(  # type: ignore[misc]
            Source(), Sender(), Log(), FRIDAY, "Zona Unica"
        )


def test_partial_source_failure_sends_activities_with_a_warning() -> None:
    sender, log = Sender(), Log()
    partial = replace(result(make("viernes")), failed_source_count=1)

    outcome = send_weekly_recommendations(Source(partial), sender, log, FRIDAY)

    assert outcome is WeeklyDeliveryOutcome.ACTIVITIES
    assert sender.sent == [
        compose_weekly_digest(
            WeeklyDigestKind.ACTIVITIES,
            (make("viernes"),),
            FRIDAY,
            partial_failure=True,
        ).text
    ]
    assert "Aviso" in sender.sent[0]
    assert log.confirmed[FRIDAY] == (fingerprint(make("viernes")),)

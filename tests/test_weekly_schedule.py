from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
)
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
    WeeklyDeliveryOutcome,
    send_weekly_recommendations,
)
from family_culture_bot.presentation.schedule.weekly_schedule import (
    ScheduleConfigError,
    find_next_run,
    parse_send_time,
    run_weekly_schedule,
)

MADRID = ZoneInfo("Europe/Madrid")
SEND_TIME = time(9, 0)
FRIDAY = 4


def madrid(year: int, month: int, day: int, hour: int = 0, minute: int = 0):
    return datetime(year, month, day, hour, minute, tzinfo=MADRID)


class FakeClock:
    """Reloj y sleep simulados: dormir avanza el reloj, nunca espera."""

    def __init__(self, start: datetime, end: datetime, jump: timedelta | None = None):
        self.now = start.astimezone(UTC)
        self.end = end.astimezone(UTC)
        self.sleeps: list[float] = []
        self.jump = jump

    def clock(self) -> datetime:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        extra = self.jump if self.jump is not None else timedelta(0)
        self.jump = None
        self.now += timedelta(seconds=seconds) + extra

    def should_stop(self) -> bool:
        return self.now >= self.end


def run(start: datetime, end: datetime, deliver=None, jump=None):
    fake = FakeClock(start, end, jump)
    calls: list[tuple[date, datetime]] = []

    def default_deliver(friday: date) -> None:
        calls.append((friday, fake.now.astimezone(MADRID)))

    def wrapped(friday: date) -> object:
        calls.append((friday, fake.now.astimezone(MADRID)))
        return deliver(friday)

    run_weekly_schedule(
        wrapped if deliver else default_deliver,
        send_time=SEND_TIME,
        clock=fake.clock,
        sleep=fake.sleep,
        should_stop=fake.should_stop,
    )
    return fake, calls


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (madrid(2026, 1, 5), madrid(2026, 1, 26)),  # invierno
        (madrid(2026, 7, 6), madrid(2026, 7, 27)),  # verano
        (madrid(2026, 3, 23), madrid(2026, 4, 13)),  # cambio a verano (29 mar)
        (madrid(2026, 10, 19), madrid(2026, 11, 9)),  # cambio a invierno (25 oct)
    ],
)
def test_next_run_in_madrid_time_across_dst(start, end):
    _, calls = run(start, end)

    fridays = [
        start.date() + timedelta(days=offset)
        for offset in range((end.date() - start.date()).days)
        if (start.date() + timedelta(days=offset)).weekday() == FRIDAY
    ]
    assert [friday for friday, _ in calls] == fridays
    for friday, moment in calls:
        assert moment.weekday() == FRIDAY
        assert moment.date() == friday
        assert moment.time() == SEND_TIME


def test_find_next_run_picks_the_upcoming_friday():
    wednesday = madrid(2026, 12, 9, 12)
    saturday = madrid(2026, 12, 12, 8)
    early_friday = madrid(2026, 12, 11, 8, 59)

    assert find_next_run(wednesday, SEND_TIME) == madrid(2026, 12, 11, 9)
    assert find_next_run(saturday, SEND_TIME) == madrid(2026, 12, 18, 9)
    assert find_next_run(early_friday, SEND_TIME) == madrid(2026, 12, 11, 9)


def test_find_next_run_uses_madrid_date_for_other_time_zones():
    # 23:30 UTC del jueves ya es viernes 00:30 en Madrid (invierno).
    moment = datetime(2026, 12, 10, 23, 30, tzinfo=UTC)

    assert find_next_run(moment, SEND_TIME) == madrid(2026, 12, 11, 9)


def test_find_next_run_returns_now_after_the_hour_on_friday():
    late = madrid(2026, 12, 11, 15)

    assert find_next_run(late, SEND_TIME) == late


def test_late_start_on_friday_delivers_once():
    start = madrid(2026, 12, 11, 15)
    fake, calls = run(start, madrid(2026, 12, 12, 12))

    assert [friday for friday, _ in calls] == [date(2026, 12, 11)]
    assert calls[0][1] == start
    assert fake.sleeps[0] <= 3600


def test_late_start_does_not_send_when_already_confirmed():
    confirmed: set[date] = {date(2026, 12, 11)}
    sent: list[str] = []

    class Source:
        def find_cultural_activities(self):
            return ActivitySearchResult((), 0)

    class Sender:
        def send_message(self, message) -> None:
            sent.append(message.plain_text)

    class Log:
        def find_confirmed_delivery(self, friday):
            return friday in confirmed

        def find_delivered_fingerprints(self):
            return frozenset()

        def record_confirmed_delivery(self, friday, fingerprints):
            confirmed.add(friday)

        def purge_expired_deliveries(self, before):
            pass

    outcomes: list[WeeklyDeliveryOutcome] = []

    def deliver(friday: date) -> None:
        outcomes.append(send_weekly_recommendations(Source(), Sender(), Log(), friday))

    run(madrid(2026, 12, 11, 15), madrid(2026, 12, 12, 12), deliver)

    assert outcomes == [WeeklyDeliveryOutcome.ALREADY_DELIVERED]
    assert sent == []


def test_start_before_the_hour_waits_and_delivers_at_the_hour():
    fake, calls = run(madrid(2026, 12, 11, 7), madrid(2026, 12, 11, 12))

    assert calls == [(date(2026, 12, 11), madrid(2026, 12, 11, 9))]
    assert fake.sleeps[:2] == [3600, 3600]


def test_delivery_failure_retries_same_friday_every_30_minutes():
    def deliver(friday: date) -> None:
        raise MessageDeliveryError()

    _, calls = run(madrid(2026, 12, 11, 22), madrid(2026, 12, 13), deliver)

    moments = [moment for _, moment in calls]
    assert moments == [
        madrid(2026, 12, 11, 22),
        madrid(2026, 12, 11, 22, 30),
        madrid(2026, 12, 11, 23),
        madrid(2026, 12, 11, 23, 30),
    ]
    assert {friday for friday, _ in calls} == {date(2026, 12, 11)}


def test_delivery_failure_is_not_carried_to_another_day():
    def deliver(friday: date) -> None:
        raise MessageDeliveryError()

    _, calls = run(madrid(2026, 12, 11, 23, 45), madrid(2026, 12, 14), deliver)

    assert [moment for _, moment in calls] == [madrid(2026, 12, 11, 23, 45)]


def test_retry_succeeds_and_stops_retrying():
    state = {"calls": 0}

    def deliver(friday: date) -> None:
        state["calls"] += 1
        if state["calls"] == 1:
            raise MessageDeliveryError()

    _, calls = run(madrid(2026, 12, 11, 10), madrid(2026, 12, 12, 12), deliver)

    assert [moment for _, moment in calls] == [
        madrid(2026, 12, 11, 10),
        madrid(2026, 12, 11, 10, 30),
    ]


def test_sleep_is_chunked_and_recomputed():
    fake, calls = run(madrid(2026, 12, 7, 0), madrid(2026, 12, 11, 12))

    assert fake.sleeps
    assert all(0 < seconds <= 3600 for seconds in fake.sleeps)
    assert [moment for _, moment in calls] == [madrid(2026, 12, 11, 9)]


def test_clock_jump_after_suspension_delivers_without_accumulating_waits():
    # Un sleep de 1 h dura en realidad 2 días: el equipo estuvo suspendido.
    jump = timedelta(days=2)
    start = madrid(2026, 12, 9, 12)  # miércoles
    fake, calls = run(start, madrid(2026, 12, 12, 12), jump=jump)

    assert fake.sleeps[0] == 3600.0
    assert [moment.weekday() for _, moment in calls] == [FRIDAY]
    # Tras despertar el viernes a las 13:00 envía de inmediato, sin más esperas.
    assert calls[0][1] == madrid(2026, 12, 11, 13)


def test_clock_jump_over_the_whole_friday_waits_for_the_next_one():
    start = madrid(2026, 12, 9, 12)
    _, calls = run(start, madrid(2026, 12, 19), jump=timedelta(days=3))

    assert [friday for friday, _ in calls] == [date(2026, 12, 18)]
    assert calls[0][1] == madrid(2026, 12, 18, 9)


@pytest.mark.parametrize("text", ["00:00", "09:00", "23:59", "12:30"])
def test_parse_send_time_accepts_well_formed_times(text):
    hour, minute = text.split(":")

    assert parse_send_time(text) == time(int(hour), int(minute))


@pytest.mark.parametrize(
    "text",
    [
        "",
        "9:00",
        "24:00",
        "09:60",
        "abc",
        "09-00",
        "09:00:00",
        " 09:00",
        "09:0",
        "٠٩:٠٠",
    ],
)
def test_parse_send_time_rejects_malformed_times(text):
    with pytest.raises(ScheduleConfigError) as error:
        parse_send_time(text)

    assert text.strip() == "" or text not in str(error.value)

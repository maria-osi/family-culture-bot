import re
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from family_culture_bot.application.find_next_weekly_delivery import (
    find_next_weekly_delivery,
)
from family_culture_bot.application.send_weekly_recommendations import (
    MessageDeliveryError,
)

_MADRID = ZoneInfo("Europe/Madrid")
_MAX_SLEEP = timedelta(hours=1)
_RETRY_DELAY = timedelta(minutes=30)
_SEND_TIME_PATTERN = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")


class ScheduleConfigError(ValueError):
    def __init__(self) -> None:
        super().__init__("La hora de envío debe tener el formato HH:MM.")


def parse_send_time(text: str) -> time:
    match = _SEND_TIME_PATTERN.fullmatch(text) if isinstance(text, str) else None
    if match is None:
        raise ScheduleConfigError
    return time(int(match.group(1)), int(match.group(2)))


def find_next_run(now: datetime, send_time: time) -> datetime:
    local_now = now.astimezone(_MADRID)
    today = local_now.date()
    run_date = find_next_weekly_delivery(today)
    days_ahead = (run_date - today).days
    run = datetime.combine(run_date, send_time, tzinfo=_MADRID)
    if days_ahead == 0 and run <= local_now:
        return now
    return run


def _until(target: datetime, now: datetime) -> float:
    delta = target.astimezone(UTC) - now.astimezone(UTC)
    return max(delta, timedelta(0)).total_seconds()


def run_weekly_schedule(
    deliver: Callable[[date], object],
    *,
    send_time: time,
    clock: Callable[[], datetime],
    sleep: Callable[[float], None],
    should_stop: Callable[[], bool],
) -> None:
    handled: date | None = None
    retry_at: datetime | None = None
    while not should_stop():
        now = clock()
        today = now.astimezone(_MADRID).date()
        if retry_at is not None and now < retry_at:
            sleep(min(_until(retry_at, now), _MAX_SLEEP.total_seconds()))
            continue
        base = now
        if handled == today:
            base = datetime.combine(today + timedelta(days=1), time.min, tzinfo=_MADRID)
        target = find_next_run(base, send_time)
        if target > now:
            sleep(min(_until(target, now), _MAX_SLEEP.total_seconds()))
            continue
        try:
            deliver(today)
        except MessageDeliveryError:
            next_try = now + _RETRY_DELAY
            if next_try.astimezone(_MADRID).date() == today:
                retry_at = next_try
                continue
        handled = today
        retry_at = None

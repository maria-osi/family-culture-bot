from datetime import date

import pytest

from family_culture_bot.domain.errors import DomainError, ErrorKind
from family_culture_bot.domain.weekly_delivery import (
    DELIVERY_RETENTION_DAYS,
    find_activity_fingerprint,
    find_delivery_window,
    find_next_delivery_date,
    find_retention_cutoff,
)

FRIDAY = date(2026, 12, 11)


def test_delivery_window() -> None:
    assert find_delivery_window(FRIDAY) == (date(2026, 12, 11), date(2026, 12, 13))


@pytest.mark.parametrize("offset", [1, 2, 3, 4, 5, 6])
def test_delivery_window_rejects_non_friday(offset: int) -> None:
    day = date.fromordinal(FRIDAY.toordinal() + offset)
    with pytest.raises(DomainError) as error:
        find_delivery_window(day)
    assert error.value.kind is ErrorKind.VALIDATION


PREVIOUS_FRIDAY = date(2026, 12, 4)


def test_next_delivery_date_keeps_a_friday() -> None:
    assert find_next_delivery_date(FRIDAY) == FRIDAY


@pytest.mark.parametrize("offset", [1, 2, 3, 4, 5, 6])
def test_next_delivery_date_moves_to_the_following_friday(offset: int) -> None:
    day = date.fromordinal(PREVIOUS_FRIDAY.toordinal() + offset)
    assert find_next_delivery_date(day) == FRIDAY


def test_next_delivery_date_rejects_non_date() -> None:
    with pytest.raises(DomainError) as error:
        find_next_delivery_date("2026-12-11")  # type: ignore[arg-type]
    assert error.value.kind is ErrorKind.VALIDATION


def test_retention_cutoff() -> None:
    assert DELIVERY_RETENTION_DAYS == 56
    assert find_retention_cutoff(FRIDAY) == date(2026, 10, 16)


def test_fingerprint_is_stable_hex_of_public_data() -> None:
    first = find_activity_fingerprint("https://www.madrid.es/a", FRIDAY)
    assert first == find_activity_fingerprint("https://www.madrid.es/a", FRIDAY)
    assert len(first) == 64
    int(first, 16)
    assert first != find_activity_fingerprint("https://www.madrid.es/b", FRIDAY)
    assert first != find_activity_fingerprint(
        "https://www.madrid.es/a", date(2026, 12, 12)
    )

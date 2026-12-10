import sqlite3
import stat
from datetime import date
from pathlib import Path

import pytest

from family_culture_bot.infrastructure.sqlite.delivery_log import (
    DeliveryLogError,
    SqliteDeliveryLog,
)

FRIDAY = date(2026, 12, 11)
PREVIOUS_FRIDAY = date(2026, 12, 4)
FINGERPRINT_A = "a" * 64
FINGERPRINT_B = "b" * 64


def read_rows(path: Path, query: str) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


def test_missing_file_is_created(tmp_path):
    path = tmp_path / "nested" / "delivery_log.db"

    log = SqliteDeliveryLog(path)

    assert path.exists()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert log.find_confirmed_delivery(FRIDAY) is False
    assert log.find_delivered_fingerprints() == frozenset()


def test_empty_file_is_initialized(tmp_path):
    path = tmp_path / "delivery_log.db"
    path.touch()

    log = SqliteDeliveryLog(path)

    assert log.find_confirmed_delivery(FRIDAY) is False


def test_deleted_file_is_recreated_empty(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = SqliteDeliveryLog(path)
    log.record_confirmed_delivery(FRIDAY, (FINGERPRINT_A,))
    path.unlink()

    recreated = SqliteDeliveryLog(path)

    assert recreated.find_confirmed_delivery(FRIDAY) is False
    assert recreated.find_delivered_fingerprints() == frozenset()


def test_corrupt_file_fails_without_data(tmp_path):
    path = tmp_path / "delivery_log.db"
    content = b"esto no es una base de datos sqlite " * 200
    path.write_bytes(content)

    with pytest.raises(DeliveryLogError) as error:
        SqliteDeliveryLog(path)

    assert path.read_bytes() == content
    assert str(path) not in str(error.value)
    assert error.value.__suppress_context__ is True


def test_log_stores_only_friday_and_fingerprints(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = SqliteDeliveryLog(path)

    log.record_confirmed_delivery(FRIDAY, (FINGERPRINT_A, FINGERPRINT_B))

    tables = {
        row[0]
        for row in read_rows(path, "SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert tables == {"weekly_deliveries", "delivered_activities"}
    columns = {
        table: [row[1] for row in read_rows(path, f"PRAGMA table_info({table})")]
        for table in tables
    }
    assert columns == {
        "weekly_deliveries": ["friday"],
        "delivered_activities": ["friday", "fingerprint"],
    }
    assert read_rows(path, "SELECT friday FROM weekly_deliveries") == [
        (FRIDAY.isoformat(),)
    ]
    assert sorted(
        read_rows(path, "SELECT friday, fingerprint FROM delivered_activities")
    ) == [
        (FRIDAY.isoformat(), FINGERPRINT_A),
        (FRIDAY.isoformat(), FINGERPRINT_B),
    ]


def test_confirmation_survives_new_process(tmp_path):
    path = tmp_path / "delivery_log.db"
    SqliteDeliveryLog(path).record_confirmed_delivery(FRIDAY, (FINGERPRINT_A,))

    reopened = SqliteDeliveryLog(path)

    assert reopened.find_confirmed_delivery(FRIDAY) is True
    assert reopened.find_confirmed_delivery(PREVIOUS_FRIDAY) is False
    assert reopened.find_delivered_fingerprints() == frozenset({FINGERPRINT_A})


def test_confirmed_delivery_without_fingerprints_is_recorded(tmp_path):
    log = SqliteDeliveryLog(tmp_path / "delivery_log.db")

    log.record_confirmed_delivery(FRIDAY, ())

    assert log.find_confirmed_delivery(FRIDAY) is True
    assert log.find_delivered_fingerprints() == frozenset()


def test_concurrent_record_keeps_one_row(tmp_path):
    path = tmp_path / "delivery_log.db"
    first = SqliteDeliveryLog(path)
    second = SqliteDeliveryLog(path)

    first.record_confirmed_delivery(FRIDAY, (FINGERPRINT_A,))
    second.record_confirmed_delivery(FRIDAY, (FINGERPRINT_A,))

    assert read_rows(path, "SELECT COUNT(*) FROM weekly_deliveries") == [(1,)]
    assert read_rows(path, "SELECT COUNT(*) FROM delivered_activities") == [(1,)]


def test_purge_removes_only_expired(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = SqliteDeliveryLog(path)
    log.record_confirmed_delivery(PREVIOUS_FRIDAY, (FINGERPRINT_A,))
    log.record_confirmed_delivery(FRIDAY, (FINGERPRINT_B,))

    log.purge_expired_deliveries(FRIDAY)

    assert log.find_confirmed_delivery(PREVIOUS_FRIDAY) is False
    assert log.find_confirmed_delivery(FRIDAY) is True
    assert log.find_delivered_fingerprints() == frozenset({FINGERPRINT_B})
    assert read_rows(path, "SELECT fingerprint FROM delivered_activities") == [
        (FINGERPRINT_B,)
    ]


def test_purge_is_physical_delete(tmp_path):
    path = tmp_path / "delivery_log.db"
    log = SqliteDeliveryLog(path)
    expired = tuple(f"{index:02d}" + "e" * 62 for index in range(40))
    log.record_confirmed_delivery(PREVIOUS_FRIDAY, expired)
    log.record_confirmed_delivery(FRIDAY, (FINGERPRINT_B,))
    assert expired[0].encode() in path.read_bytes()

    log.purge_expired_deliveries(FRIDAY)

    raw = path.read_bytes()
    assert not any(fingerprint.encode() in raw for fingerprint in expired)
    assert PREVIOUS_FRIDAY.isoformat().encode() not in raw
    assert FINGERPRINT_B.encode() in raw

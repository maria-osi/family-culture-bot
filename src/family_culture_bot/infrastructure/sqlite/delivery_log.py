import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

_FILE_MODE = 0o600
_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS weekly_deliveries (friday TEXT PRIMARY KEY)",
    (
        "CREATE TABLE IF NOT EXISTS delivered_activities ("
        " friday TEXT NOT NULL REFERENCES weekly_deliveries(friday)"
        " ON DELETE CASCADE,"
        " fingerprint TEXT NOT NULL,"
        " PRIMARY KEY (friday, fingerprint))"
    ),
)


class DeliveryLogError(RuntimeError):
    def __init__(self, *, cause: BaseException | None = None) -> None:
        super().__init__("No se pudo usar el registro de envíos.")
        self.cause = cause


class SqliteDeliveryLog:
    def __init__(self, path: Path) -> None:
        self._path = path
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            os.close(os.open(self._path, os.O_RDWR | os.O_CREAT, _FILE_MODE))
            with self._transaction() as connection:
                for statement in _SCHEMA:
                    connection.execute(statement)
        except (OSError, sqlite3.Error) as error:
            raise DeliveryLogError(cause=error) from None

    def find_confirmed_delivery(self, friday: date) -> bool:
        with self._guarded() as connection:
            row = connection.execute(
                "SELECT 1 FROM weekly_deliveries WHERE friday = ?",
                (friday.isoformat(),),
            ).fetchone()
        return row is not None

    def find_delivered_fingerprints(self) -> frozenset[str]:
        with self._guarded() as connection:
            rows = connection.execute(
                "SELECT fingerprint FROM delivered_activities"
            ).fetchall()
        return frozenset(row[0] for row in rows)

    def record_confirmed_delivery(
        self, friday: date, fingerprints: tuple[str, ...]
    ) -> None:
        day = friday.isoformat()
        with self._guarded() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO weekly_deliveries (friday) VALUES (?)", (day,)
            )
            connection.executemany(
                "INSERT OR IGNORE INTO delivered_activities (friday, fingerprint)"
                " VALUES (?, ?)",
                [(day, fingerprint) for fingerprint in fingerprints],
            )

    def purge_expired_deliveries(self, before: date) -> None:
        with self._guarded() as connection:
            connection.execute(
                "DELETE FROM weekly_deliveries WHERE friday < ?",
                (before.isoformat(),),
            )

    def _guarded(self) -> "_GuardedTransaction":
        return _GuardedTransaction(self)

    def _transaction(self) -> "_Transaction":
        return _Transaction(self._path)


class _Transaction:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._connection: sqlite3.Connection | None = None

    def __enter__(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        self._connection = connection
        connection.execute("PRAGMA secure_delete = ON")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")
        return connection

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        connection = self._connection
        if connection is None:
            return
        with closing(connection):
            if exc_type is None:
                connection.execute("COMMIT")
            elif connection.in_transaction:
                connection.execute("ROLLBACK")


class _GuardedTransaction:
    def __init__(self, log: SqliteDeliveryLog) -> None:
        self._inner = log._transaction()

    def __enter__(self) -> sqlite3.Connection:
        try:
            return self._inner.__enter__()
        except sqlite3.Error as error:
            raise DeliveryLogError(cause=error) from None

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool:
        try:
            self._inner.__exit__(exc_type, exc, traceback)
        except sqlite3.Error as error:
            raise DeliveryLogError(cause=error) from None
        if isinstance(exc, sqlite3.Error):
            raise DeliveryLogError(cause=exc) from None
        return False

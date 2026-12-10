import json
import re
import shutil
import sqlite3
import stat
from datetime import UTC, date, datetime, time, timedelta
from http.client import RemoteDisconnected
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from family_culture_bot import __main__ as root
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchFilters,
    ActivitySearchResult,
    CulturalActivitySummary,
)
from family_culture_bot.application.find_family_profile import find_family_profile
from family_culture_bot.application.send_weekly_recommendations import (
    send_weekly_recommendations,
)
from family_culture_bot.infrastructure.profiles.yaml_profile_reader import (
    YamlProfileReader,
)
from family_culture_bot.infrastructure.sqlite.delivery_log import SqliteDeliveryLog
from family_culture_bot.infrastructure.telegram.telegram_message_sender import (
    TelegramMessageSender,
)
from family_culture_bot.presentation.schedule.weekly_schedule import (
    run_weekly_schedule,
)

AREA_MAP = Path(__file__).parent.parent / "config" / "areas.yml"
MADRID = ZoneInfo("Europe/Madrid")
TOKEN = "987654:SECRET-token-value"
CHAT_ID = 424242
FRIDAY = date(2026, 12, 11)
OK = json.dumps({"ok": True, "result": {}}).encode()

ACTIVITY = CulturalActivitySummary(
    title="Taller ficticio",
    venue="Centro cultural de ejemplo",
    area="Centro",
    start_date=FRIDAY,
    start_time=time(10),
    source="Ayuntamiento de Madrid",
    source_url="https://www.madrid.es/taller-ficticio",
)


class EmptySource:
    def find_cultural_activities(self) -> ActivitySearchResult:
        return ActivitySearchResult((), 0, agenda_was_empty=True)


class Source:
    def find_cultural_activities(self) -> ActivitySearchResult:
        return ActivitySearchResult((ACTIVITY,), 0)


class FakeResponse:
    def __init__(self, status: int, payload: bytes) -> None:
        self.status = status
        self._payload = payload

    def read(self, amt: int | None = None) -> bytes:
        return self._payload


class FakeTelegram:
    def __init__(self, *steps: object) -> None:
        self.steps = list(steps)
        self.requests: list[dict] = []

    def __call__(self) -> "FakeTelegram":
        return self

    def request(self, method, url, body, headers) -> None:
        self.requests.append({"method": method, "url": url, "body": json.loads(body)})
        step = self.steps[0] if len(self.steps) == 1 else self.steps.pop(0)
        if isinstance(step, BaseException):
            raise step
        self._step = step

    def getresponse(self) -> FakeResponse:
        return FakeResponse(*self._step)

    def close(self) -> None:
        pass


def idle_updates(answer_question, send_guide, **kwargs) -> None:
    """Sustituye la recepción de mensajes para que el test no abra la red."""
    while not kwargs["should_stop"]():
        kwargs["sleep"](0.005)


class Time:
    def __init__(self, start: datetime, end: datetime) -> None:
        self.now = start.astimezone(UTC)
        self.end = end.astimezone(UTC)

    def sleep(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)

    def stop(self) -> bool:
        return self.now >= self.end


def run_schedule(path: Path, telegram: FakeTelegram, start: datetime, end: datetime):
    moments = Time(start, end)
    log = SqliteDeliveryLog(path)
    sender = TelegramMessageSender(
        TOKEN, CHAT_ID, connection_factory=telegram, sleep=moments.sleep
    )
    run_weekly_schedule(
        lambda friday: send_weekly_recommendations(Source(), sender, log, friday),
        send_time=time(9),
        clock=lambda: moments.now,
        sleep=moments.sleep,
        should_stop=moments.stop,
    )


def rows(path: Path, table: str) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(f"SELECT * FROM {table}").fetchall()
    finally:
        connection.close()


START = datetime(2026, 12, 11, 15, tzinfo=MADRID)
END = datetime(2026, 12, 12, 12, tzinfo=MADRID)


def test_late_start_sends_once_and_records_only_friday_and_fingerprints(
    tmp_path: Path,
) -> None:
    path = tmp_path / "data" / "log.db"
    telegram = FakeTelegram((200, OK))

    run_schedule(path, telegram, START, END)

    assert len(telegram.requests) == 1
    request = telegram.requests[0]
    assert request["url"] == f"/bot{TOKEN}/sendMessage"
    assert set(request["body"]) == {
        "chat_id",
        "text",
        "parse_mode",
        "disable_web_page_preview",
    }
    assert request["body"]["chat_id"] == CHAT_ID
    assert "Taller ficticio" in request["body"]["text"]
    assert [row[0] for row in rows(path, "weekly_deliveries")] == ["2026-12-11"]
    stored = rows(path, "delivered_activities")
    assert len(stored) == 1
    flat = json.dumps(stored)
    assert str(CHAT_ID) not in flat
    assert TOKEN not in flat
    assert "Taller" not in flat
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_special_characters_reach_telegram_escaped(tmp_path: Path) -> None:
    hostile = CulturalActivitySummary(
        title='Taller <b>"A&B"</b>',
        venue="Sala <i>x</i> & co",
        area="Centro",
        start_date=FRIDAY,
        start_time=None,
        source="Ayuntamiento de Madrid",
        source_url='https://www.madrid.es/a?x=1&y="2"',
    )

    class HostileSource:
        def find_cultural_activities(self) -> ActivitySearchResult:
            return ActivitySearchResult((hostile,), 0)

    path = tmp_path / "log.db"
    telegram = FakeTelegram((200, OK))
    moments = Time(START, END)
    log = SqliteDeliveryLog(path)
    sender = TelegramMessageSender(
        TOKEN, CHAT_ID, connection_factory=telegram, sleep=moments.sleep
    )
    run_weekly_schedule(
        lambda friday: send_weekly_recommendations(
            HostileSource(), sender, log, friday
        ),
        send_time=time(9),
        clock=lambda: moments.now,
        sleep=moments.sleep,
        should_stop=moments.stop,
    )

    body = telegram.requests[0]["body"]
    text = body["text"]
    assert len(telegram.requests) == 1
    assert body["parse_mode"] == "HTML"
    assert body["disable_web_page_preview"] is True
    assert "&lt;b&gt;" in text and "&lt;i&gt;" in text and "&amp;" in text
    assert '<a href="https://www.madrid.es/a?x=1&amp;y=&quot;2&quot;">' in text
    assert text.count("<b>") == 3 and text.count("<a ") == 1
    assert "👶 sin detectar" in text
    assert "http" not in re.sub(r"<[^>]*>", "", text)
    assert [row[0] for row in rows(path, "weekly_deliveries")] == ["2026-12-11"]


def test_new_process_on_same_file_does_not_send_again(tmp_path: Path) -> None:
    path = tmp_path / "log.db"
    first = FakeTelegram((200, OK))
    run_schedule(path, first, START, END)

    second = FakeTelegram((200, OK))
    run_schedule(path, second, START + timedelta(hours=1), END)

    assert len(first.requests) == 1
    assert second.requests == []


def test_unconfirmed_delivery_is_retried_by_the_scheduler(tmp_path: Path) -> None:
    path = tmp_path / "log.db"
    telegram = FakeTelegram(
        RemoteDisconnected("fallo"),
        RemoteDisconnected("fallo"),
        RemoteDisconnected("fallo"),
        (200, OK),
    )

    run_schedule(path, telegram, START, END)

    assert len(telegram.requests) == 4
    assert [row[0] for row in rows(path, "weekly_deliveries")] == ["2026-12-11"]


def test_permanent_error_leaves_no_record_and_does_not_leak_token(
    tmp_path: Path, capsys
) -> None:
    path = tmp_path / "log.db"
    telegram = FakeTelegram((403, b'{"ok": false}'))

    run_schedule(path, telegram, START, START + timedelta(hours=1))

    assert rows(path, "weekly_deliveries") == []
    captured = capsys.readouterr()
    assert TOKEN not in captured.out + captured.err


def test_main_runs_the_real_wiring_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    path = tmp_path / "log.db"
    telegram = FakeTelegram((200, OK))
    moments = Time(START, END)

    def schedule(deliver, **kwargs) -> None:
        run_weekly_schedule(
            deliver,
            send_time=kwargs["send_time"],
            clock=lambda: moments.now,
            sleep=moments.sleep,
            should_stop=moments.stop,
        )

    def sender(token, chat_id, *, sleep):
        return TelegramMessageSender(
            token, chat_id, connection_factory=telegram, sleep=moments.sleep
        )

    monkeypatch.setattr(
        root,
        "find_family_profile",
        lambda reader: SimpleNamespace(
            home_area=None, nearby_areas=(), child_age_bands=()
        ),
    )
    monkeypatch.setattr(root, "MadridActivitySource", Source)
    monkeypatch.setattr(root, "madrid_libraries_source", EmptySource)
    monkeypatch.setattr(root, "TelegramMessageSender", sender)
    monkeypatch.setattr(root, "run_weekly_schedule", schedule)
    monkeypatch.setattr(root, "run_telegram_updates", idle_updates)

    code = root.main(
        {
            "TELEGRAM_BOT_TOKEN": TOKEN,
            "TELEGRAM_CHAT_ID": str(CHAT_ID),
            "DELIVERY_LOG_PATH": str(path),
        }
    )

    assert code == 0
    assert len(telegram.requests) == 1
    assert telegram.requests[0]["body"]["chat_id"] == CHAT_ID
    assert [row[0] for row in rows(path, "weekly_deliveries")] == ["2026-12-11"]
    captured = capsys.readouterr()
    assert TOKEN not in captured.out + captured.err


HOME_AREA = "Zona-Centinela-Alfa"
NEARBY_AREA = "Zona-Centinela-Beta"
OTHER_AREA = "Zona-Centinela-Gamma"
PRIVATE_PROFILE = f"""profiles:
  clave_ficticia:
    display_name: Titular ficticio
    city: Madrid
    home_area: {HOME_AREA}
    nearby_areas:
      - {NEARBY_AREA}
    child_ages:
      - "3-5"
    search_radius_km: 8
"""


class AreasSource:
    def find_cultural_activities(self) -> ActivitySearchResult:
        return ActivitySearchResult(
            tuple(
                CulturalActivitySummary(
                    title=title,
                    venue="Centro cultural de ejemplo",
                    area=area,
                    start_date=FRIDAY,
                    start_time=time(10),
                    source="Ayuntamiento de Madrid",
                    source_url=f"https://www.madrid.es/{title.lower()}",
                    min_age_years=3,
                )
                for title, area in (
                    ("Tercera", OTHER_AREA),
                    ("Segunda", NEARBY_AREA),
                    ("Primera", HOME_AREA),
                )
            ),
            0,
        )


def run_main_with_profile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, document: str
) -> tuple[int, FakeTelegram, Path]:
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "profiles.yml").write_text(document, encoding="utf-8")
    shutil.copyfile(AREA_MAP, tmp_path / "config" / "areas.yml")
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "log.db"
    telegram = FakeTelegram((200, OK))
    moments = Time(START, END)

    def schedule(deliver, **kwargs) -> None:
        run_weekly_schedule(
            deliver,
            send_time=kwargs["send_time"],
            clock=lambda: moments.now,
            sleep=moments.sleep,
            should_stop=moments.stop,
        )

    def sender(token, chat_id, *, sleep):
        return TelegramMessageSender(
            token, chat_id, connection_factory=telegram, sleep=moments.sleep
        )

    monkeypatch.setattr(root, "MadridActivitySource", AreasSource)
    monkeypatch.setattr(root, "madrid_libraries_source", EmptySource)
    monkeypatch.setattr(root, "TelegramMessageSender", sender)
    monkeypatch.setattr(root, "run_weekly_schedule", schedule)
    monkeypatch.setattr(root, "run_telegram_updates", idle_updates)
    code = root.main(
        {
            "TELEGRAM_BOT_TOKEN": TOKEN,
            "TELEGRAM_CHAT_ID": str(CHAT_ID),
            "DELIVERY_LOG_PATH": str(path),
        }
    )
    return code, telegram, path


def test_profile_areas_never_leave_the_process(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("DEBUG")

    code, telegram, path = run_main_with_profile(monkeypatch, tmp_path, PRIVATE_PROFILE)

    assert code == 0
    assert len(telegram.requests) == 1
    outgoing = json.dumps(telegram.requests[0], ensure_ascii=False)
    text = telegram.requests[0]["body"]["text"]
    # La ordenación se aplica con títulos genéricos, sin nombres de zona.
    assert text.index("Primera") < text.index("Segunda") < text.index("Tercera")
    assert text.index("En tu zona") < text.index("Zonas cercanas")
    assert text.index("Zonas cercanas") < text.index("Más lejos")
    for marker in ("Centinela", "proximidad"):
        assert marker.lower() not in text.lower()
    assert [row[0] for row in rows(path, "weekly_deliveries")] == ["2026-12-11"]
    stored = rows(path, "delivered_activities")
    assert len(stored) == 3
    assert all(len(row) == 2 for row in stored)
    database = "".join(
        file.read_bytes().decode("utf-8", "replace")
        for file in tmp_path.rglob("*")
        if file.is_file() and file.name != "profiles.yml"
    )
    captured = capsys.readouterr()

    profile = find_family_profile(YamlProfileReader())
    representations = repr(
        (
            profile,
            ActivitySearchFilters(home_area=HOME_AREA, nearby_areas=(NEARBY_AREA,)),
        )
    )
    for area in (HOME_AREA, NEARBY_AREA):
        for surface in (
            outgoing,
            database,
            captured.out,
            captured.err,
            caplog.text,
            representations,
        ):
            assert area not in surface


def test_invalid_area_in_profile_fails_without_leaking_area(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("DEBUG")
    invalid = PRIVATE_PROFILE.replace(
        f"      - {NEARBY_AREA}", f"      - {NEARBY_AREA}\n      - 7"
    )

    code, telegram, path = run_main_with_profile(monkeypatch, tmp_path, invalid)

    captured = capsys.readouterr()
    assert code == 2
    assert telegram.requests == []
    assert not path.exists()
    for area in (HOME_AREA, NEARBY_AREA):
        assert area not in captured.out + captured.err + caplog.text

from datetime import date, datetime, time
from pathlib import Path
from types import SimpleNamespace

import pytest

from family_culture_bot import __main__ as root
from family_culture_bot.application.find_family_profile import (
    find_family_profile as real_find_family_profile,
)
from family_culture_bot.domain.errors import ErrorLabel, ErrorReason, domain_error
from family_culture_bot.infrastructure.sqlite.delivery_log import DeliveryLogError

TOKEN = "987654:SECRET-token-value"
CHAT = "424242"
FRIDAY = date(2026, 12, 11)


class Recorder:
    """Sustituye los adaptadores reales y anota cómo se construyen."""

    def __init__(self) -> None:
        self.built: list[str] = []
        self.sender_args: tuple | None = None
        self.log_path: Path | None = None
        self.schedule: dict | None = None
        self.sent_with: tuple | None = None
        self.areas: tuple | None = None
        self.age_bands: tuple | None = None

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        recorder = self

        class FakeSource:
            def __init__(self) -> None:
                recorder.built.append("source")

        class FakeLibrariesSource:
            def __init__(self) -> None:
                recorder.built.append("libraries")

        class FakeSender:
            def __init__(self, token, chat_id, *, sleep) -> None:
                recorder.built.append("sender")
                recorder.sender_args = (token, chat_id, sleep)

        class FakeLog:
            def __init__(self, path) -> None:
                recorder.built.append("log")
                recorder.log_path = path

        def fake_schedule(deliver, **kwargs) -> None:
            recorder.built.append("schedule")
            recorder.schedule = {"deliver": deliver, **kwargs}

        def fake_send(
            source,
            sender,
            log,
            friday,
            *,
            home_area=None,
            nearby_areas=(),
            child_age_bands=(),
        ) -> str:
            recorder.sent_with = (source, sender, log, friday)
            recorder.areas = (home_area, nearby_areas)
            recorder.age_bands = child_age_bands
            return "enviado"

        monkeypatch.setattr(
            root,
            "find_family_profile",
            lambda reader: SimpleNamespace(
                home_area=None, nearby_areas=(), child_age_bands=()
            ),
        )
        monkeypatch.setattr(root, "MadridActivitySource", FakeSource)
        monkeypatch.setattr(root, "madrid_libraries_source", FakeLibrariesSource)
        monkeypatch.setattr(root, "TelegramMessageSender", FakeSender)
        monkeypatch.setattr(root, "SqliteDeliveryLog", FakeLog)
        monkeypatch.setattr(root, "run_weekly_schedule", fake_schedule)
        monkeypatch.setattr(root, "send_weekly_recommendations", fake_send)


@pytest.fixture
def recorder(monkeypatch: pytest.MonkeyPatch) -> Recorder:
    recorder = Recorder()
    recorder.install(monkeypatch)
    return recorder


def complete(**extra: str) -> dict[str, str]:
    return {"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": CHAT, **extra}


def test_main_wiring(recorder: Recorder, tmp_path: Path) -> None:
    path = tmp_path / "log.db"

    code = root.main(complete(WEEKLY_SEND_TIME="08:15", DELIVERY_LOG_PATH=str(path)))

    assert code == 0
    assert recorder.built.count("schedule") == 1
    assert recorder.log_path == path
    token, chat_id, _ = recorder.sender_args
    assert (token, chat_id) == (TOKEN, int(CHAT))
    schedule = recorder.schedule
    assert schedule["send_time"] == time(8, 15)
    assert schedule["should_stop"]() is False
    assert isinstance(schedule["clock"](), datetime)
    assert schedule["clock"]().tzinfo is not None
    assert callable(schedule["sleep"])

    schedule["deliver"](FRIDAY)

    source, sender, log, friday = recorder.sent_with
    assert type(source).__name__ == "CombinedActivitySource"
    assert [type(inner).__name__ for inner in source._sources] == [
        "FakeSource",
        "FakeLibrariesSource",
    ]
    assert type(sender).__name__ == "FakeSender"
    assert type(log).__name__ == "FakeLog"
    assert friday == FRIDAY
    assert recorder.areas == (None, ())


def test_main_uses_defaults_for_time_and_log_path(recorder: Recorder) -> None:
    assert root.main(complete()) == 0

    assert recorder.schedule["send_time"] == time(9, 0)
    assert recorder.log_path == Path("data/delivery_log.db")


def test_main_reads_os_environ_by_default(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", CHAT)

    assert root.main() == 0
    assert recorder.schedule is not None


def test_empty_environment_keeps_local_startup(
    recorder: Recorder, capsys: pytest.CaptureFixture[str]
) -> None:
    assert root.main({}) == 0

    captured = capsys.readouterr()
    assert captured.out.strip()
    assert captured.err == ""
    assert recorder.built == []


@pytest.mark.parametrize(
    ("environ", "variable"),
    [
        ({"TELEGRAM_BOT_TOKEN": TOKEN}, "TELEGRAM_CHAT_ID"),
        ({"TELEGRAM_CHAT_ID": CHAT}, "TELEGRAM_BOT_TOKEN"),
        ({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "  "}, "TELEGRAM_CHAT_ID"),
        ({"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": CHAT}, "TELEGRAM_BOT_TOKEN"),
    ],
)
def test_partial_configuration_names_variable(
    recorder: Recorder, capsys, environ, variable
) -> None:
    assert root.main(environ) == 2

    captured = capsys.readouterr()
    assert variable in captured.err
    assert TOKEN not in captured.err + captured.out
    assert CHAT not in captured.err + captured.out
    assert recorder.built == []


@pytest.mark.parametrize(
    "chat", ["-1001234567", "-42", "0", "abc", "12.5", "4 2", "١٢٣"]
)
def test_rejects_non_private_chat(recorder: Recorder, capsys, chat: str) -> None:
    code = root.main({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": chat})

    captured = capsys.readouterr()
    assert code == 2
    assert "TELEGRAM_CHAT_ID" in captured.err
    assert chat not in captured.err
    assert TOKEN not in captured.err
    assert recorder.built == []


@pytest.mark.parametrize("value", ["9am", "24:00", "09:60", "9:00", "mañana"])
def test_incomplete_configuration_names_variable(
    recorder: Recorder, capsys, value: str
) -> None:
    code = root.main(complete(WEEKLY_SEND_TIME=value))

    captured = capsys.readouterr()
    assert code == 2
    assert "WEEKLY_SEND_TIME" in captured.err
    assert value not in captured.err
    assert TOKEN not in captured.err + captured.out
    assert recorder.built == []


def test_invalid_profile_exits_with_2(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    def broken(reader):
        raise domain_error(
            ErrorLabel.PROFILE,
            ErrorReason.MISSING,
            cause=FileNotFoundError("/ruta/con/Nombre-Privado"),
        )

    monkeypatch.setattr(root, "find_family_profile", broken)

    assert root.main(complete()) == 2

    captured = capsys.readouterr()
    assert captured.err.strip()
    assert TOKEN not in captured.err
    assert "Nombre-Privado" not in captured.err
    assert recorder.built == []


def test_delivery_log_failure_exits_with_1(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    def broken(path):
        raise DeliveryLogError(cause=OSError(f"fallo en {path}"))

    monkeypatch.setattr(root, "SqliteDeliveryLog", broken)

    assert root.main(complete(DELIVERY_LOG_PATH="/tmp/secreto.db")) == 1

    captured = capsys.readouterr()
    assert captured.err.strip()
    assert "secreto.db" not in captured.err
    assert TOKEN not in captured.err
    assert "schedule" not in recorder.built


def test_delivery_log_failure_while_running_exits_with_1(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    def failing_schedule(deliver, **kwargs):
        raise DeliveryLogError()

    monkeypatch.setattr(root, "run_weekly_schedule", failing_schedule)

    assert root.main(complete()) == 1
    assert TOKEN not in capsys.readouterr().err


def test_keyboard_interrupt_exits_with_0(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(deliver, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(root, "run_weekly_schedule", interrupted)

    assert root.main(complete()) == 0


EXAMPLE_PROFILE = Path(__file__).parent.parent / "config" / "profiles.example.yml"
AREA = "Valdebebas"
BAND = "3-5"
PRIVATE_PROFILE = f"""profiles:
  clave_ficticia:
    display_name: Titular ficticio
    city: Madrid
    home_area: {AREA}
    nearby_areas:
      - {AREA}
    child_ages:
      - "{BAND}"
    search_radius_km: 8
"""


def use_real_profile_reader(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, document: str
) -> None:
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "profiles.yml").write_text(document, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(root, "find_family_profile", real_find_family_profile)


def test_main_starts_with_the_documented_profile_structure(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    use_real_profile_reader(
        monkeypatch, tmp_path, EXAMPLE_PROFILE.read_text(encoding="utf-8")
    )

    code = root.main(complete())

    assert code == 0
    assert capsys.readouterr().err == ""
    assert recorder.built.count("schedule") == 1


def test_main_does_not_emit_profile_area_or_ages(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    use_real_profile_reader(monkeypatch, tmp_path, PRIVATE_PROFILE)
    caplog.set_level("DEBUG")

    code = root.main(complete(DELIVERY_LOG_PATH=str(tmp_path / "log.db")))
    assert recorder.schedule is not None
    recorder.schedule["deliver"](FRIDAY)

    captured = capsys.readouterr()
    received = repr(
        (
            recorder.built,
            recorder.sender_args,
            recorder.log_path,
            recorder.sent_with,
            {k: v for k, v in recorder.schedule.items() if k != "deliver"},
        )
    )
    written = "".join(
        path.read_bytes().decode("utf-8", "replace")
        for path in tmp_path.rglob("*")
        if path.is_file() and path.name != "profiles.yml"
    )
    assert code == 0
    for private in (AREA, BAND):
        assert private not in captured.out
        assert private not in captured.err
        assert private not in caplog.text
        assert private not in received
        assert private not in written


def test_main_passes_profile_child_age_bands_to_the_weekly_send(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_real_profile_reader(monkeypatch, tmp_path, PRIVATE_PROFILE)

    code = root.main(complete(DELIVERY_LOG_PATH=str(tmp_path / "log.db")))
    assert recorder.schedule is not None
    recorder.schedule["deliver"](FRIDAY)

    assert code == 0
    assert recorder.age_bands == ((3, 5),)


def test_main_passes_profile_areas_to_the_weekly_send(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    use_real_profile_reader(monkeypatch, tmp_path, PRIVATE_PROFILE)

    code = root.main(complete(DELIVERY_LOG_PATH=str(tmp_path / "log.db")))
    recorder.schedule["deliver"](FRIDAY)

    assert code == 0
    assert recorder.areas == (AREA, (AREA,))

import threading
import time as clock_time
from datetime import date, datetime, time
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar
from zoneinfo import ZoneInfo

import pytest

from family_culture_bot import __main__ as root
from family_culture_bot.application.compose_chat_answer import ChatGuide
from family_culture_bot.application.find_family_profile import (
    find_family_profile as real_find_family_profile,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import ErrorLabel, ErrorReason, domain_error
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    DEFAULT_GROQ_MODEL,
    GroqQueryInterpreter,
)
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
)
from family_culture_bot.infrastructure.sqlite.delivery_log import DeliveryLogError
from family_culture_bot.presentation.telegram.telegram_updates import (
    TelegramTokenRejectedError,
)

TOKEN = "987654:SECRET-token-value"
CHAT = "424242"
FRIDAY = date(2026, 12, 11)
WAIT_SECONDS = 5.0
QUESTION = "¿Hay algo en Zona-Privada-Delta este jueves? pregunta-privada"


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
        self.updates: dict | None = None
        self.stop_at_schedule_start: bool | None = None
        self.updates_started = threading.Event()
        self.area_map_reads = 0
        self.sent_messages: list = []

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

            def send_message(self, message) -> None:
                recorder.sent_messages.append(message)

        class FakeLog:
            def __init__(self, path) -> None:
                recorder.built.append("log")
                recorder.log_path = path

        class FakeAreaMapReader:
            def find_area_map(self) -> AreaMap:
                recorder.area_map_reads += 1
                return AreaMap({"Hortaleza": ("Valdebebas",)})

        def fake_schedule(deliver, **kwargs) -> None:
            recorder.built.append("schedule")
            recorder.schedule = {"deliver": deliver, **kwargs}
            recorder.stop_at_schedule_start = kwargs["should_stop"]()
            # Termina cuando la recepción ya arrancó: así ambos hilos se ven.
            recorder.updates_started.wait(WAIT_SECONDS)

        def fake_updates(answer_question, send_guide, **kwargs) -> None:
            recorder.built.append("updates")
            recorder.updates = {
                "answer_question": answer_question,
                "send_guide": send_guide,
                **kwargs,
            }
            recorder.updates_started.set()
            block_until_stop(kwargs["should_stop"])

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
        monkeypatch.setattr(root, "YamlAreaMapReader", FakeAreaMapReader)
        monkeypatch.setattr(root, "run_weekly_schedule", fake_schedule)
        monkeypatch.setattr(root, "run_telegram_updates", fake_updates)
        monkeypatch.setattr(root, "send_weekly_recommendations", fake_send)


def block_until_stop(should_stop) -> None:
    deadline = clock_time.monotonic() + WAIT_SECONDS
    while not should_stop() and clock_time.monotonic() < deadline:
        clock_time.sleep(0.005)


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
    assert recorder.stop_at_schedule_start is False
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


class InterruptedMainWait(threading.Event):
    """Evento cuya espera lanza Ctrl+C en el hilo principal."""

    def wait(self, timeout: float | None = None) -> bool:
        if threading.current_thread() is threading.main_thread():
            raise KeyboardInterrupt
        return super().wait(timeout)


def test_keyboard_interrupt_stops_both_loops_and_exits_with_0(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    finished = threading.Event()
    stopped: list[bool] = []

    def waiting_schedule(deliver, **kwargs) -> None:
        recorder.schedule = kwargs
        block_until_stop(kwargs["should_stop"])
        stopped.append(kwargs["should_stop"]())
        finished.set()

    monkeypatch.setattr(root, "run_weekly_schedule", waiting_schedule)
    monkeypatch.setattr(
        root,
        "threading",
        SimpleNamespace(Event=InterruptedMainWait, Thread=threading.Thread),
    )

    assert root.main(complete()) == 0
    assert finished.wait(WAIT_SECONDS)
    assert stopped == [True]
    assert recorder.updates is not None
    block_until_stop(recorder.updates["should_stop"])
    assert recorder.updates["should_stop"]() is True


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


def capture_answers(
    monkeypatch: pytest.MonkeyPatch, outcome: object = None
) -> list[dict]:
    calls: list[dict] = []

    def fake_answer(question, **kwargs):
        calls.append({"question": question, **kwargs})
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    monkeypatch.setattr(root, "answer_activity_question", fake_answer)
    return calls


def test_main_runs_weekly_schedule_and_updates(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = capture_answers(monkeypatch)

    code = root.main(complete(DELIVERY_LOG_PATH="data/otro.db"))

    assert code == 0
    assert sorted(
        name for name in recorder.built if name in {"schedule", "updates"}
    ) == [
        "schedule",
        "updates",
    ]
    assert recorder.built.count("sender") == 1
    updates = recorder.updates
    assert updates["token"] == TOKEN
    assert updates["chat_id"] == int(CHAT)
    assert updates["monotonic"] is clock_time.monotonic
    assert updates["should_stop"]() is True
    assert recorder.stop_at_schedule_start is False

    recorder.schedule["deliver"](FRIDAY)
    source, sender, _log, friday = recorder.sent_with
    assert (type(sender).__name__, friday) == ("FakeSender", FRIDAY)
    assert recorder.areas == (None, ())

    updates["answer_question"](QUESTION)
    updates["send_guide"](ChatGuide.HELP)

    (call,) = calls
    assert call["question"] == QUESTION
    assert call["sender"] is sender
    assert call["source"] is source
    assert call["today"] == datetime.now(ZoneInfo("Europe/Madrid")).date()
    assert len(recorder.sent_messages) == 1
    assert recorder.sent_messages[0].plain_text.startswith("Cómo preguntar")


def test_both_loops_share_the_stop_signal(recorder: Recorder) -> None:
    assert root.main(complete()) == 0

    assert recorder.schedule["sleep"].__name__ == "wait"
    assert recorder.updates["sleep"].__name__ == "wait"
    assert recorder.updates["should_stop"]() is True
    assert recorder.schedule["should_stop"]() is True


class SpyEnvironment(dict):
    def __init__(self, *args) -> None:
        super().__init__(*args)
        self.reads: list[str] = []

    def get(self, key, default=None):
        self.reads.append(key)
        return super().get(key, default)

    def __getitem__(self, key):
        self.reads.append(key)
        return super().__getitem__(key)

    @property
    def groq_reads(self) -> list[str]:
        return [name for name in self.reads if "GROQ" in name]


GROQ_KEY = "gsk_FAKE-key-for-tests-only"


class FakeGroq:
    """Sustituye al intérprete de Groq y anota cómo se construye."""

    built: ClassVar[list[tuple]]

    def __init__(self, api_key, model, area_map) -> None:
        type(self).built.append((api_key, model, area_map))


@pytest.fixture
def fake_groq(monkeypatch: pytest.MonkeyPatch) -> type[FakeGroq]:
    class RecordedGroq(FakeGroq):
        built: ClassVar[list[tuple]] = []

    monkeypatch.setattr(root, "GroqQueryInterpreter", RecordedGroq)
    return RecordedGroq


def start_and_ask(recorder: Recorder, monkeypatch, environ) -> dict:
    calls = capture_answers(monkeypatch)
    assert root.main(environ) == 0
    recorder.updates["answer_question"](QUESTION)
    (call,) = calls
    return call


def test_without_groq_enabled_reads_no_other_groq_variable(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, fake_groq
) -> None:
    spy = SpyEnvironment(complete(GROQ_API_KEY=GROQ_KEY, GROQ_MODEL="modelo"))

    call = start_and_ask(recorder, monkeypatch, spy)

    assert isinstance(call["interpreter"], LocalQueryInterpreter)
    assert call["fallback_interpreter"] is None
    assert set(spy.groq_reads) == {"GROQ_ENABLED"}
    assert fake_groq.built == []
    assert recorder.area_map_reads == 1


def test_groq_enabled_without_key_uses_local_interpreter(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, fake_groq
) -> None:
    spy = SpyEnvironment(
        complete(GROQ_ENABLED="true", GROQ_API_KEY="  ", GROQ_MODEL="modelo")
    )

    call = start_and_ask(recorder, monkeypatch, spy)

    assert isinstance(call["interpreter"], LocalQueryInterpreter)
    assert call["fallback_interpreter"] is None
    assert set(spy.groq_reads) == {"GROQ_ENABLED", "GROQ_API_KEY"}
    assert fake_groq.built == []


def test_groq_enabled_with_key_wires_fallback_with_default_model(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, fake_groq
) -> None:
    environ = complete(GROQ_ENABLED=" TRUE ", GROQ_API_KEY=GROQ_KEY, GROQ_MODEL="")

    call = start_and_ask(recorder, monkeypatch, environ)

    assert isinstance(call["interpreter"], LocalQueryInterpreter)
    assert isinstance(call["fallback_interpreter"], fake_groq)
    ((api_key, model, area_map),) = fake_groq.built
    assert (api_key, model) == (GROQ_KEY, DEFAULT_GROQ_MODEL)
    assert model == "openai/gpt-oss-20b"
    assert area_map is call["interpreter"]._area_map


def test_groq_model_and_key_are_trimmed_and_model_is_configurable(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, fake_groq
) -> None:
    environ = complete(
        GROQ_ENABLED="true", GROQ_API_KEY=f" {GROQ_KEY} ", GROQ_MODEL=" modelo-x "
    )

    start_and_ask(recorder, monkeypatch, environ)

    ((api_key, model, _),) = fake_groq.built
    assert (api_key, model) == (GROQ_KEY, "modelo-x")


def test_real_groq_interpreter_is_built_when_enabled(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    environ = complete(GROQ_ENABLED="true", GROQ_API_KEY=GROQ_KEY)

    call = start_and_ask(recorder, monkeypatch, environ)

    assert isinstance(call["fallback_interpreter"], GroqQueryInterpreter)


@pytest.mark.parametrize("value", ["1", "yes", "on", "false", "truee", "", "  "])
def test_other_groq_enabled_values_keep_local_interpreter(
    recorder: Recorder, monkeypatch: pytest.MonkeyPatch, fake_groq, value: str
) -> None:
    spy = SpyEnvironment(
        complete(GROQ_ENABLED=value, GROQ_API_KEY=GROQ_KEY, GROQ_MODEL="modelo")
    )

    call = start_and_ask(recorder, monkeypatch, spy)

    assert call["fallback_interpreter"] is None
    assert set(spy.groq_reads) == {"GROQ_ENABLED"}
    assert fake_groq.built == []


def test_local_startup_reads_no_groq_variable(recorder: Recorder) -> None:
    spy = SpyEnvironment(
        {"GROQ_ENABLED": "true", "GROQ_API_KEY": GROQ_KEY, "GROQ_MODEL": "modelo"}
    )

    assert root.main(spy) == 0

    assert spy.groq_reads == []
    assert recorder.built == []


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        (ErrorReason.MISSING, "No se encontró"),
        (ErrorReason.UNREADABLE, "No se pudo leer"),
        (ErrorReason.INVALID_YAML, "no es válido"),
        (ErrorReason.INVALID_SHAPE, "estructura"),
    ],
)
def test_invalid_area_map_exits_with_2(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reason: ErrorReason,
    expected: str,
) -> None:
    class BrokenReader:
        def find_area_map(self):
            raise domain_error(
                ErrorLabel.AREA_MAP,
                reason,
                cause=FileNotFoundError("/ruta/con/Nombre-Privado"),
            )

    monkeypatch.setattr(root, "YamlAreaMapReader", BrokenReader)

    assert root.main(complete()) == 2

    captured = capsys.readouterr()
    assert expected in captured.err
    assert "Nombre-Privado" not in captured.err
    assert TOKEN not in captured.err + captured.out
    assert recorder.built == []


@pytest.mark.parametrize(
    "document",
    [None, "districts: [sin cerrar", "- lista\n", "districts:\n  Centro: Sol\n"],
    ids=["missing", "invalid-yaml", "invalid-shape", "invalid-neighbourhoods"],
)
def test_real_area_map_reader_failure_exits_with_2(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    document: str | None,
) -> None:
    from family_culture_bot.infrastructure.profiles.yaml_area_map_reader import (
        YamlAreaMapReader,
    )

    (tmp_path / "config").mkdir()
    if document is not None:
        (tmp_path / "config" / "areas.yml").write_text(document, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(root, "YamlAreaMapReader", YamlAreaMapReader)

    assert root.main(complete()) == 2

    captured = capsys.readouterr()
    assert "zonas" in captured.err
    assert str(tmp_path) not in captured.err
    assert "sin cerrar" not in captured.err
    assert recorder.built == []


def test_rejected_token_exits_with_2(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def rejected(answer_question, send_guide, **kwargs) -> None:
        raise TelegramTokenRejectedError

    monkeypatch.setattr(root, "run_telegram_updates", rejected)
    monkeypatch.setattr(root, "run_weekly_schedule", blocking_schedule)

    assert root.main(complete()) == 2

    captured = capsys.readouterr()
    assert "TELEGRAM_BOT_TOKEN" in captured.err
    assert TOKEN not in captured.err + captured.out
    assert CHAT not in captured.err + captured.out


def blocking_schedule(deliver, **kwargs) -> None:
    block_until_stop(kwargs["should_stop"])


@pytest.mark.parametrize("failing", ["updates", "schedule"])
def test_unexpected_thread_failure_exits_with_1(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    failing: str,
) -> None:
    detail = f"detalle-privado {QUESTION} {TOKEN} {CHAT}"

    def broken(*args, **kwargs) -> None:
        raise RuntimeError(detail)

    def blocking_updates(*args, **kwargs) -> None:
        block_until_stop(kwargs["should_stop"])

    if failing == "updates":
        monkeypatch.setattr(root, "run_telegram_updates", broken)
        monkeypatch.setattr(root, "run_weekly_schedule", blocking_schedule)
    else:
        monkeypatch.setattr(root, "run_telegram_updates", blocking_updates)
        monkeypatch.setattr(root, "run_weekly_schedule", broken)

    assert root.main(complete()) == 1

    captured = capsys.readouterr()
    assert captured.err.strip()
    for private in ("detalle-privado", QUESTION, TOKEN, CHAT):
        assert private not in captured.err + captured.out


def test_main_does_not_emit_question_chat_or_token(
    recorder: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    capture_answers(monkeypatch, RuntimeError(f"{QUESTION} {TOKEN} {CHAT}"))
    caplog.set_level("DEBUG")

    def asking_updates(answer_question, send_guide, **kwargs) -> None:
        answer_question(QUESTION)

    monkeypatch.setattr(root, "run_telegram_updates", asking_updates)
    monkeypatch.setattr(root, "run_weekly_schedule", blocking_schedule)
    monkeypatch.chdir(tmp_path)

    code = root.main(complete(DELIVERY_LOG_PATH=str(tmp_path / "log.db")))

    captured = capsys.readouterr()
    written = "".join(
        path.read_bytes().decode("utf-8", "replace")
        for path in tmp_path.rglob("*")
        if path.is_file()
    )
    assert code == 1
    for private in ("pregunta-privada", "Zona-Privada-Delta", TOKEN, CHAT):
        assert private not in captured.out
        assert private not in captured.err
        assert private not in caplog.text
        assert private not in written

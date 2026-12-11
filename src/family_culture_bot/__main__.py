"""Punto de entrada de Family Culture Bot y raíz de composición."""

import os
import sys
import threading
import time
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from family_culture_bot.application.answer_activity_question import (
    answer_activity_question,
)
from family_culture_bot.application.combine_activity_sources import (
    CombinedActivitySource,
)
from family_culture_bot.application.find_family_profile import find_family_profile
from family_culture_bot.application.send_chat_guide import send_chat_guide
from family_culture_bot.application.send_weekly_recommendations import (
    send_weekly_recommendations,
)
from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    DEFAULT_GROQ_MODEL,
    GroqQueryInterpreter,
)
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
)
from family_culture_bot.infrastructure.profiles.yaml_area_map_reader import (
    YamlAreaMapReader,
)
from family_culture_bot.infrastructure.profiles.yaml_profile_reader import (
    YamlProfileReader,
)
from family_culture_bot.infrastructure.sources.madrid_activity_source import (
    MadridActivitySource,
    madrid_libraries_source,
)
from family_culture_bot.infrastructure.sqlite.delivery_log import (
    DeliveryLogError,
    SqliteDeliveryLog,
)
from family_culture_bot.infrastructure.telegram.telegram_message_sender import (
    TelegramMessageSender,
)
from family_culture_bot.presentation.schedule.weekly_schedule import (
    ScheduleConfigError,
    parse_send_time,
    run_weekly_schedule,
)
from family_culture_bot.presentation.telegram.telegram_updates import (
    TelegramTokenRejectedError,
    run_telegram_updates,
)

_TOKEN = "TELEGRAM_BOT_TOKEN"
_CHAT_ID = "TELEGRAM_CHAT_ID"
_SEND_TIME = "WEEKLY_SEND_TIME"
_LOG_PATH = "DELIVERY_LOG_PATH"
_GROQ_ENABLED = "GROQ_ENABLED"
_GROQ_API_KEY = "GROQ_API_KEY"
_GROQ_MODEL = "GROQ_MODEL"
_DEFAULT_SEND_TIME = "09:00"
_DEFAULT_LOG_PATH = "data/delivery_log.db"
_CONFIG_ERROR_EXIT = 2
_FAILURE_EXIT = 1
_MADRID = ZoneInfo("Europe/Madrid")
_UNEXPECTED_FAILURE = "El proceso se detiene por un fallo inesperado."
_TOKEN_REJECTED = f"Telegram ha rechazado el valor de {_TOKEN}."
_STOP_POLL_SECONDS = 1.0


def _fail(message: str, code: int) -> int:
    print(message, file=sys.stderr)
    return code


def _read_variable(environ: Mapping[str, str], name: str) -> str:
    return environ.get(name, "").strip()


def _build_fallback_interpreter(
    environ: Mapping[str, str], area_map: AreaMap
) -> GroqQueryInterpreter | None:
    if _read_variable(environ, _GROQ_ENABLED).lower() != "true":
        return None
    api_key = _read_variable(environ, _GROQ_API_KEY)
    if not api_key:
        return None
    model = _read_variable(environ, _GROQ_MODEL) or DEFAULT_GROQ_MODEL
    return GroqQueryInterpreter(api_key, model, area_map)


def _parse_chat_id(text: str) -> int | None:
    if not (text.isascii() and text.isdigit()):
        return None
    chat_id = int(text)
    return chat_id if chat_id > 0 else None


def main(environ: Mapping[str, str] | None = None) -> int:
    """Arranca el programador semanal o conserva el arranque local."""
    environ = os.environ if environ is None else environ
    token = _read_variable(environ, _TOKEN)
    raw_chat_id = _read_variable(environ, _CHAT_ID)
    if not token and not raw_chat_id:
        print("La base de Family Culture Bot está disponible.")
        return 0
    if not token:
        return _fail(f"Falta la variable de entorno {_TOKEN}.", _CONFIG_ERROR_EXIT)
    if not raw_chat_id:
        return _fail(f"Falta la variable de entorno {_CHAT_ID}.", _CONFIG_ERROR_EXIT)
    chat_id = _parse_chat_id(raw_chat_id)
    if chat_id is None:
        return _fail(
            f"La variable de entorno {_CHAT_ID} debe ser un entero positivo.",
            _CONFIG_ERROR_EXIT,
        )
    try:
        send_time = parse_send_time(
            _read_variable(environ, _SEND_TIME) or _DEFAULT_SEND_TIME
        )
    except ScheduleConfigError:
        return _fail(
            f"La variable de entorno {_SEND_TIME} debe tener el formato HH:MM.",
            _CONFIG_ERROR_EXIT,
        )
    log_path = Path(_read_variable(environ, _LOG_PATH) or _DEFAULT_LOG_PATH)

    try:
        profile = find_family_profile(YamlProfileReader())
    except DomainError as error:
        return _fail(str(error), _CONFIG_ERROR_EXIT)

    try:
        area_map = YamlAreaMapReader().find_area_map()
    except DomainError as error:
        return _fail(str(error), _CONFIG_ERROR_EXIT)

    failures: list[BaseException] = []
    stop = threading.Event()

    def run_guarded(work: Callable[[], None]) -> Callable[[], None]:
        def guarded() -> None:
            try:
                work()
            except BaseException as error:  # noqa: BLE001
                failures.append(error)
            finally:
                stop.set()

        return guarded

    def wait(seconds: float) -> None:
        stop.wait(seconds)

    try:
        log = SqliteDeliveryLog(log_path)
        source = CombinedActivitySource(
            (MadridActivitySource(), madrid_libraries_source())
        )
        sender = TelegramMessageSender(token, chat_id, sleep=time.sleep)
        interpreter = LocalQueryInterpreter(area_map)
        fallback_interpreter = _build_fallback_interpreter(environ, area_map)
    except DeliveryLogError as error:
        return _fail(str(error), _FAILURE_EXIT)

    def run_schedule() -> None:
        run_weekly_schedule(
            lambda friday: send_weekly_recommendations(
                source,
                sender,
                log,
                friday,
                home_area=profile.home_area,
                nearby_areas=profile.nearby_areas,
                child_age_bands=profile.child_age_bands,
            ),
            send_time=send_time,
            clock=lambda: datetime.now().astimezone(),
            sleep=wait,
            should_stop=stop.is_set,
        )

    def run_updates() -> None:
        run_telegram_updates(
            lambda question: answer_activity_question(
                question,
                interpreter=interpreter,
                fallback_interpreter=fallback_interpreter,
                source=source,
                sender=sender,
                profile=profile,
                today=datetime.now(_MADRID).date(),
            ),
            lambda guide: send_chat_guide(guide, sender=sender),
            token=token,
            chat_id=chat_id,
            monotonic=time.monotonic,
            sleep=wait,
            should_stop=stop.is_set,
        )

    threads = [
        threading.Thread(target=run_guarded(run_schedule), daemon=True),
        threading.Thread(target=run_guarded(run_updates), daemon=True),
    ]
    for thread in threads:
        thread.start()
    try:
        while not stop.wait(_STOP_POLL_SECONDS):
            pass
    except KeyboardInterrupt:
        stop.set()
        return 0
    return _exit_code(failures)


def _exit_code(failures: list[BaseException]) -> int:
    if not failures:
        return 0
    error = failures[0]
    if isinstance(error, DeliveryLogError):
        return _fail(str(error), _FAILURE_EXIT)
    if isinstance(error, TelegramTokenRejectedError):
        return _fail(_TOKEN_REJECTED, _CONFIG_ERROR_EXIT)
    return _fail(_UNEXPECTED_FAILURE, _FAILURE_EXIT)


if __name__ == "__main__":
    raise SystemExit(main())

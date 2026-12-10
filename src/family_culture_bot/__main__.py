"""Punto de entrada de Family Culture Bot y raíz de composición."""

import os
import sys
import time
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path

from family_culture_bot.application.combine_activity_sources import (
    CombinedActivitySource,
)
from family_culture_bot.application.find_family_profile import find_family_profile
from family_culture_bot.application.send_weekly_recommendations import (
    send_weekly_recommendations,
)
from family_culture_bot.domain.errors import DomainError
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

_TOKEN = "TELEGRAM_BOT_TOKEN"
_CHAT_ID = "TELEGRAM_CHAT_ID"
_SEND_TIME = "WEEKLY_SEND_TIME"
_LOG_PATH = "DELIVERY_LOG_PATH"
_DEFAULT_SEND_TIME = "09:00"
_DEFAULT_LOG_PATH = "data/delivery_log.db"
_CONFIG_ERROR_EXIT = 2
_FAILURE_EXIT = 1


def _fail(message: str, code: int) -> int:
    print(message, file=sys.stderr)
    return code


def _read_variable(environ: Mapping[str, str], name: str) -> str:
    return environ.get(name, "").strip()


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
        log = SqliteDeliveryLog(log_path)
        source = CombinedActivitySource(
            (MadridActivitySource(), madrid_libraries_source())
        )
        sender = TelegramMessageSender(token, chat_id, sleep=time.sleep)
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
            sleep=time.sleep,
            should_stop=lambda: False,
        )
    except DeliveryLogError as error:
        return _fail(str(error), _FAILURE_EXIT)
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

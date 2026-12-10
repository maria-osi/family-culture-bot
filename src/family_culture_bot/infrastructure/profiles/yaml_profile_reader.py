import math
import re
from collections.abc import Callable
from pathlib import Path

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

from family_culture_bot.application.find_family_profile import FamilyProfileSummary
from family_culture_bot.domain.errors import ErrorLabel, ErrorReason, domain_error
from family_culture_bot.domain.models import FamilyProfile


class _UniqueKeySafeLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict:
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ConstructorError(problem="El YAML contiene claves duplicadas.")
        return mapping


def _invalid_shape() -> Exception:
    return domain_error(ErrorLabel.PROFILE, ErrorReason.INVALID_SHAPE)


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _is_positive_number(value: object) -> bool:
    return _is_number(value) and value > 0


def _is_non_negative_number(value: object) -> bool:
    return _is_number(value) and value >= 0


def _is_positive_integer(value: object) -> bool:
    return type(value) is int and value > 0


def _is_boolean(value: object) -> bool:
    return type(value) is bool


def _is_age_band(value: object) -> bool:
    if type(value) is int:
        return value >= 0
    if not isinstance(value, str):
        return False
    if re.fullmatch(r"[0-9]+-[0-9]+", value) is None:
        return False
    lower, upper = value.split("-")
    return int(lower) <= int(upper)


def _to_age_band(value: int | str) -> tuple[int, int]:
    if type(value) is int:
        return (value, value)
    lower, upper = value.split("-")
    return (int(lower), int(upper))


def _list_of(item_is_valid: Callable[[object], bool]) -> Callable[[object], bool]:
    def is_valid(value: object) -> bool:
        return isinstance(value, list) and all(item_is_valid(item) for item in value)

    return is_valid


# Único esquema de claves admitidas: coincide con config/profiles.example.yml.
# Cada clave lleva un validador de forma o un submapa con su propio esquema.
_Schema = dict[str, "Callable[[object], bool] | _Schema"]

_PROFILE_SCHEMA: _Schema = {
    "display_name": _is_text,
    "locale": _is_text,
    "city": _is_text,
    "home_area": _is_text,
    "nearby_areas": _list_of(_is_text),
    "child_ages": _list_of(_is_age_band),
    "search_radius_km": _is_positive_number,
    "lookahead_days": _is_positive_integer,
    "budget": {
        "prefer_free": _is_boolean,
        "max_price_eur": _is_non_negative_number,
    },
    "interests": _list_of(_is_text),
    "delivery": {
        "weekly_digest_day": _is_text,
        "urgent_registration_alerts": _is_boolean,
    },
    "filters": {
        "require_reliable_age_match": _is_boolean,
        "require_future_date": _is_boolean,
        "require_location": _is_boolean,
        "require_official_or_verifiable_link": _is_boolean,
        "exclude_seen_events": _is_boolean,
        "include_commercial_fallback": _is_boolean,
    },
}


def _conforms(value: object, schema: _Schema) -> bool:
    if not isinstance(value, dict) or not set(value) <= set(schema):
        return False
    for key, item in value.items():
        rule = schema[key]
        if isinstance(rule, dict):
            if not _conforms(item, rule):
                return False
        elif not rule(item):
            return False
    return True


def _single_profile(configuration: object) -> dict:
    if not isinstance(configuration, dict) or set(configuration) != {"profiles"}:
        raise _invalid_shape()
    profiles = configuration["profiles"]
    if not isinstance(profiles, dict) or len(profiles) != 1:
        raise _invalid_shape()
    (name, profile), *_ = profiles.items()
    if not _is_text(name) or not isinstance(profile, dict):
        raise _invalid_shape()
    return profile


class YamlProfileReader:
    def __init__(self, path: Path = Path("config/profiles.yml")) -> None:
        self._path = path

    def find_family_profile(self) -> FamilyProfileSummary:
        try:
            document = self._path.read_text(encoding="utf-8")
        except FileNotFoundError as cause:
            raise domain_error(
                ErrorLabel.PROFILE, ErrorReason.MISSING, cause=cause
            ) from None
        except UnicodeDecodeError as cause:
            raise domain_error(
                ErrorLabel.PROFILE, ErrorReason.UNREADABLE, cause=cause
            ) from None

        try:
            profile_configuration = yaml.load(document, Loader=_UniqueKeySafeLoader)
        except (
            yaml.YAMLError,
            AttributeError,
            IndexError,
            KeyError,
            OverflowError,
            RecursionError,
            ValueError,
        ) as cause:
            raise domain_error(
                ErrorLabel.PROFILE, ErrorReason.INVALID_YAML, cause=cause
            ) from None

        profile = _single_profile(profile_configuration)
        if "display_name" not in profile:
            raise _invalid_shape()
        display_name = FamilyProfile(display_name=profile["display_name"]).display_name
        if not _conforms(profile, _PROFILE_SCHEMA):
            raise _invalid_shape()
        home_area = profile.get("home_area")
        return FamilyProfileSummary(
            display_name=display_name,
            home_area=home_area.strip() if home_area is not None else None,
            nearby_areas=tuple(
                area.strip() for area in profile.get("nearby_areas", [])
            ),
            child_age_bands=tuple(
                _to_age_band(band) for band in profile.get("child_ages", [])
            ),
        )

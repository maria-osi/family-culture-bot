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


def _only_value(mapping: object, key: str) -> object:
    if not isinstance(mapping, dict) or set(mapping) != {key}:
        raise domain_error(ErrorLabel.PROFILE, ErrorReason.INVALID_SHAPE)
    return mapping[key]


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

        profiles = _only_value(profile_configuration, "profiles")
        pilot = _only_value(profiles, "pilot")
        profile = FamilyProfile(display_name=_only_value(pilot, "display_name"))
        return FamilyProfileSummary(display_name=profile.display_name)

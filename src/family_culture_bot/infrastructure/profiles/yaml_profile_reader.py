from pathlib import Path

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

from family_culture_bot.domain.errors import domain_error


class _UniqueKeySafeLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict:
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ConstructorError(problem="El YAML contiene claves duplicadas.")
        return mapping


def _only_value(mapping: object, key: str) -> object:
    if not isinstance(mapping, dict) or set(mapping) != {key}:
        raise domain_error("profile.invalid_shape")
    return mapping[key]


class YamlProfileReader:
    def __init__(self, path: Path = Path("config/profiles.yml")) -> None:
        self._path = path

    def find_family_profile_name(self) -> object:
        try:
            document = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise domain_error("profile.missing") from None
        except (OSError, UnicodeError):
            raise domain_error("profile.unreadable") from None

        try:
            profile_configuration = yaml.load(document, Loader=_UniqueKeySafeLoader)
        except (yaml.YAMLError, ValueError, RecursionError):
            raise domain_error("profile.invalid_yaml") from None

        profiles = _only_value(profile_configuration, "profiles")
        pilot = _only_value(profiles, "pilot")
        return _only_value(pilot, "display_name")

from pathlib import Path

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import ErrorLabel, ErrorReason, domain_error


class _UniqueKeySafeLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict:
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ConstructorError(problem="El YAML contiene claves duplicadas.")
        return mapping


def _invalid_shape() -> Exception:
    return domain_error(ErrorLabel.AREA_MAP, ErrorReason.INVALID_SHAPE)


def _districts(configuration: object) -> dict[str, tuple[str, ...]]:
    if not isinstance(configuration, dict) or set(configuration) != {"districts"}:
        raise _invalid_shape()
    districts = configuration["districts"]
    if not isinstance(districts, dict):
        raise _invalid_shape()
    result: dict[str, tuple[str, ...]] = {}
    for district, neighborhoods in districts.items():
        if not isinstance(district, str) or not isinstance(neighborhoods, list):
            raise _invalid_shape()
        if not all(isinstance(name, str) for name in neighborhoods):
            raise _invalid_shape()
        result[district] = tuple(neighborhoods)
    return result


class YamlAreaMapReader:
    def __init__(self, path: Path = Path("config/areas.yml")) -> None:
        self._path = path

    def find_area_map(self) -> AreaMap:
        try:
            document = self._path.read_text(encoding="utf-8")
        except FileNotFoundError as cause:
            raise domain_error(
                ErrorLabel.AREA_MAP, ErrorReason.MISSING, cause=cause
            ) from None
        except UnicodeDecodeError as cause:
            raise domain_error(
                ErrorLabel.AREA_MAP, ErrorReason.UNREADABLE, cause=cause
            ) from None

        try:
            configuration = yaml.load(document, Loader=_UniqueKeySafeLoader)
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
                ErrorLabel.AREA_MAP, ErrorReason.INVALID_YAML, cause=cause
            ) from None

        return AreaMap(_districts(configuration))

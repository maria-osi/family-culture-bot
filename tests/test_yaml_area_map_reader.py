from pathlib import Path
from traceback import format_exception

import pytest

from family_culture_bot.domain.activity_question import AreaMap
from family_culture_bot.domain.errors import DomainError, ErrorKind
from family_culture_bot.infrastructure.profiles.yaml_area_map_reader import (
    YamlAreaMapReader,
)

SHIPPED_MAP = Path(__file__).parent.parent / "config" / "areas.yml"
SECRET_VALUE = "valor-secreto-ficticio"


def write_map(tmp_path: Path, document: bytes) -> Path:
    path = tmp_path / "areas.yml"
    path.write_bytes(document)
    return path


def test_reads_districts_and_neighbourhoods(tmp_path: Path) -> None:
    path = write_map(
        tmp_path,
        "districts:\n  Chamberí: []\n  Hortaleza:\n    - Valdebebas\n".encode(),
    )

    area_map = YamlAreaMapReader(path).find_area_map()

    assert isinstance(area_map, AreaMap)
    assert area_map.find_area_districts("valdebebas") == frozenset({"Hortaleza"})
    assert area_map.find_area_districts("hortaleza") == frozenset({"Hortaleza"})
    assert area_map.find_area_districts("chamberi") == frozenset({"Chamberí"})


def test_shipped_map_starts_with_valdebebas_in_hortaleza() -> None:
    area_map = YamlAreaMapReader(SHIPPED_MAP).find_area_map()

    assert area_map.find_area_districts("valdebebas") == frozenset({"Hortaleza"})
    assert area_map.find_area_districts("centro") == frozenset({"Centro"})


def test_default_path_is_the_versioned_map(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(SHIPPED_MAP.parent.parent)

    area_map = YamlAreaMapReader().find_area_map()

    assert area_map.find_area_districts("valdebebas") == frozenset({"Hortaleza"})


@pytest.mark.parametrize(
    ("document", "code", "kind"),
    [
        pytest.param(None, "area_map.missing", ErrorKind.NOT_FOUND, id="missing"),
        pytest.param(
            b"\xff\xfe\x00", "area_map.unreadable", ErrorKind.VALIDATION, id="encoding"
        ),
        pytest.param(
            f"districts: [{SECRET_VALUE}".encode(),
            "area_map.invalid_yaml",
            ErrorKind.VALIDATION,
            id="syntax",
        ),
        pytest.param(
            f"districts:\n  A: []\n  A: [{SECRET_VALUE}]\n".encode(),
            "area_map.invalid_yaml",
            ErrorKind.VALIDATION,
            id="duplicate-key",
        ),
        pytest.param(
            b"- uno\n- dos\n", "area_map.invalid_shape", ErrorKind.VALIDATION, id="list"
        ),
        pytest.param(
            b"districts: {}\nextra: 1\n",
            "area_map.invalid_shape",
            ErrorKind.VALIDATION,
            id="extra-key",
        ),
        pytest.param(
            b"zones:\n  A: []\n",
            "area_map.invalid_shape",
            ErrorKind.VALIDATION,
            id="other-key",
        ),
        pytest.param(
            b"districts: [Centro]\n",
            "area_map.invalid_shape",
            ErrorKind.VALIDATION,
            id="districts-not-mapping",
        ),
        pytest.param(
            b"districts:\n  Centro: Sol\n",
            "area_map.invalid_shape",
            ErrorKind.VALIDATION,
            id="neighbourhoods-not-list",
        ),
        pytest.param(
            b"districts:\n  Centro:\n    - 7\n",
            "area_map.invalid_shape",
            ErrorKind.VALIDATION,
            id="neighbourhood-not-text",
        ),
        pytest.param(
            b"districts:\n  7: []\n",
            "area_map.invalid_shape",
            ErrorKind.VALIDATION,
            id="district-not-text",
        ),
        pytest.param(
            b'districts:\n  "  ": []\n',
            "area_map.invalid_shape",
            ErrorKind.VALIDATION,
            id="blank-district",
        ),
    ],
)
def test_invalid_area_map_raises_catalog_error(
    tmp_path: Path, document: bytes | None, code: str, kind: ErrorKind
) -> None:
    path = tmp_path / "areas.yml" if document is None else write_map(tmp_path, document)

    with pytest.raises(DomainError) as raised:
        YamlAreaMapReader(path).find_area_map()

    error = raised.value
    rendered = "".join(format_exception(error))
    assert (error.code, error.kind) == (code, kind)
    assert SECRET_VALUE not in str(error)
    assert str(path) not in str(error)
    assert SECRET_VALUE not in rendered
    assert str(path) not in rendered


def test_other_os_errors_propagate(tmp_path: Path) -> None:
    directory = tmp_path / "areas.yml"
    directory.mkdir()

    with pytest.raises(OSError):
        YamlAreaMapReader(directory).find_area_map()

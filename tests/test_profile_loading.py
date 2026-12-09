from pathlib import Path
from traceback import format_exception

import pytest

from family_culture_bot.application.find_family_profile import find_family_profile
from family_culture_bot.domain.errors import DomainError
from family_culture_bot.infrastructure.profiles.yaml_profile_reader import (
    YamlProfileReader,
)


def test_find_family_profile(tmp_path: Path) -> None:
    path = tmp_path / "profiles.yml"
    path.write_text(
        'profiles:\n  pilot:\n    display_name: "  Titular de ejemplo  "\n',
        encoding="utf-8",
    )

    profile = find_family_profile(YamlProfileReader(path))

    assert profile.display_name == "Titular de ejemplo"


@pytest.mark.parametrize(
    ("document", "code"),
    [
        (None, "missing"),
        (b"\xff", "unreadable"),
        (b"", "invalid_shape"),
        (b"profiles: [contenido-ficticio", "invalid_yaml"),
        (b"profiles: !etiqueta-ficticia contenido-ficticio", "invalid_yaml"),
        (b"profiles: [contenido-ficticio]", "invalid_shape"),
        (b"profiles: {pilot: {}, other: {}}", "invalid_shape"),
        (b"profiles: {pilot: {display_name: ficticio, extra: 1}}", "invalid_shape"),
        (b"profiles: {pilot: {display_name: uno, display_name: dos}}", "invalid_yaml"),
        (b"profiles: {pilot: {display_name: ' '}}", "display_name.invalid"),
        (b"profiles: {pilot: {display_name: 42}}", "display_name.invalid"),
    ],
)
def test_rejects_invalid_profile(
    tmp_path: Path, document: bytes | None, code: str
) -> None:
    path = tmp_path / "profiles.yml"
    if document is not None:
        path.write_bytes(document)

    with pytest.raises(DomainError) as error:
        find_family_profile(YamlProfileReader(path))

    assert error.value.code == f"profile.{code}"
    assert "contenido-ficticio" not in "".join(format_exception(error.value))

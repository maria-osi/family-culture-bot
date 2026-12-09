from dataclasses import FrozenInstanceError
from pathlib import Path
from traceback import format_exception
from typing import get_type_hints

import pytest
import yaml

from family_culture_bot.application.find_family_profile import (
    FamilyProfileSummary,
    ProfileReader,
    find_family_profile,
)
from family_culture_bot.domain.errors import DomainError, ErrorKind
from family_culture_bot.infrastructure.profiles.yaml_profile_reader import (
    YamlProfileReader,
)


def test_yaml_reader_maps_to_an_immutable_summary(tmp_path: Path) -> None:
    path = tmp_path / "profiles.yml"
    path.write_text(
        'profiles:\n  pilot:\n    display_name: "  Titular de ejemplo  "\n',
        encoding="utf-8",
    )

    profile = YamlProfileReader(path).find_family_profile()

    assert profile == FamilyProfileSummary(display_name="Titular de ejemplo")
    assert profile.display_name not in repr(profile)
    with pytest.raises(FrozenInstanceError):
        profile.display_name = "Otro nombre ficticio"


def test_find_family_profile_returns_the_injected_reader_summary() -> None:
    summary = FamilyProfileSummary(display_name="Titular en memoria")

    class InMemoryProfileReader:
        def find_family_profile(self) -> FamilyProfileSummary:
            return summary

    port_hints = get_type_hints(ProfileReader.find_family_profile)
    assert port_hints["return"] is FamilyProfileSummary
    assert find_family_profile(InMemoryProfileReader()) is summary
    assert summary.display_name not in repr(summary)


@pytest.mark.parametrize(
    ("document", "code", "translated"),
    [
        (None, "missing", True),
        (b"\xff", "unreadable", True),
        (b"", "invalid_shape", False),
        (b"profiles: [contenido-ficticio", "invalid_yaml", True),
        (b"profiles: !etiqueta-ficticia contenido-ficticio", "invalid_yaml", True),
        (
            b"profiles: {pilot: {display_name: !!bool contenido-ficticio}}",
            "invalid_yaml",
            True,
        ),
        (b"profiles: {pilot: {display_name: !!int ''}}", "invalid_yaml", True),
        (b"profiles: {pilot: {display_name: !!float ''}}", "invalid_yaml", True),
        (
            b"profiles: {pilot: {display_name: !!timestamp contenido-ficticio}}",
            "invalid_yaml",
            True,
        ),
        (b"profiles: [contenido-ficticio]", "invalid_shape", False),
        (b"profiles: {pilot: {}, other: {}}", "invalid_shape", False),
        (
            b"profiles: {pilot: {display_name: ficticio, extra: 1}}",
            "invalid_shape",
            False,
        ),
        (
            b"profiles: {pilot: {display_name: uno, display_name: dos}}",
            "invalid_yaml",
            True,
        ),
        (b"profiles: {pilot: {display_name: ' '}}", "display_name.invalid", False),
        (b"profiles: {pilot: {display_name: 42}}", "display_name.invalid", False),
        (
            b"profiles: {pilot: {display_name: !!null contenido-ficticio}}",
            "display_name.invalid",
            False,
        ),
    ],
)
def test_rejects_invalid_profile(
    tmp_path: Path, document: bytes | None, code: str, translated: bool
) -> None:
    path = tmp_path / "ruta-privada-ficticia.yml"
    if document is not None:
        path.write_bytes(document)

    with pytest.raises(DomainError) as caught:
        find_family_profile(YamlProfileReader(path))

    error = caught.value
    assert error.code == f"profile.{code}"
    assert error.kind is (
        ErrorKind.NOT_FOUND if code == "missing" else ErrorKind.VALIDATION
    )
    public_details = (
        str(error),
        repr(error),
        repr(error.args),
        "".join(format_exception(error)),
    )
    for detail in public_details:
        assert path.name not in detail
        assert "contenido-ficticio" not in detail

    if translated:
        assert error.cause is not None
        assert error.cause is error.__context__ or error.cause is error.__cause__
        for detail in public_details:
            assert str(error.cause) not in detail
    else:
        assert error.cause is None


def test_reader_translates_parser_overflow_without_exposing_cause(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "profiles.yml"
    path.write_text("profiles: {pilot: {display_name: Ejemplo}}", encoding="utf-8")
    private_marker = "contenido-ficticio"
    failure = OverflowError(private_marker)

    def fail_load(*args: object, **kwargs: object) -> object:
        raise failure

    monkeypatch.setattr(yaml, "load", fail_load)
    with pytest.raises(DomainError) as caught:
        find_family_profile(YamlProfileReader(path))

    error = caught.value
    assert error.code == "profile.invalid_yaml"
    assert error.kind is ErrorKind.VALIDATION
    assert error.cause is failure
    for detail in (str(error), repr(error), repr(error.args), *format_exception(error)):
        assert private_marker not in detail


def test_reader_propagates_permission_error_intact(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    failure = PermissionError("Acceso denegado en la prueba")

    def deny_read(*args: object, **kwargs: object) -> str:
        raise failure

    monkeypatch.setattr(Path, "read_text", deny_read)
    with pytest.raises(PermissionError) as caught:
        find_family_profile(YamlProfileReader(tmp_path / "profiles.yml"))

    assert caught.value is failure

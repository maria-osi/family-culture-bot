from dataclasses import FrozenInstanceError, fields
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


AREA = "Valdebebas"
BAND = "3-5"
EXAMPLE_PROFILE = Path(__file__).parent.parent / "config" / "profiles.example.yml"


def profile_document(body: str, name: str = "perfil_ficticio") -> bytes:
    lines = "".join(f"    {line}\n" for line in body.splitlines())
    return f"profiles:\n  {name}:\n{lines}".encode()


def write_profile(tmp_path: Path, document: bytes) -> Path:
    path = tmp_path / "profiles.yml"
    path.write_bytes(document)
    return path


def test_reader_loads_the_documented_example_profile() -> None:
    profile = YamlProfileReader(EXAMPLE_PROFILE).find_family_profile()

    assert profile == FamilyProfileSummary(
        display_name="Familia de ejemplo",
        home_area="Centro",
        nearby_areas=("Retiro", "Arganzuela"),
        child_age_bands=((3, 5),),
    )
    assert "example_family_madrid" not in repr(profile)
    assert [field.name for field in fields(profile)] == [
        "display_name",
        "home_area",
        "nearby_areas",
        "child_age_bands",
    ]
    exposed = repr(profile)
    for private in ("Familia de ejemplo", "Centro", "Retiro", "Arganzuela", BAND):
        assert private not in exposed


def test_profile_summary_carries_home_and_nearby_areas(tmp_path: Path) -> None:
    path = write_profile(
        tmp_path,
        profile_document(
            "display_name: Titular ficticio\n"
            "home_area: '  Zona Uno  '\n"
            "nearby_areas:\n  - '  Zona Dos '\n  - Zona Tres"
        ),
    )

    profile = YamlProfileReader(path).find_family_profile()

    assert profile.home_area == "Zona Uno"
    assert profile.nearby_areas == ("Zona Dos", "Zona Tres")
    assert "Zona" not in repr(profile)


def test_profile_summary_without_areas_has_none_and_empty(tmp_path: Path) -> None:
    path = write_profile(tmp_path, profile_document("display_name: Titular ficticio"))

    profile = YamlProfileReader(path).find_family_profile()

    assert profile.home_area is None
    assert profile.nearby_areas == ()


def test_profile_summary_accepts_only_one_kind_of_area(tmp_path: Path) -> None:
    only_home = write_profile(
        tmp_path, profile_document("display_name: Titular\nhome_area: Zona Uno")
    )
    profile = YamlProfileReader(only_home).find_family_profile()
    assert (profile.home_area, profile.nearby_areas) == ("Zona Uno", ())

    only_nearby = write_profile(
        tmp_path,
        profile_document("display_name: Titular\nnearby_areas:\n  - Zona Dos"),
    )
    profile = YamlProfileReader(only_nearby).find_family_profile()
    assert (profile.home_area, profile.nearby_areas) == (None, ("Zona Dos",))


@pytest.mark.parametrize(
    "areas",
    [
        "home_area: 5",
        "home_area: ['Zona Uno']",
        "nearby_areas: Zona Dos",
        "nearby_areas:\n  - 7",
    ],
)
def test_invalid_area_types_are_rejected_with_a_fixed_message(
    tmp_path: Path, areas: str
) -> None:
    path = write_profile(
        tmp_path, profile_document(f"display_name: Titular ficticio\n{areas}")
    )

    with pytest.raises(DomainError) as raised:
        YamlProfileReader(path).find_family_profile()

    assert "Zona" not in str(raised.value)
    assert "Zona" not in repr(raised.value)


def test_reader_accepts_any_single_profile_name(tmp_path: Path) -> None:
    path = write_profile(
        tmp_path, profile_document("display_name: Titular ficticio", name="clave_x")
    )

    profile = YamlProfileReader(path).find_family_profile()

    assert profile == FamilyProfileSummary(display_name="Titular ficticio")
    assert "clave_x" not in repr(profile)


@pytest.mark.parametrize(
    "ages",
    [
        '["3-5"]',
        "[6]",
        '["3-5", 6, "0-0", "3-3"]',
        "[]",
        '["10-12", "0-17"]',
    ],
)
def test_reader_validates_child_age_bands(tmp_path: Path, ages: str) -> None:
    path = write_profile(
        tmp_path,
        profile_document(f"display_name: Titular ficticio\nchild_ages: {ages}"),
    )

    profile = YamlProfileReader(path).find_family_profile()

    assert profile.display_name == "Titular ficticio"


@pytest.mark.parametrize(
    ("ages", "bands"),
    [
        ('["3-5"]', ((3, 5),)),
        ("[6]", ((6, 6),)),
        ('["3-5", 7]', ((3, 5), (7, 7))),
        ("[]", ()),
    ],
)
def test_reader_returns_child_age_bands_as_numeric_ranges(
    tmp_path: Path, ages: str, bands: tuple[tuple[int, int], ...]
) -> None:
    path = write_profile(
        tmp_path,
        profile_document(f"display_name: Titular ficticio\nchild_ages: {ages}"),
    )

    profile = YamlProfileReader(path).find_family_profile()

    assert profile.child_age_bands == bands
    assert str(bands) not in repr(profile) or not bands


@pytest.mark.parametrize(
    "ages",
    [
        '["Lucía"]',
        '["2020-05-14"]',
        '["5-3"]',
        '["3 - 5"]',
        '[" 3-5"]',
        '["3-5 "]',
        '["3-5\\n"]',
        "[true]",
        "[false]",
        '["3-"]',
        '["-3-5"]',
        '["3-5-7"]',
        '["٣-٥"]',
        '["3-٥"]',
        "[-1]",
        "[3.5]",
        "[null]",
        '[["3-5"]]',
        '"3-5"',
        "null",
    ],
)
def test_reader_rejects_invalid_child_age_bands(tmp_path: Path, ages: str) -> None:
    path = write_profile(
        tmp_path,
        profile_document(f"display_name: Titular ficticio\nchild_ages: {ages}"),
    )

    with pytest.raises(DomainError) as caught:
        YamlProfileReader(path).find_family_profile()

    assert caught.value.code == "profile.invalid_shape"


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
        (b"profiles: {}", "invalid_shape", False),
        (b"profiles: {1: {display_name: ficticio}}", "invalid_shape", False),
        (b"profiles: {true: {display_name: ficticio}}", "invalid_shape", False),
        (b"profiles: {' ': {display_name: ficticio}}", "invalid_shape", False),
        (
            b"profiles: {uno: {display_name: a}, dos: {display_name: b}}",
            "invalid_shape",
            False,
        ),
        (b"profiles: {pilot: {city: Valdebebas}}", "invalid_shape", False),
        (b"profiles: {pilot: null}", "invalid_shape", False),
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


@pytest.mark.parametrize(
    "field",
    [
        "city:",
        "city: 5",
        "city: ' '",
        "locale: 3",
        "home_area: [Valdebebas]",
        "home_area:",
        "nearby_areas: Valdebebas",
        "nearby_areas: [Valdebebas, 3]",
        "nearby_areas: [' ']",
        "interests: [1]",
        "interests: music",
        "child_ages: [3-5-7]",
        "search_radius_km: -1",
        "search_radius_km: 0",
        "search_radius_km: true",
        "search_radius_km: .nan",
        "search_radius_km: .inf",
        "search_radius_km: Valdebebas",
        "lookahead_days: 0",
        "lookahead_days: 1.5",
        "lookahead_days: true",
        "lookahead_days: -3",
        "budget: Valdebebas",
        "budget: {prefer_free: 1}",
        "budget: {max_price_eur: -1}",
        "budget: {max_price_eur: true}",
        "budget: {max_price_eur: .nan}",
        "budget: {max_price_eur: .inf}",
        "delivery: [friday]",
        "delivery: {weekly_digest_day: 5}",
        "delivery: {urgent_registration_alerts: yes_}",
        "delivery: {urgent_registration_alerts: 1}",
        "filters: [1]",
        "filters: {require_location: 1}",
        "filters: {require_location: Valdebebas}",
        "unknown_key: Valdebebas",
        "budget: {unknown: 1}",
        "delivery: {unknown: 1}",
        "filters: {unknown: true}",
    ],
)
def test_rejects_invalid_optional_field(tmp_path: Path, field: str) -> None:
    path = write_profile(
        tmp_path, profile_document(f"display_name: Titular ficticio\n{field}")
    )

    with pytest.raises(DomainError) as caught:
        YamlProfileReader(path).find_family_profile()

    assert caught.value.code == "profile.invalid_shape"


@pytest.mark.parametrize(
    "body",
    [
        "display_name: Titular ficticio\nhome_area: Valdebebas\nhome_area: Otro",
        "display_name: Titular ficticio\nbudget: {prefer_free: true, prefer_free: false}",
        "display_name: Titular ficticio\nfilters: {require_location: true, require_location: true}",
        "display_name: Titular ficticio\nchild_ages: ['3-5']\nchild_ages: ['3-5']",
    ],
)
def test_rejects_duplicate_keys_at_any_level(tmp_path: Path, body: str) -> None:
    path = write_profile(tmp_path, profile_document(body))

    with pytest.raises(DomainError) as caught:
        YamlProfileReader(path).find_family_profile()

    assert caught.value.code == "profile.invalid_yaml"


@pytest.mark.parametrize(
    "body",
    [
        "display_name: ' '\nhome_area: Valdebebas\nchild_ages: ['3-5']",
        "home_area: Valdebebas\nchild_ages: ['3-5']",
        "display_name: Titular ficticio\nhome_area: Valdebebas\nchild_ages: ['5-3']",
        "display_name: Titular ficticio\nhome_area: Valdebebas\nunknown_key: 3-5",
        "display_name: Titular ficticio\nhome_area: Valdebebas\nchild_ages: [Lucía]",
        "display_name: Titular ficticio\nhome_area: 7\nchild_ages: ['3-5']",
        "display_name: Titular ficticio\nbudget: {Valdebebas: 1}",
        "display_name: Titular ficticio\nnearby_areas: [Valdebebas, 3]",
    ],
)
def test_errors_never_expose_profile_values(tmp_path: Path, body: str) -> None:
    path = tmp_path / "ruta-privada-ficticia.yml"
    path.write_bytes(profile_document(body, name="clave_ficticia"))

    with pytest.raises(DomainError) as caught:
        YamlProfileReader(path).find_family_profile()

    error = caught.value
    details = (
        str(error),
        repr(error),
        repr(error.args),
        "".join(format_exception(error)),
    )
    for detail in details:
        for private in (AREA, BAND, "Lucía", "clave_ficticia", path.name):
            assert private not in detail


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

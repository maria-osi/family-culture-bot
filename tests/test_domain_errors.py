import pytest

from family_culture_bot.domain.errors import (
    DomainError,
    ErrorKind,
    ErrorLabel,
    ErrorReason,
    domain_error,
)


def test_domain_error_resolves_a_catalogued_pair() -> None:
    error = domain_error(ErrorLabel.PROFILE, ErrorReason.MISSING)

    assert isinstance(error, DomainError)
    assert error.kind is ErrorKind.NOT_FOUND
    assert error.code == "profile.missing"
    assert str(error)


def test_domain_error_rejects_an_uncatalogued_pair() -> None:
    with pytest.raises(KeyError):
        domain_error(ErrorLabel.FILTERS_AGE, ErrorReason.MISSING)

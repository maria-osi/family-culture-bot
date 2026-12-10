from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class FamilyProfileSummary:
    display_name: str = field(repr=False)
    home_area: str | None = field(default=None, repr=False)
    nearby_areas: tuple[str, ...] = field(default=(), repr=False)
    child_age_bands: tuple[tuple[int, int], ...] = field(default=(), repr=False)


class ProfileReader(Protocol):
    def find_family_profile(self) -> FamilyProfileSummary: ...


def find_family_profile(reader: ProfileReader) -> FamilyProfileSummary:
    return reader.find_family_profile()

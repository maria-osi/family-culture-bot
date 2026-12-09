from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class FamilyProfileSummary:
    display_name: str = field(repr=False)


class ProfileReader(Protocol):
    def find_family_profile(self) -> FamilyProfileSummary: ...


def find_family_profile(reader: ProfileReader) -> FamilyProfileSummary:
    return reader.find_family_profile()

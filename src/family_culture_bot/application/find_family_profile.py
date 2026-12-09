from dataclasses import dataclass, field
from typing import Protocol

from family_culture_bot.domain.models import FamilyProfile


class ProfileReader(Protocol):
    def find_family_profile_name(self) -> object: ...


@dataclass(frozen=True, slots=True)
class FamilyProfileSummary:
    display_name: str = field(repr=False)


def find_family_profile(reader: ProfileReader) -> FamilyProfileSummary:
    profile = FamilyProfile(display_name=reader.find_family_profile_name())
    return FamilyProfileSummary(display_name=profile.display_name)

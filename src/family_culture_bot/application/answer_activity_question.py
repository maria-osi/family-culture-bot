from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Protocol

from family_culture_bot.application.compose_chat_answer import (
    ChatAnswerKind,
    compose_activity_answer,
)
from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchFilters,
    ActivitySource,
    ActivitySourceError,
    find_cultural_activities,
)
from family_culture_bot.application.find_family_profile import FamilyProfileSummary
from family_culture_bot.application.send_weekly_recommendations import MessageSender

__all__ = ["ChatAnswerKind"]


class ClarificationTopic(Enum):
    AREA = "AREA"
    DATE = "DATE"


@dataclass(frozen=True, slots=True)
class InterpretedActivityQuestion:
    start_date: date
    end_date: date
    area: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ClarificationRequest:
    topic: ClarificationTopic


class QueryInterpreter(Protocol):
    def interpret_activity_question(
        self, question: str, *, today: date
    ) -> InterpretedActivityQuestion | ClarificationRequest: ...


def answer_activity_question(
    question: str,
    *,
    interpreter: QueryInterpreter,
    source: ActivitySource,
    sender: MessageSender,
    profile: FamilyProfileSummary,
    today: date,
) -> ChatAnswerKind:
    interpreted = interpreter.interpret_activity_question(question, today=today)
    if isinstance(interpreted, ClarificationRequest):
        kind = (
            ChatAnswerKind.AREA_CLARIFICATION
            if interpreted.topic is ClarificationTopic.AREA
            else ChatAnswerKind.DATE_CLARIFICATION
        )
        sender.send_message(compose_activity_answer(kind, (), today, today))
        return kind

    start_date, end_date = interpreted.start_date, interpreted.end_date
    activities = ()
    partial_failure = False
    try:
        result = find_cultural_activities(
            source,
            ActivitySearchFilters(
                areas=(interpreted.area,) if interpreted.area is not None else (),
                start_date=start_date,
                end_date=end_date,
                age_bands=profile.child_age_bands,
                home_area=profile.home_area,
                nearby_areas=profile.nearby_areas,
            ),
            reference_date=today,
        )
    except ActivitySourceError:
        kind = ChatAnswerKind.SOURCE_FAILURE
    else:
        partial_failure = result.failed_source_count > 0
        activities = result.activities
        if activities:
            kind = ChatAnswerKind.ACTIVITIES
        elif result.agenda_was_empty:
            kind = ChatAnswerKind.EMPTY_AGENDA
        else:
            kind = ChatAnswerKind.NO_MATCHES
    sender.send_message(
        compose_activity_answer(
            kind, activities, start_date, end_date, partial_failure=partial_failure
        )
    )
    return kind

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
    HOME_AREA = "HOME_AREA"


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
        self, question: str, *, today: date, home_area: str | None
    ) -> InterpretedActivityQuestion | ClarificationRequest: ...


class QueryInterpreterFailure(Enum):
    QUOTA = "quota"
    REJECTED_KEY = "rejected_key"
    TIMEOUT = "timeout"
    NETWORK = "network"
    HTTP_STATUS = "http_status"
    INVALID_SHAPE = "invalid_shape"
    QUESTION_TOO_LONG = "question_too_long"


class QueryInterpreterError(RuntimeError):
    def __init__(
        self,
        *,
        cause: BaseException | None = None,
        failure: QueryInterpreterFailure | None = None,
        status: int | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__("No se pudo interpretar la pregunta con el intérprete.")
        self.cause = cause
        self.failure = failure
        self.status = status
        self.retry_after = retry_after


_FALLBACK_TOPICS = frozenset({ClarificationTopic.AREA, ClarificationTopic.DATE})
_KIND_BY_TOPIC = {
    ClarificationTopic.AREA: ChatAnswerKind.AREA_CLARIFICATION,
    ClarificationTopic.DATE: ChatAnswerKind.DATE_CLARIFICATION,
    ClarificationTopic.HOME_AREA: ChatAnswerKind.HOME_AREA_CLARIFICATION,
}


def answer_activity_question(
    question: str,
    *,
    interpreter: QueryInterpreter,
    source: ActivitySource,
    sender: MessageSender,
    profile: FamilyProfileSummary,
    today: date,
    fallback_interpreter: QueryInterpreter | None = None,
) -> ChatAnswerKind:
    interpreted = interpreter.interpret_activity_question(
        question, today=today, home_area=profile.home_area
    )
    ai_interpreted = False
    if (
        fallback_interpreter is not None
        and isinstance(interpreted, ClarificationRequest)
        and interpreted.topic in _FALLBACK_TOPICS
    ):
        try:
            interpreted = fallback_interpreter.interpret_activity_question(
                question, today=today, home_area=profile.home_area
            )
            ai_interpreted = True
        except QueryInterpreterError:
            pass
    if isinstance(interpreted, ClarificationRequest):
        kind = _KIND_BY_TOPIC[interpreted.topic]
        sender.send_message(
            compose_activity_answer(
                kind, (), today, today, ai_interpreted=ai_interpreted
            )
        )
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
            kind,
            activities,
            start_date,
            end_date,
            partial_failure=partial_failure,
            ai_interpreted=ai_interpreted,
        )
    )
    return kind

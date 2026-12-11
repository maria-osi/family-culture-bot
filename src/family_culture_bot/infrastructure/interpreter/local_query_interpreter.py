from datetime import date

from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    ClarificationTopic,
    InterpretedActivityQuestion,
)
from family_culture_bot.domain.activity_question import (
    ActivityQuestion,
    AreaMap,
    ClarificationReason,
    QuestionClarification,
)
from family_culture_bot.domain.interpret_activity_question import (
    interpret_activity_question,
)

_TOPIC_BY_REASON = {
    ClarificationReason.UNKNOWN_AREA: ClarificationTopic.AREA,
    ClarificationReason.AMBIGUOUS_AREA: ClarificationTopic.AREA,
    ClarificationReason.UNCLEAR_DATE: ClarificationTopic.DATE,
    ClarificationReason.PAST_DATE: ClarificationTopic.DATE,
    ClarificationReason.MISSING_HOME_AREA: ClarificationTopic.HOME_AREA,
}


def map_activity_question_result(
    result: ActivityQuestion | QuestionClarification,
) -> InterpretedActivityQuestion | ClarificationRequest:
    if isinstance(result, ActivityQuestion):
        return InterpretedActivityQuestion(
            start_date=result.start_date,
            end_date=result.end_date,
            area=result.district,
        )
    return ClarificationRequest(topic=_TOPIC_BY_REASON[result.reason])


class LocalQueryInterpreter:
    def __init__(self, area_map: AreaMap) -> None:
        self._area_map = area_map

    def interpret_activity_question(
        self, question: str, *, today: date, home_area: str | None = None
    ) -> InterpretedActivityQuestion | ClarificationRequest:
        result = interpret_activity_question(
            question, today=today, area_map=self._area_map, home_area=home_area
        )
        return map_activity_question_result(result)

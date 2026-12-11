from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChatExample:
    key: str
    question: str


CHAT_EXAMPLES = (
    ChatExample("weekend_home", "Este finde en mi zona"),
    ChatExample("tomorrow_home", "Mañana en mi zona"),
    ChatExample("this_week_home", "Esta semana en mi zona"),
    ChatExample("next_week_home", "La semana que viene en mi zona"),
)


def find_chat_example_question(key: str) -> str | None:
    for example in CHAT_EXAMPLES:
        if example.key == key:
            return example.question
    return None

from family_culture_bot.application.compose_chat_answer import (
    ChatGuide,
    compose_chat_guide,
)
from family_culture_bot.application.send_weekly_recommendations import MessageSender

__all__ = ["ChatGuide"]


def send_chat_guide(guide: ChatGuide, *, sender: MessageSender) -> None:
    sender.send_message(compose_chat_guide(guide))

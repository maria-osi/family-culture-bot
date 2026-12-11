from datetime import date
from enum import Enum

from family_culture_bot.application.chat_examples import CHAT_EXAMPLES
from family_culture_bot.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_culture_bot.application.format_activity_cards import (
    PARTIAL_FAILURE_NOTICE,
    format_activity_cards,
    format_activity_date,
)
from family_culture_bot.application.rich_message import (
    MessageButton,
    RichMessage,
    TextSpan,
)

AI_INTERPRETATION_NOTICE = (
    "Esta pregunta se ha interpretado con un modelo de IA. "
    "Las actividades salen de las agendas municipales."
)


class ChatAnswerKind(Enum):
    ACTIVITIES = "ACTIVITIES"
    NO_MATCHES = "NO_MATCHES"
    EMPTY_AGENDA = "EMPTY_AGENDA"
    SOURCE_FAILURE = "SOURCE_FAILURE"
    AREA_CLARIFICATION = "AREA_CLARIFICATION"
    DATE_CLARIFICATION = "DATE_CLARIFICATION"
    HOME_AREA_CLARIFICATION = "HOME_AREA_CLARIFICATION"


class ChatGuide(Enum):
    HELP = "HELP"
    TEXT_ONLY = "TEXT_ONLY"
    TOO_LONG = "TOO_LONG"
    RATE_LIMITED = "RATE_LIMITED"


_ANSWER_TEXTS = {
    ChatAnswerKind.NO_MATCHES: (
        "No hay actividades que coincidan con tu búsqueda en esas fechas."
    ),
    ChatAnswerKind.EMPTY_AGENDA: (
        "La agenda cultural no tiene actividades publicadas por ahora."
    ),
    ChatAnswerKind.SOURCE_FAILURE: (
        "No he podido consultar la agenda cultural. Inténtalo de nuevo más tarde."
    ),
    ChatAnswerKind.AREA_CLARIFICATION: (
        "No he entendido la zona o hay más de una posible. "
        "Indica un solo distrito o barrio, por ejemplo «en [zona]», "
        "o quita la zona para buscar en todas."
    ),
    ChatAnswerKind.DATE_CLARIFICATION: (
        "Necesito una fecha concreta y que no haya pasado. "
        "Escribe «hoy», «mañana», «este sábado», «próximo domingo», "
        "«este finde», «esta semana», «la semana que viene», "
        "«pasado mañana», «en dos días», «el 15 de diciembre» "
        "o una fecha como 15/12."
    ),
    ChatAnswerKind.HOME_AREA_CLARIFICATION: (
        "Tu perfil no tiene zona de residencia, así que no sé cuál es tu zona. "
        "Nombra un distrito o barrio, por ejemplo «en [zona]»."
    ),
}

_GUIDE_TEXTS = {
    ChatGuide.TEXT_ONLY: "Solo entiendo mensajes de texto.",
    ChatGuide.TOO_LONG: "Tu pregunta es demasiado larga. Escríbela más corta.",
    ChatGuide.RATE_LIMITED: (
        "Estás escribiendo muy rápido. Espera un minuto antes de volver a preguntar."
    ),
}

_HELP_SPANS = (
    TextSpan("Cómo preguntar", bold=True),
    TextSpan(
        "\nPregúntame por actividades culturales infantiles con una fecha "
        "y, si quieres, una zona (distrito o barrio). Sin zona busco en todas. "
        "«mi zona» y «mi barrio» buscan en la zona de tu perfil."
        "\n\nFechas admitidas:"
        "\n• relativas: hoy, mañana, pasado mañana, en dos días, "
        "los próximos días"
        "\n• días de la semana: el sábado, este sábado, próximo domingo"
        "\n• fines de semana: este finde, el próximo finde"
        "\n• semanas: esta semana, la semana que viene, en una semana"
        "\n• fechas con mes: el 15 de diciembre, el 15, 15/12 o 15/12/2026"
        "\n• rangos: del 20 al 22 de diciembre, del 20/12 al 22/12"
        "\n• meses: este mes, el mes que viene, en enero"
        "\n\nEjemplos:"
        + "".join(f"\n• {example.question}" for example in CHAT_EXAMPLES)
        + "\n\nSolo respondo en este chat y no guardo tus preguntas."
    ),
)
_HELP_BUTTONS = tuple(
    MessageButton(text=example.question, key=example.key) for example in CHAT_EXAMPLES
)


def _format_title(start_date: date, end_date: date) -> TextSpan:
    if start_date == end_date:
        return TextSpan(
            f"Actividades del {format_activity_date(start_date)}:", bold=True
        )
    return TextSpan(
        f"Actividades del {format_activity_date(start_date)} "
        f"al {format_activity_date(end_date)}:",
        bold=True,
    )


def compose_activity_answer(
    kind: ChatAnswerKind,
    activities: tuple[CulturalActivitySummary, ...],
    start_date: date,
    end_date: date,
    *,
    partial_failure: bool = False,
    ai_interpreted: bool = False,
) -> RichMessage:
    notice = (
        (TextSpan("\n\n" + PARTIAL_FAILURE_NOTICE),)
        if partial_failure and kind is not ChatAnswerKind.SOURCE_FAILURE
        else ()
    )
    if ai_interpreted:
        notice += (TextSpan("\n\n" + AI_INTERPRETATION_NOTICE),)
    if kind is not ChatAnswerKind.ACTIVITIES:
        return RichMessage((TextSpan(_ANSWER_TEXTS[kind]),) + notice)
    if not activities:
        raise ValueError("Una respuesta con fichas necesita al menos una ficha.")
    message, _ = format_activity_cards(
        (_format_title(start_date, end_date),), activities, notice=notice
    )
    return message


def compose_chat_guide(guide: ChatGuide) -> RichMessage:
    if guide is ChatGuide.HELP:
        return RichMessage(_HELP_SPANS, _HELP_BUTTONS)
    return RichMessage((TextSpan(_GUIDE_TEXTS[guide]),))

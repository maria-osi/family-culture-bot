from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TextSpan:
    text: str
    bold: bool = False
    url: str | None = None


@dataclass(frozen=True, slots=True)
class MessageButton:
    text: str
    key: str


@dataclass(frozen=True, slots=True)
class RichMessage:
    spans: tuple[TextSpan, ...]
    buttons: tuple[MessageButton, ...] = ()

    @property
    def plain_text(self) -> str:
        return "".join(span.text for span in self.spans)


def measure_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2

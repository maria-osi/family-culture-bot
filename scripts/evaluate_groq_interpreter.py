"""Evalúa el intérprete de Groq real sobre el conjunto sintético de preguntas.

Lee `GROQ_API_KEY` y `GROQ_MODEL` del entorno. No necesita `GROQ_ENABLED`.
No forma parte de `python -m pytest`.
"""

import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import Enum
from pathlib import Path

import yaml

from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    ClarificationTopic,
    InterpretedActivityQuestion,
    QueryInterpreter,
    QueryInterpreterError,
)
from family_culture_bot.domain.activity_question import (
    AreaMap,
    normalize_question_text,
)
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    DEFAULT_GROQ_MODEL,
    GroqQueryInterpreter,
)
from family_culture_bot.infrastructure.profiles.yaml_area_map_reader import (
    YamlAreaMapReader,
)

_ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_PATH = _ROOT / "tests" / "data" / "groq_interpreter_questions.yml"
AREAS_PATH = _ROOT / "config" / "areas.yml"
_MISSING_KEY_EXIT_CODE = 2


class CaseOutcome(Enum):
    HIT = "acierto"
    MISS = "fallo"
    GROQ_FAILURE = "fallo de Groq"


@dataclass(frozen=True, slots=True)
class EvaluationCase:
    question: str
    today: date
    home_area: str | None
    expected: InterpretedActivityQuestion | ClarificationRequest


def _load_expected(
    raw: Mapping[str, object],
) -> InterpretedActivityQuestion | ClarificationRequest:
    if "clarification" in raw:
        return ClarificationRequest(ClarificationTopic(raw["clarification"]))
    district = raw["district"]
    return InterpretedActivityQuestion(
        start_date=date.fromisoformat(str(raw["start_date"])),
        end_date=date.fromisoformat(str(raw["end_date"])),
        area=None if district is None else str(district),
    )


def load_cases(path: Path = QUESTIONS_PATH) -> list[EvaluationCase]:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [
        EvaluationCase(
            question=str(item["question"]),
            today=date.fromisoformat(str(item["today"])),
            home_area=item.get("home_area"),
            expected=_load_expected(item["expected"]),
        )
        for item in document["cases"]
    ]


def evaluate_groq_cases(
    cases: Sequence[EvaluationCase], interpreter: QueryInterpreter, area_map: AreaMap
) -> list[CaseOutcome]:
    outcomes: list[CaseOutcome] = []
    for case in cases:
        expected_area = getattr(case.expected, "area", None)
        if expected_area is not None and not area_map.find_area_districts(
            normalize_question_text(expected_area)
        ):
            raise ValueError("El conjunto de preguntas usa una zona fuera del mapa.")
        try:
            result = interpreter.interpret_activity_question(
                case.question, today=case.today, home_area=case.home_area
            )
        except QueryInterpreterError:
            outcomes.append(CaseOutcome.GROQ_FAILURE)
            continue
        outcomes.append(
            CaseOutcome.HIT if result == case.expected else CaseOutcome.MISS
        )
    return outcomes


def main(
    environ: Mapping[str, str] | None = None,
    *,
    interpreter_factory: Callable[..., QueryInterpreter] = GroqQueryInterpreter,
) -> int:
    environment = os.environ if environ is None else environ
    api_key = environment.get("GROQ_API_KEY", "").strip()
    if not api_key:
        print("Falta la variable GROQ_API_KEY.", file=sys.stderr)
        return _MISSING_KEY_EXIT_CODE
    model = environment.get("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODEL
    area_map = YamlAreaMapReader(AREAS_PATH).find_area_map()
    interpreter = interpreter_factory(api_key, model, area_map)
    cases = load_cases()
    outcomes = evaluate_groq_cases(cases, interpreter, area_map)
    for number, outcome in enumerate(outcomes, start=1):
        print(f"Caso {number}: {outcome.value}")
    hits = sum(outcome is CaseOutcome.HIT for outcome in outcomes)
    print(f"Aciertos: {hits} de {len(outcomes)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Evalúa el intérprete de Groq real sobre el conjunto sintético de preguntas.

Lee `GROQ_API_KEY` y `GROQ_MODEL` del entorno. No necesita `GROQ_ENABLED`.
No forma parte de `python -m pytest`.
"""

import os
import sys
import time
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
    QueryInterpreterFailure,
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
_PAUSE_SECONDS = 5
_MAX_RETRY_AFTER_SECONDS = 60
_MAX_CASE_ATTEMPTS = 3

_FAILURE_LABELS = {
    QueryInterpreterFailure.QUOTA: "cuota agotada",
    QueryInterpreterFailure.REJECTED_KEY: "clave rechazada",
    QueryInterpreterFailure.TIMEOUT: "tiempo de espera",
    QueryInterpreterFailure.NETWORK: "red",
    QueryInterpreterFailure.INVALID_SHAPE: "forma inválida",
    QueryInterpreterFailure.QUESTION_TOO_LONG: "pregunta demasiado larga",
}


class CaseOutcome(Enum):
    HIT = "acierto"
    MISS = "fallo"
    GROQ_FAILURE = "fallo de Groq"


@dataclass(frozen=True, slots=True)
class CaseResult:
    outcome: CaseOutcome
    failure: QueryInterpreterFailure | None = None
    status: int | None = None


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


def _interpret_with_quota_retries(
    case: EvaluationCase,
    interpreter: QueryInterpreter,
    sleep: Callable[[float], None],
) -> CaseResult:
    for attempt in range(1, _MAX_CASE_ATTEMPTS + 1):
        try:
            result = interpreter.interpret_activity_question(
                case.question, today=case.today, home_area=case.home_area
            )
        except QueryInterpreterError as error:
            failure = getattr(error, "failure", None)
            if (
                failure is QueryInterpreterFailure.QUOTA
                and attempt < _MAX_CASE_ATTEMPTS
            ):
                retry_after = getattr(error, "retry_after", None)
                sleep(
                    _PAUSE_SECONDS
                    if retry_after is None
                    else min(retry_after, _MAX_RETRY_AFTER_SECONDS)
                )
                continue
            return CaseResult(
                CaseOutcome.GROQ_FAILURE, failure, getattr(error, "status", None)
            )
        return CaseResult(
            CaseOutcome.HIT if result == case.expected else CaseOutcome.MISS
        )
    raise AssertionError("unreachable")


def evaluate_groq_cases(
    cases: Sequence[EvaluationCase],
    interpreter: QueryInterpreter,
    area_map: AreaMap,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> list[CaseResult]:
    results: list[CaseResult] = []
    for case in cases:
        expected_area = getattr(case.expected, "area", None)
        if expected_area is not None and not area_map.find_area_districts(
            normalize_question_text(expected_area)
        ):
            raise ValueError("El conjunto de preguntas usa una zona fuera del mapa.")
        if results:
            sleep(_PAUSE_SECONDS)
        results.append(_interpret_with_quota_retries(case, interpreter, sleep))
    return results


def _describe(result: CaseResult) -> str:
    if result.outcome is not CaseOutcome.GROQ_FAILURE:
        return result.outcome.value
    failure = result.failure
    if failure is None:
        return result.outcome.value
    if failure is QueryInterpreterFailure.HTTP_STATUS:
        label = (
            "estado HTTP" if result.status is None else f"estado HTTP {result.status}"
        )
    else:
        label = _FAILURE_LABELS[failure]
    return f"{result.outcome.value} ({label})"


def main(
    environ: Mapping[str, str] | None = None,
    *,
    interpreter_factory: Callable[..., QueryInterpreter] = GroqQueryInterpreter,
    sleep: Callable[[float], None] = time.sleep,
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
    results = evaluate_groq_cases(cases, interpreter, area_map, sleep=sleep)
    for number, result in enumerate(results, start=1):
        print(f"Caso {number}: {_describe(result)}")
    hits = sum(result.outcome is CaseOutcome.HIT for result in results)
    print(f"Aciertos: {hits} de {len(results)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

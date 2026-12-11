import importlib.util
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from family_culture_bot.application.answer_activity_question import (
    ClarificationRequest,
    ClarificationTopic,
    InterpretedActivityQuestion,
    QueryInterpreterError,
)
from family_culture_bot.domain.activity_question import (
    AreaMap,
    normalize_question_text,
)
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    DEFAULT_GROQ_MODEL,
)
from family_culture_bot.infrastructure.interpreter.local_query_interpreter import (
    LocalQueryInterpreter,
)
from family_culture_bot.infrastructure.profiles.yaml_area_map_reader import (
    YamlAreaMapReader,
)

SCRIPT = (
    Path(__file__).resolve().parents[1] / "scripts" / "evaluate_groq_interpreter.py"
)
FAKE_KEY = "gsk_FAKE-key-for-tests-only"
MONDAY = date(2026, 12, 7)
AREA_MAP = AreaMap({"Centro": (), "Retiro": ()})


def load_script():
    spec = importlib.util.spec_from_file_location("evaluate_groq_interpreter", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


script = load_script()
CASES = script.load_cases()
HOME_PHRASES = ("mi zona", "mi barrio", "mi casa", "mi distrito")


def test_dataset_cases_are_valid() -> None:
    assert len(CASES) >= 20
    clarifications = [
        case for case in CASES if isinstance(case.expected, ClarificationRequest)
    ]
    own_area = [
        case
        for case in CASES
        if any(phrase in case.question.lower() for phrase in HOME_PHRASES)
    ]
    assert len(clarifications) >= 3
    assert len(own_area) >= 2
    assert all(case.home_area for case in own_area)
    assert len({case.question for case in CASES}) == len(CASES)
    area_map = YamlAreaMapReader().find_area_map()
    for case in CASES:
        assert case.question.strip()
        assert len(case.question) <= 300
        expected = case.expected
        if isinstance(expected, InterpretedActivityQuestion):
            assert expected.start_date <= expected.end_date
            assert expected.start_date >= case.today
            if expected.area is not None:
                assert area_map.find_area_districts(
                    normalize_question_text(expected.area)
                )
        else:
            assert expected.topic in {ClarificationTopic.AREA, ClarificationTopic.DATE}
        if case.home_area is not None:
            assert area_map.find_area_districts(normalize_question_text(case.home_area))


def test_dataset_questions_need_local_clarification() -> None:
    local = LocalQueryInterpreter(YamlAreaMapReader().find_area_map())

    for case in CASES:
        result = local.interpret_activity_question(
            case.question, today=case.today, home_area=case.home_area
        )
        assert isinstance(result, ClarificationRequest), case.question
        assert result.topic in {
            ClarificationTopic.AREA,
            ClarificationTopic.DATE,
        }, case.question


def make_case(question: str, expected):
    return script.EvaluationCase(question, MONDAY, None, expected)


class ScriptedInterpreter:
    def __init__(self, answers: dict[str, object]) -> None:
        self.answers = answers

    def interpret_activity_question(self, question, *, today, home_area):
        answer = self.answers[question]
        if isinstance(answer, BaseException):
            raise answer
        return answer


def test_evaluation_counts_hits_misses_and_failures() -> None:
    hit = InterpretedActivityQuestion(MONDAY, MONDAY, "Centro")
    cases = [
        make_case("acierta", hit),
        make_case("falla", hit),
        make_case("cae Groq", hit),
        make_case("aclara", ClarificationRequest(ClarificationTopic.DATE)),
    ]
    interpreter = ScriptedInterpreter(
        {
            "acierta": hit,
            "falla": InterpretedActivityQuestion(MONDAY, MONDAY, "Retiro"),
            "cae Groq": QueryInterpreterError(),
            "aclara": ClarificationRequest(ClarificationTopic.AREA),
        }
    )

    outcomes = script.evaluate_groq_cases(cases, interpreter, AREA_MAP)

    assert outcomes == [
        script.CaseOutcome.HIT,
        script.CaseOutcome.MISS,
        script.CaseOutcome.GROQ_FAILURE,
        script.CaseOutcome.MISS,
    ]


def test_evaluation_without_key_exits_with_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[tuple] = []

    code = script.main(
        {"GROQ_API_KEY": "  "}, interpreter_factory=lambda *args: calls.append(args)
    )

    captured = capsys.readouterr()
    assert code == 2
    assert "GROQ_API_KEY" in captured.err
    assert calls == []


def test_evaluation_without_environment_variables_exits_with_2() -> None:
    assert script.main({}) == 2


def test_main_reports_each_case_and_the_total(
    capsys: pytest.CaptureFixture[str],
) -> None:
    seen: list[tuple] = []
    answers = {case.question: case.expected for case in CASES}
    first = CASES[0].question
    answers[CASES[1].question] = QueryInterpreterError()
    answers[CASES[2].question] = ClarificationRequest(ClarificationTopic.AREA)

    def factory(api_key, model, area_map):
        seen.append((api_key, model, area_map))
        return ScriptedInterpreter(answers)

    code = script.main({"GROQ_API_KEY": FAKE_KEY}, interpreter_factory=factory)

    output = capsys.readouterr().out
    lines = output.splitlines()
    assert code == 0
    assert seen[0][:2] == (FAKE_KEY, DEFAULT_GROQ_MODEL)
    assert len(lines) == len(CASES) + 1
    assert lines[0] == "Caso 1: acierto"
    assert lines[1] == "Caso 2: fallo de Groq"
    assert lines[2] == "Caso 3: fallo"
    assert lines[-1] == f"Aciertos: {len(CASES) - 2} de {len(CASES)}"
    assert FAKE_KEY not in output and first not in output


def test_main_uses_the_configured_model_without_groq_enabled() -> None:
    seen: list[str] = []

    def factory(api_key, model, area_map):
        seen.append(model)
        return ScriptedInterpreter({case.question: case.expected for case in CASES})

    script.main(
        {"GROQ_API_KEY": FAKE_KEY, "GROQ_MODEL": " modelo-ficticio "},
        interpreter_factory=factory,
    )

    assert seen == ["modelo-ficticio"]


def test_dataset_is_tracked_and_private_paths_stay_ignored() -> None:
    root = Path(__file__).resolve().parents[1]

    def is_ignored(path: str) -> bool:
        result = subprocess.run(
            ["git", "check-ignore", "-q", path],
            cwd=root,
            capture_output=True,
            check=False,
        )
        assert result.returncode in (0, 1), result.stderr
        return result.returncode == 0

    assert not is_ignored("tests/data/groq_interpreter_questions.yml")
    assert is_ignored("config/profiles.yml")
    assert is_ignored("data/delivery_log.db")
    assert is_ignored("tests/data/example.db")

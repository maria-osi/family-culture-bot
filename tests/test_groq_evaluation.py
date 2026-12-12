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
    QueryInterpreterFailure,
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

    results = script.evaluate_groq_cases(
        cases, interpreter, AREA_MAP, sleep=lambda seconds: None
    )

    assert [result.outcome for result in results] == [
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

    code = script.main(
        {"GROQ_API_KEY": FAKE_KEY},
        interpreter_factory=factory,
        sleep=lambda seconds: None,
    )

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
        sleep=lambda seconds: None,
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


def failing(failure, *, status=None, retry_after=None) -> QueryInterpreterError:
    return QueryInterpreterError(
        failure=failure, status=status, retry_after=retry_after
    )


class SequenceInterpreter:
    """Responde en orden: cada llamada consume una respuesta o una excepción."""

    def __init__(self, *answers: object) -> None:
        self.answers = list(answers)
        self.calls = 0

    def interpret_activity_question(self, question, *, today, home_area):
        self.calls += 1
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer


HIT = InterpretedActivityQuestion(MONDAY, MONDAY, "Centro")


def test_main_reports_failure_category(
    capsys: pytest.CaptureFixture[str],
) -> None:
    failures = [
        failing(QueryInterpreterFailure.QUOTA),
        failing(QueryInterpreterFailure.REJECTED_KEY),
        failing(QueryInterpreterFailure.TIMEOUT),
        failing(QueryInterpreterFailure.NETWORK),
        failing(QueryInterpreterFailure.HTTP_STATUS, status=503),
        failing(QueryInterpreterFailure.INVALID_SHAPE),
        failing(QueryInterpreterFailure.QUESTION_TOO_LONG),
    ]
    answers = {case.question: case.expected for case in CASES}
    for case, failure in zip(CASES, failures):
        answers[case.question] = failure
    pauses: list[float] = []

    code = script.main(
        {"GROQ_API_KEY": FAKE_KEY},
        interpreter_factory=lambda *args: ScriptedInterpreter(answers),
        sleep=pauses.append,
    )

    output = capsys.readouterr().out
    lines = output.splitlines()
    assert code == 0
    assert lines[:7] == [
        "Caso 1: fallo de Groq (cuota agotada)",
        "Caso 2: fallo de Groq (clave rechazada)",
        "Caso 3: fallo de Groq (tiempo de espera)",
        "Caso 4: fallo de Groq (red)",
        "Caso 5: fallo de Groq (estado HTTP 503)",
        "Caso 6: fallo de Groq (forma inválida)",
        "Caso 7: fallo de Groq (pregunta demasiado larga)",
    ]
    assert lines[7] == "Caso 8: acierto"
    assert lines[-1] == f"Aciertos: {len(CASES) - 7} de {len(CASES)}"
    assert FAKE_KEY not in output
    assert all(case.question not in output for case in CASES)


def test_evaluation_pauses_between_requests() -> None:
    pauses: list[float] = []
    cases = [make_case(f"pregunta {number}", HIT) for number in range(3)]
    interpreter = ScriptedInterpreter({case.question: HIT for case in cases})

    script.evaluate_groq_cases(cases, interpreter, AREA_MAP, sleep=pauses.append)

    assert pauses == [5, 5]


def test_evaluation_does_not_pause_for_a_single_case() -> None:
    pauses: list[float] = []

    script.evaluate_groq_cases(
        [make_case("una", HIT)],
        ScriptedInterpreter({"una": HIT}),
        AREA_MAP,
        sleep=pauses.append,
    )

    assert pauses == []


@pytest.mark.parametrize(
    ("retry_after", "waited"), [(3, 3), (0, 0), (60, 60), (600, 60), (None, 5)]
)
def test_quota_waits_retry_after_with_cap(retry_after, waited) -> None:
    pauses: list[float] = []
    interpreter = SequenceInterpreter(
        failing(QueryInterpreterFailure.QUOTA, retry_after=retry_after), HIT
    )

    results = script.evaluate_groq_cases(
        [make_case("una", HIT)], interpreter, AREA_MAP, sleep=pauses.append
    )

    assert pauses == [waited]
    assert interpreter.calls == 2
    assert [result.outcome for result in results] == [script.CaseOutcome.HIT]


def test_quota_waits_retry_after_with_cap_and_limits_attempts() -> None:
    pauses: list[float] = []
    interpreter = SequenceInterpreter(
        failing(QueryInterpreterFailure.QUOTA, retry_after=3),
        failing(QueryInterpreterFailure.QUOTA, retry_after=600),
        failing(QueryInterpreterFailure.QUOTA, retry_after=3),
        HIT,
    )

    results = script.evaluate_groq_cases(
        [make_case("una", HIT)], interpreter, AREA_MAP, sleep=pauses.append
    )

    assert interpreter.calls == 3
    assert pauses == [3, 60]
    assert results == [
        script.CaseResult(
            script.CaseOutcome.GROQ_FAILURE, QueryInterpreterFailure.QUOTA, None
        )
    ]


def test_quota_retry_comes_before_the_pause_for_the_next_case() -> None:
    pauses: list[float] = []
    interpreter = SequenceInterpreter(
        HIT, failing(QueryInterpreterFailure.QUOTA, retry_after=2), HIT
    )

    script.evaluate_groq_cases(
        [make_case("una", HIT), make_case("dos", HIT)],
        interpreter,
        AREA_MAP,
        sleep=pauses.append,
    )

    assert pauses == [5, 2]


@pytest.mark.parametrize(
    "failure",
    [
        QueryInterpreterFailure.REJECTED_KEY,
        QueryInterpreterFailure.TIMEOUT,
        QueryInterpreterFailure.NETWORK,
        QueryInterpreterFailure.HTTP_STATUS,
        QueryInterpreterFailure.INVALID_SHAPE,
    ],
)
def test_other_failures_are_not_repeated(failure) -> None:
    pauses: list[float] = []
    interpreter = SequenceInterpreter(failing(failure, status=500), HIT)

    results = script.evaluate_groq_cases(
        [make_case("una", HIT)], interpreter, AREA_MAP, sleep=pauses.append
    )

    assert interpreter.calls == 1
    assert pauses == []
    assert results[0].outcome is script.CaseOutcome.GROQ_FAILURE
    assert results[0].failure is failure


def test_failure_without_category_is_reported_without_label(capsys) -> None:
    answers = {case.question: case.expected for case in CASES}
    answers[CASES[0].question] = QueryInterpreterError()

    script.main(
        {"GROQ_API_KEY": FAKE_KEY},
        interpreter_factory=lambda *args: ScriptedInterpreter(answers),
        sleep=lambda seconds: None,
    )

    assert capsys.readouterr().out.splitlines()[0] == "Caso 1: fallo de Groq"


def test_dataset_expectations_agree_with_local_rules() -> None:
    local = LocalQueryInterpreter(YamlAreaMapReader().find_area_map())

    for case in CASES:
        result = local.interpret_activity_question(
            case.question, today=case.today, home_area=case.home_area
        )
        if isinstance(result, InterpretedActivityQuestion):
            assert result == case.expected, case.question
        else:
            assert isinstance(result, ClarificationRequest), case.question
            assert result.topic in {ClarificationTopic.AREA, ClarificationTopic.DATE}


def test_dataset_covers_new_forms() -> None:
    questions = [normalize_question_text(case.question) for case in CASES]
    expected = {case.question: case.expected for case in CASES}

    for fragment in (
        "pasado manana",
        "en dos dias",
        "dentro de 3 dias",
        "en una semana",
        "el sabado por la tarde",
        "cerca de sanchinarro",
        "en familia",
        "del 20 al 22 de diciembre",
        "en enero",
        "esta tarde por mi zona",
        "ayer",
    ):
        assert any(fragment in question for question in questions), fragment
    assert any(
        isinstance(value, ClarificationRequest)
        and value.topic is ClarificationTopic.DATE
        and "ayer" in normalize_question_text(question)
        for question, value in expected.items()
    )
    assert any(
        isinstance(value, ClarificationRequest)
        and value.topic is ClarificationTopic.AREA
        and "narnia" in normalize_question_text(question)
        for question, value in expected.items()
    )

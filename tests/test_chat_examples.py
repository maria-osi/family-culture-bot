from family_culture_bot.application.chat_examples import (
    CHAT_EXAMPLES,
    find_chat_example_question,
)

CALLBACK_DATA_LIMIT = 64


def test_example_keys_are_short_unique_and_resolve() -> None:
    keys = [example.key for example in CHAT_EXAMPLES]

    assert len(keys) == len(set(keys)) == 4
    for example in CHAT_EXAMPLES:
        assert example.key.isascii() and example.key.isidentifier()
        assert len(example.key.encode()) < CALLBACK_DATA_LIMIT
        assert find_chat_example_question(example.key) == example.question


def test_catalogue_has_the_four_questions_of_the_help() -> None:
    assert [example.question for example in CHAT_EXAMPLES] == [
        "Este finde en mi zona",
        "Mañana en mi zona",
        "Esta semana en mi zona",
        "La semana que viene en mi zona",
    ]


def test_unknown_key_has_no_question() -> None:
    for key in ("", "desconocida", "WEEKEND_HOME", "Este finde en mi zona"):
        assert find_chat_example_question(key) is None


def test_examples_do_not_carry_profile_data() -> None:
    for example in CHAT_EXAMPLES:
        assert "mi zona" in example.question
        assert not any(char.isdigit() for char in example.question + example.key)

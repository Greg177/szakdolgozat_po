import pytest

from one_ai.text import normalize, strip_wake_word

@pytest.mark.parametrize(
    "text, expected",
    [
        ("Hey Jarvis! nyisd meg a bongeszot", "nyisd meg a bongeszot"),
        ("hey jarvis, nyisd meg a bongeszot", "nyisd meg a bongeszot"),
        ("Jarvis, nyisd meg a bongeszot", "nyisd meg a bongeszot"),
        ("  Hey  Jarvis   nyisd meg a bongeszot  ", "nyisd meg a bongeszot"),
    ],
)

def test_wake_word_prefix_is_removed(text, expected):
    assert strip_wake_word(text, "hey_jarvis") == expected

def test_wake_word_only_utterance_becomes_empty():
    assert strip_wake_word("Hey Jarvis!", "hey_jarvis") == ""

def test_sentence_without_wake_word_is_untouched():
    assert strip_wake_word("nyisd meg a bongeszot", "hey_jarvis") == "nyisd meg a bongeszot"

def test_wake_word_inside_the_sentence_is_kept():
    assert strip_wake_word("mondd meg Jarvisnak", "hey_jarvis") == "mondd meg Jarvisnak"

def test_partial_first_token_does_not_eat_a_real_word():
    assert strip_wake_word("hey mondd meg", "hey_jarvis") == "hey mondd meg"

def test_accents_and_case_are_ignored_by_normalize():
    assert normalize("Ébresztő, Jarvis!") == "ebreszto jarvis"

def test_empty_input_stays_empty():
    assert strip_wake_word("   ", "hey_jarvis") == ""

def test_custom_model_path_wake_word_falls_back_to_last_token():
    assert strip_wake_word("One nyisd meg", "one_model") == "One nyisd meg"
import pytest
import os
from pathlib import Path

from one_ai.executor.whitelist import(
    DESTRUCTIVE_KEYS,
    VK_VOLUME_DOWN,
    VK_VOLUME_MUTE,
    VK_VOLUME_UP,
    WHITELIST,
    lookup,
)
from one_ai.llm.schema import SYSTEM_COMMAND_KEYS

SENTENCE_ENDINGS = (".", "?", "!")

def test_whitelist_matches_the_keys_the_promt_offers():
    assert set(WHITELIST) == set(SYSTEM_COMMAND_KEYS)

def test_every_command_knows_its_own_key():
    assert all(key == command.key for key, command in WHITELIST.items())

def test_every_command_has_a_spoken_answer():
    assert all(command.done_text.strip() for command in WHITELIST.values())

def test_only_the_three_state_changing_commands_are_destructive():
    assert DESTRUCTIVE_KEYS == {"shutdown", "restart", "sleep"}

def test_destructive_commands_ask_before_running():
    for key in DESTRUCTIVE_KEYS:
        assert WHITELIST[key].confirm_question.strip()

def test_harmless_commands_do_not_ask():
    for key, command in WHITELIST.items():
        if key not in DESTRUCTIVE_KEYS:
            assert command.confirm_question == ""

def test_volume_commands_use_media_keys_not_processes():
    assert WHITELIST["volume_up"].key_code == VK_VOLUME_UP
    assert WHITELIST["volume_down"].key_code == VK_VOLUME_DOWN
    assert WHITELIST["volume_mute"].key_code == VK_VOLUME_MUTE
    assert all(WHITELIST[key].argv == () for key in ("volume_up", "volume_down", "volume_mute"))

def test_process_commands_start_a_real_executable():
    for key in ("lock", "sleep", "shutdown", "restart"):
        assert WHITELIST[key].argv[0].endswith(".exe")

def test_arguments_are_separate_items_not_a_shell_string():
    for command in WHITELIST.values():
        assert all(" " not in part or "," in part for part in command.argv[1:])

@pytest.mark.parametrize("value", ["shutdown", "SHUTDOWN", "  shutdown  "])
def test_lookup_is_forgiving_about_case_and_spaces(value):
    assert lookup(value) is WHITELIST["shutdown"]

@pytest.mark.parametrize("value", ["format_c", "torold_a_lemezt", "", "  "])
def test_unknown_keys_are_not_found(value):
    assert lookup(value) is None

@pytest.mark.skipif(os.name != "nt", reason = "A feherlista Windows-specifikus DLL-eket hivatkozik.")
def test_referenced_dlls_exist_on_this_machine():
    system32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"

    for command in WHITELIST.values():
        for part in command.argv[1:]:
            if ".dll," not in part:
                continue
            dll_name = part.split(",")[0]
            assert (system32 / dll_name).exists(), f"Nincs ilyen DLL: {dll_name} ({command.key})"

def test_every_done_text_is_a_finished_sentence():
    for command in WHITELIST.values():
        assert command.done_text.endswith(SENTENCE_ENDINGS), command.key
        assert command.done_text[0].isupper(), command.key

def test_every_confirm_question_ends_with_a_question_mark():
    for key in DESTRUCTIVE_KEYS:
        assert WHITELIST[key].confirm_question.endswith("?"), key
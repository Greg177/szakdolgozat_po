import pytest
from pydantic import ValidationError

from one_ai.llm.schema import (
    INTENT_JSON_SCHEMA,
    SYSTEM_COMMAND_KEYS,
    IntentName,
    IntentParams,
    IntentResult,
    unknown_result,
)

def test_intent_names():
    assert [intent.value for intent in IntentName] == [
        "app_open",
        "file_search",
        "system_command",
        "chat",
        "document_create",
        "unknown",
    ]

def test_schema_parameters_match_the_intent_enum():
    assert INTENT_JSON_SCHEMA["properties"]["intent"]["enum"] == [
        intent.value for intent in IntentName
    ]

def test_schema_parameters_match_the_pydantic_model():
    schema_fields = set(INTENT_JSON_SCHEMA["properties"]["params"]["properties"])

    assert schema_fields == set(IntentParams.model_fields)

def test_every_schema_field_is_required():
    assert set(INTENT_JSON_SCHEMA["required"]) == {"intent", "params"}
    params_schema = INTENT_JSON_SCHEMA["properties"]["params"]
    assert set(params_schema["required"]) == set(params_schema["properties"])

def test_schema_forbids_extra_keys():
    assert INTENT_JSON_SCHEMA["additionalProperties"] is False
    assert INTENT_JSON_SCHEMA["properties"]["params"]["additionalProperties"] is False

def test_missing_parameters_default_to_empty_strings():
    result = IntentResult.model_validate({"intent": "app_open", "params": {"name": "spotify"}})

    assert result.params.name == "spotify"
    assert result.params.query == ""
    assert result.params.cmd == ""
    assert result.params.response == ""

def test_unknown_intent_value_is_rejected():
    with pytest.raises(ValidationError):
        IntentResult.model_validate({"intent": "shutdown_now", "params": {}})

def test_unknown_result_is_a_fresh_instance():
    first = unknown_result()
    first.params.response = "modositva"

    assert unknown_result().params.response == ""

def test_system_command_key_are_unique_and_lowercase():
    assert len(set(SYSTEM_COMMAND_KEYS)) == len(SYSTEM_COMMAND_KEYS)
    assert all(key == key.lower() for key in SYSTEM_COMMAND_KEYS)
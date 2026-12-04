from one_ai.llm.history import ConversationHistory

def build_history(max_turns = 3, ttl_sec = 300.0):
    now = [0.0]
    history = ConversationHistory(max_turns = max_turns, ttl_sec = ttl_sec, clock = lambda: now[0])
    return history, now

def test_an_empty_history_produces_no_messages():
    history, _ = build_history()

    assert history.messages() == []
    assert len(history) == 0

def test_a_turn_becomes_a_user_and_an_assistant_message():
    history, _ = build_history()

    history.remember("nyisd meg a jegyzettombot", '{"intent": "app_open"}')

    assert history.messages() == [
        {"role": "user", "content": "nyisd meg a jegyzettombot"},
        {"role": "assistant", "content": '{"intent": "app_open"}'},
    ]

def test_the_oldest_turn_falls_out_above_the_limit():
    history, _ = build_history(max_turns = 2)

    history.remember("elso", "1")
    history.remember("masodik", "2")
    history.remember("harmadik", "3")

    contents = [message["content"] for message in history.messages()]

    assert len(history) == 2
    assert "elso" not in contents
    assert contents == ["masodik", "2", "harmadik", "3"]

def test_an_expired_turn_is_forgotten():
    history, now = build_history(ttl_sec = 300.0)
    history.remember("regi", "4")

    now[0] = 300.1

    assert history.messages() == []
    assert len(history) == 0

def test_a_turn_excatly_at_the_time_limit_is_still_remembered():
    history, now = build_history(ttl_sec = 300.0)
    history.remember("hatareset", "5")

    now[0] = 300.0

    assert history.messages() == [
        {"role": "user", "content": "hatareset"},
        {"role": "assistant", "content": "5"}
    ]

def test_expiry_is_checked_when_reading_not_only_when_writing():
    history, now = build_history(ttl_sec = 60.0)
    history.remember("regi", "6")

    now[0] = 61.0
    messages = history.messages()

    assert messages == []

def test_zero_turns_disables_the_history():
    history, _ = build_history(max_turns = 0)

    history.remember("nyisd meg a jegyzettombot", '{"intent": "app_open"}')

    assert history.enabled is False
    assert history.messages() == []

def test_a_half_turn_is_never_stored():
    history, _ = build_history()

    history.remember("van kerdes", "")
    history.remember("", '{"intent":"unknown"}')
    history.remember("   ", "   ")

    assert len(history) == 0

def test_clear_empties_the_history():
    history, _ = build_history()
    history.remember("elso", "1")
    history.remember("masodik", "2")

    history.clear()

    assert history.messages() == []
    assert len(history) == 0
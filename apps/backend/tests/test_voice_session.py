from uuid import UUID, uuid4

from app.core.voice_session import (
    IDLE_TIMEOUT_SEC,
    INPUT_MODE_VOICE,
    ROLE_ASSISTANT,
    ROLE_USER,
    SOURCE_VOICE,
    TITLE_MAX_LENGTH,
    VoiceSessionRecorder,
)

class FakeSession:
    def __init__(self, title: str, source: str) -> None:
        self.id: UUID = uuid4()
        self.title = title
        self.source = source

class FakeDb:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True

class FakeRepository:
    def __init__(self, missing_ids: set[UUID] | None = None) -> None:
        self.sessions: dict[UUID, FakeSession] = {}
        self.messages: list[dict] = []
        self.touched: list[UUID] = []
        self.dbs: list[FakeDb] = []
        self._missing_ids = missing_ids or set()

    def session_factory(self) -> FakeDb:
        db = FakeDb()
        self.dbs.append(db)
        return db

    def create_session(self, db, title: str, source: str) -> FakeSession:
        session = FakeSession(title = title, source = source)
        self.sessions[session.id] = session
        return session

    def get_session(self, db, session_id: UUID) -> FakeSession | None:
        if session_id in self._missing_ids:
            return None
        return self.sessions.get(session_id)

    def touch_session(self, db, session) -> None:
        self.touched.append(session.id)

    def add_message(self, db, session_id: UUID, role: str, content: str, input_mode = None) -> None:
        self.messages.append({
            "session_id": session_id,
            "role": role,
            "content": content,
            "input_mode": input_mode,
        })

def build_recorder(repository: FakeRepository, now: list[float], **kwargs) -> VoiceSessionRecorder:
    return VoiceSessionRecorder(
        session_factory = repository.session_factory,
        create_session = repository.create_session,
        get_session = repository.get_session,
        touch_session = repository.touch_session,
        add_message = repository.add_message,
        clock = lambda: now[0],
        **kwargs,
    )

def test_the_first_exchange_opens_a_voice_session():
    repository, now = FakeRepository(), [0.0]

    recorder = build_recorder(repository, now)

    recorder.record("nyisd meg a jegyzettombot", "Rendben, indítom: notepad.")

    assert len(repository.sessions) == 1
    session = next(iter(repository.sessions.values()))
    assert session.source == SOURCE_VOICE
    assert session.title == "nyisd meg a jegyzettombot"
    assert recorder.session_id == session.id

def test_both_messages_are_saved_with_the_voice_input_mode():
    repository, now = FakeRepository(), [0.0]

    build_recorder(repository, now).record("halkitsd le", "Halkítok.")

    assert len(repository.messages) == 2
    user, assistant = repository.messages

    assert user["role"] == ROLE_USER
    assert user["content"] == "halkitsd le"
    assert user["input_mode"] == INPUT_MODE_VOICE

    assert assistant["role"] == ROLE_ASSISTANT
    assert assistant["content"] == "Halkítok."
    assert assistant["input_mode"] == INPUT_MODE_VOICE

    assert user["session_id"] == assistant["session_id"]

def test_a_long_request_is_truncated_in_the_title_like_the_typed_chat():
    repository, now = FakeRepository(), [0.0]
    hosszu = "keresd meg azt a fajlt aminek a nevében szerepel a szakdolgozat szó valahol"

    build_recorder(repository, now).record(hosszu, "Egy találat: szakdolgozat.docx.")

    session = next(iter(repository.sessions.values()))
    assert session.title == hosszu[:TITLE_MAX_LENGTH]
    assert len(session.title) == TITLE_MAX_LENGTH

def test_the_session_is_touched_so_it_stays_on_top_of_the_list():
    repository, now = FakeRepository(), [0.0]

    build_recorder(repository, now).record("halkitsd le", "Halkítok.")

    assert len(repository.touched) == 1

def test_further_exchanges_go_into_the_same_session():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now)

    recorder.record("halkitsd le", "Halkítok.")
    now[0] = 30.0
    recorder.record("hangositsd fel", "Hangosítok.")

    assert len(repository.sessions) == 1
    assert len({message["session_id"] for message in repository.messages}) == 1
    assert len(repository.messages) == 4

def test_idleness_opens_a_new_session():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now)

    recorder.record("halkitsd le", "Halkítok.")
    first = recorder.session_id

    now[0] = IDLE_TIMEOUT_SEC + 1.0
    recorder.record("hangositsd fel", "Hangosítok.")

    assert len(repository.sessions) == 2
    assert recorder.session_id != first

def test_the_boundary_of_second_still_counts_as_the_same_session():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now)

    recorder.record("halkitsd le", "Halkítok.")
    now[0] = IDLE_TIMEOUT_SEC
    recorder.record("hangositsd fel", "Hangosítok.")

    assert len(repository.sessions) == 1

def test_a_custom_timeout_is_honoured():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now, idle_timeout_sec = 10.0)

    recorder.record("halkitsd le", "Halkítok.")
    now[0] = 11.0
    recorder.record("hangositsd fel", "Hangosítok.")

    assert len(repository.sessions) == 2

def test_an_empty_request_is_not_saved():
    repository, now = FakeRepository(), [0.0]

    build_recorder(repository, now).record("    ", "Halkítok.")

    assert repository.sessions == {}
    assert repository.messages == []

def test_an_empty_answer_is_not_saved():
    repository, now = FakeRepository(), [0.0]

    build_recorder(repository, now).record("halkitsd le", "    ")
    
    assert repository.sessions == {}
    assert repository.messages == []

def test_a_deleted_session_is_replaced_instead_of_crashing():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now)

    recorder.record("halkitsd le", "Halkítok.")
    first = recorder.session_id
    repository._missing_ids.add(first)

    now[0] = 5.0
    recorder.record("hangositsd fel", "Hangosítok.")

    assert recorder.session_id != first
    assert len(repository.sessions) == 2

def test_a_database_failure_does_not_reach_the_caller():
    class ExplodingRepository(FakeRepository):
        def add_message(self, *args, **kwargs):
            raise RuntimeError("nincs adatbaziskapcsolat")

    repository, now = ExplodingRepository(), [0.0]

    build_recorder(repository, now).record("halkitsd le", "Halkítok.")

def test_the_database_session_is_closed_after_every_write():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now)

    recorder.record("halkitsd le", "Halkítok.")
    recorder.record("hangositsd fel", "Hangosítok.")

    assert len(repository.dbs) == 2
    assert all(db.closed for db in repository.dbs)

def test_the_database_session_is_closed_even_on_failure():
    class ExplodingRepository(FakeRepository):
        def create_session(self, *args, **kwargs):
            raise RuntimeError("nincs adatbaziskapcsolat")

    repository, now = ExplodingRepository(), [0.0]

    build_recorder(repository, now).record("halkitsd le", "Halkítok.")

    assert len(repository.dbs) == 1
    assert repository.dbs[0].closed is True

def test_adopting_refreshes_the_idle_clock():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now, idle_timeout_sec = 300.0)
    typed_session = repository.create_session(None, title = "gepelt chat", source = "text")

    now[0] = 10_000.0
    recorder.adopt(typed_session.id)
    now[0] = 10_100.0

    recorder.record("halkitsd le", "Halkitok.")

    assert len(repository.sessions) == 1
    assert repository.messages[0]["session_id"] == typed_session.id

def test_an_adpoted_session_recieves_the_next_voice_command():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now)
    typed_session = repository.create_session(None, title = "gepelt chat", source = "text")

    recorder.adopt(typed_session.id)
    recorder.record("halkitsd le", "Halkitok.")

    assert len(repository.sessions) == 1
    assert repository.messages[0]["session_id"] == typed_session.id

def test_a_typed_chat_continues_by_voice_after_minimising():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now)
    typed = repository.create_session(None, title = "mennyi ketto meg ketto", source = "text")

    recorder.adopt(typed.id)

    now[0] = 30.0
    recorder.record("halkitsd le", "Halkitok.")

    assert len(repository.sessions) == 1
    assert repository.messages[0]["session_id"] == typed.id
    assert repository.messages[0]["input_mode"] == INPUT_MODE_VOICE

def test_a_typed_chat_is_not_continued_by_voice_after_the_idle_timeout():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now, idle_timeout_sec = 300.0)
    typed = repository.create_session(None, title = "regi chat", source = "text")
    recorder.adopt(typed.id)

    now[0] = 601.0
    recorder.record("halkitsd le", "Halkitok.")

    assert len(repository.sessions) == 2
    assert repository.messages[0]["session_id"] != typed.id

def test_nothing_is_current_before_the_first_voice_command():
    repository, now = FakeRepository(), [0.0]

    assert build_recorder(repository, now).current_session_id() is None

def test_a_session_exactly_at_the_idle_timeout_is_still_current():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now, idle_timeout_sec = 300.0)
    recorder.record("halkitsd le", "Halkitok.")

    now[0] = 300.0

    assert recorder.current_session_id() is not None

def test_an_idle_session_is_no_longer_current():
    repository, now = FakeRepository(), [0.0]
    recorder = build_recorder(repository, now, idle_timeout_sec = 300.0)
    recorder.record("halkitsd le", "Halkitok.")

    now[0] = 301.0

    assert recorder.current_session_id() is None
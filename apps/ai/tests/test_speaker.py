import json
import subprocess
import sys
import textwrap

import pytest

from one_ai.config import AiSettings
from one_ai.tts.speaker import (
    CHILD_ENV_OVERRIDES,
    build_speaker,
    PiperSpeaker,
    PiperUnavailableError,
    load_sample_rate,
    child_env,
)

SAMPLE_RATE = 22050

FAKE_PIPER = textwrap.dedent(
    """
    import sys
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        if line == "OSSZEOMLAS":
            sys.exit(3)
        # Minden bemeneti karakterre 100 minta hang, ket chunkban.
        payload = b"\\x11\\x22" * (len(line) * 50)
        for _ in range(2):
            sys.stdout.buffer.write(payload)
            sys.stdout.buffer.flush()
    """
)

class RecordingSink:
    instances: list["RecordingSink"] = []

    def __init__(self, sample_rate: int) -> None:
        self.sample_rate = sample_rate
        self.writes: list[bytes] = []
        self.closed = False
        RecordingSink.instances.append(self)

    def write(self, data: bytes) -> None:
        self.writes.append(data)

    def close(self) -> None:
        self.closed = True

    @property
    def total(self) -> int:
        return sum(len(chunk) for chunk in self.writes)

@pytest.fixture(autouse = True)
def clear_sinks():
    RecordingSink.instances.clear()
    yield
    RecordingSink.instances.clear()

@pytest.fixture
def fake_piper(tmp_path):
    script = tmp_path / "fake_piper.py"
    script.write_text(FAKE_PIPER, encoding = "utf-8")
    return script

def speaker_with_fake_piper(fake_piper, tmp_path, **kwargs) -> PiperSpeaker:
    def spawn(argv):
        return subprocess.Popen(
            [sys.executable, str(fake_piper)],
            stdin = subprocess.PIPE,
            stdout = subprocess.PIPE,
            stderr = subprocess.DEVNULL,
            bufsize = 0,
            env = child_env()
        )

    kwargs.setdefault("sample_rate", SAMPLE_RATE)
    kwargs.setdefault("drain_idle_sec", 0.25)

    return PiperSpeaker(
        voice = "hu_HU-imre-medium",
        data_dir = tmp_path,
        spawn = spawn,
        sink_factory = RecordingSink,
        **kwargs, 
    )

def test_sample_rate_comes_from_the_voice_config(tmp_path):
    (tmp_path / "hu_HU-imre-medium.onnx.json").write_text(
        json.dumps({"audio": {"sample_rate": 22050}}), encoding = "utf-8"
    )

    assert load_sample_rate(tmp_path, "hu_HU-imre-medium") == 22050

def test_a_missing_voice_names_the_download_command(tmp_path):
    with pytest.raises(PiperUnavailableError) as error:
        load_sample_rate(tmp_path, "hu_HU-imre-medium")

    assert "download_voices" in str(error.value)

def test_broken_cinfig_is_reported_as_unavailable(tmp_path):
    (tmp_path / "hu_HU-imre-medium.onnx.json").write_text("{ nem json", encoding = "utf-8", )

    with pytest.raises(PiperUnavailableError):
        load_sample_rate(tmp_path, "hu_HU-imre-medium")

def test_speaking_streams_the_audio_to_the_sink(fake_piper, tmp_path):
    speaker = speaker_with_fake_piper(fake_piper, tmp_path)

    try:
        assert speaker.speak("Leállítom a gépet.") is True
    finally:
        speaker.close()

    sink = RecordingSink.instances[0]
    assert sink.sample_rate == SAMPLE_RATE
    assert len(sink.writes) >= 1, "a hangnak chunkonkent kell erkeznie, nem egyben"
    assert sink.closed is True

def test_two_sentences_do_not_bleed_into_each_other(fake_piper, tmp_path):
    speaker = speaker_with_fake_piper(fake_piper, tmp_path)
    rovid = "Halkítok."
    hosszu = "Alvó módba teszem a gépet"

    try:
        assert speaker.speak(rovid) is True
        assert speaker.speak(hosszu) is True
    finally:
        speaker.close()

    elso, masodik = RecordingSink.instances[0], RecordingSink.instances[1]
    assert elso.total == len(rovid) * 100 * 2
    assert masodik.total == len(hosszu) * 100 * 2

def test_the_process_is_reused_between_sentences(fake_piper, tmp_path):
    speaker = speaker_with_fake_piper(fake_piper, tmp_path)

    try:
        speaker.speak("Egy.")
        first = speaker._process
        speaker.speak("Kettő.")

        assert speaker._process is first
    finally:
        speaker.close()

def test_a_multiple_answer_stays_one_utterance(fake_piper, tmp_path):
    speaker = speaker_with_fake_piper(fake_piper, tmp_path)

    try:
        assert speaker.speak("Első sor\nmásodik sor") is True
    finally:
        speaker.close()

    assert RecordingSink.instances[0].total == len("Első sor második sor") * 100 * 2
    assert len(RecordingSink.instances) == 1

def test_empty_text_never_starts_a_process(fake_piper, tmp_path):
    speaker = speaker_with_fake_piper(fake_piper, tmp_path)

    try:
        assert speaker.speak("   \n  ") is False
        assert speaker.is_running is False
        assert RecordingSink.instances == []
    finally:
        speaker.close()

def test_a_crashed_process_is_replaced_on_the_next_sentence(fake_piper, tmp_path):
    speaker = speaker_with_fake_piper(fake_piper, tmp_path)

    try:
        speaker.speak("Egy.")
        first = speaker._process

        assert speaker.speak("OSSZEOMLAS") is False
        assert speaker.speak("Kettő") is True

        assert speaker._process is not first
        assert speaker.is_running is True
    finally:
        speaker.close()

def test_close_stops_the_process(fake_piper, tmp_path):
    speaker = speaker_with_fake_piper(fake_piper, tmp_path)
    speaker.speak("Egy.")

    speaker.close()

    assert speaker.is_running is False
    assert speaker._process is None

def test_speaking_after_close_starts_a_new_process(fake_piper, tmp_path):
    speaker = speaker_with_fake_piper(fake_piper, tmp_path)

    try:
        speaker.speak("Egy.")
        speaker.close()

        assert speaker.speak("Kettő.") is True

    finally:
        speaker.close()

def test_the_argv_asks_for_raw_output_and_names_the_voice(tmp_path):
    speaker = PiperSpeaker(
        voice = "hu_HU-imre-medium",
        data_dir = tmp_path,
        sample_rate = SAMPLE_RATE,
        length_scale = 1.1,
        volume = 0.8,
    )
    argv = speaker.argv()

    assert "--output-raw" in argv
    assert argv[argv.index("--model") + 1] == "hu_HU-imre-medium"
    assert argv[argv.index("--data-dir") + 1] == str(tmp_path)
    assert argv[argv.index("--length-scale") + 1] == "1.1"
    assert argv[argv.index("--volume") + 1] == "0.8"

def test_the_default_argv_leaves_out_the_optional_flags(tmp_path):
    argv = PiperSpeaker(
        voice = "hu_HU-imre-medium", data_dir = tmp_path, sample_rate = SAMPLE_RATE
    ).argv()

    assert "--length-scale" not in argv
    assert "--volume" not in argv

def test_the_child_process_is_forced_to_utf8():
    assert CHILD_ENV_OVERRIDES["PYTHONIOENCODING"] == "utf-8"

def test_disabled_piper_builds_no_speaker():
    assert build_speaker(AiSettings(piper_enabled = False)) is None

def test_a_missing_voice_disables_speaking_instead_of_crashing(tmp_path):
    settigns = AiSettings(
        piper_enabled = True,
        piper_voice = "hu_HU-imre-medium",
        piper_data_dir = str(tmp_path),
    )

    assert build_speaker(settigns) is None
import numpy as np
import pytest

from one_ai.audio.constants import FRAME_SAMPLES, SAMPLE_RATE, VAD_FRAME_SAMPLES
from one_ai.stt.vad import SilenceDetector
from tests.helpers import FakeVad, silent_frame, speech_frame

SILENCE_LIMIT_SAMPLES = 10_880

def build_detector(silence_duration_sec: float = 0.68) -> SilenceDetector:
    return SilenceDetector(
        threshold = 0.5,
        silence_duration_sec = silence_duration_sec,
        vad = FakeVad(),
    )

def test_mic_frame_divides_into_whole_vad_frames():
    assert FRAME_SAMPLES % VAD_FRAME_SAMPLES == 0

def test_silence_limit_is_exactly_068_seconds():
    detector = build_detector()

    assert detector.silence_limit_samples == SILENCE_LIMIT_SAMPLES
    assert detector.silence_limit_samples / SAMPLE_RATE == pytest.approx(0.68)
    assert detector.silence_limit_samples % VAD_FRAME_SAMPLES == 0

def test_silence_before_speech_does_not_count():
    detector = build_detector()

    state = None
    for _ in range(50):
        state = detector.process(silent_frame(FRAME_SAMPLES))

    assert state.speech_started is False
    assert state.silence_reached is False
    assert state.silence_sec == 0.0

def test_triggers_at_exactly_068_seconds_not_later():
    detector = build_detector()
    detector.process(speech_frame(FRAME_SAMPLES))

    states = [detector.process(silent_frame(FRAME_SAMPLES)) for _ in range(9)]

    assert all(state.silence_reached is False for state in states[:8])
    assert states[7].silence_sec == pytest.approx(0.64)

    assert states[8].silence_reached is True
    assert states[8].silence_sec == pytest.approx(0.68)

def test_reset_clears_state_and_vad():
    fake_vad = FakeVad()
    detector = SilenceDetector(silence_duration_sec = 0.68, vad = fake_vad)

    detector.process(speech_frame(FRAME_SAMPLES))
    detector.reset()

    assert detector.speech_started is False
    assert detector.silence_sec == 0.0
    assert fake_vad.reset_calls == 1

def test_rejects_misaligned_frame():
    detector = build_detector()

    with pytest.raises(ValueError):
        detector.process(silent_frame(1000))

def test_rejects_empty_frame():
    detector = build_detector()

    with pytest.raises(ValueError):
        detector.process(np.zeros(0, dtype = np.int16))
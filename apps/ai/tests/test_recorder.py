import numpy as np
import pytest

from one_ai.audio.constants import FRAME_SAMPLES, SAMPLE_RATE
from one_ai.stt.recorder import (
    END_REASON_CANCELLED,
    END_REASON_MAX_DURATION,
    END_REASON_NO_AUDIO,
    END_REASON_NO_SPEECH,
    END_REASON_SILENCE,
    UtteranceRecorder,
)
from one_ai.stt.vad import SilenceDetector
from tests.helpers import FakeVad, silent_frame, speech_frame

def build_recorder(max_utterance_sec = 15.0, speech_start_timeout_sec = 4.0) -> UtteranceRecorder:
    return UtteranceRecorder(
        silence_detector = SilenceDetector(silence_duration_sec = 0.68, vad = FakeVad()),
        max_utterance_sec = max_utterance_sec,
        speech_start_timeout_sec = speech_start_timeout_sec,
    )

def frame_reader(frames):
    iterator = iter(frames)

    def read():
        return next(iterator, None)

    return read

def test_stops_on_silence_and_keeps_all_audio():
    frames = [speech_frame(FRAME_SAMPLES)] * 5 + [silent_frame(FRAME_SAMPLES)] * 20
    recorder = build_recorder()

    utterance = recorder.record(frame_reader(frames))

    assert utterance.end_reason == END_REASON_SILENCE
    assert utterance.has_speech is True
    assert utterance.audio.size == 14 * FRAME_SAMPLES
    assert utterance.duration_sec == pytest.approx(14 * FRAME_SAMPLES / SAMPLE_RATE)

def test_preroll_is_prepended():
    preroll = speech_frame(FRAME_SAMPLES * 2)
    frames = [speech_frame(FRAME_SAMPLES)] + [silent_frame(FRAME_SAMPLES)] * 20
    recorder = build_recorder()

    utterance = recorder.record(frame_reader(frames), preroll = preroll)

    np.testing.assert_array_equal(utterance.audio[:preroll.size], preroll)

def test_gives_up_when_user_never_speaks():
    frames = [silent_frame(FRAME_SAMPLES)] * 200
    recorder = build_recorder(speech_start_timeout_sec = 1.0)

    utterance = recorder.record(frame_reader(frames))

    assert utterance.end_reason == END_REASON_NO_SPEECH
    assert utterance.has_speech is False
    assert utterance.duration_sec == pytest.approx(1.04, abs = 0.09)

def test_stops_at_max_duration():
    frames = [speech_frame(FRAME_SAMPLES)] * 500
    recorder = build_recorder(max_utterance_sec = 2.0)

    utterance = recorder.record(frame_reader(frames))

    assert utterance.end_reason == END_REASON_MAX_DURATION
    assert utterance.duration_sec == pytest.approx(2.0, abs = 0.09)


def test_stops_when_audio_source_dries_up():
    recorder = build_recorder()

    utterance = recorder.record(frame_reader([speech_frame(FRAME_SAMPLES)]))

    assert utterance.end_reason == END_REASON_NO_AUDIO

def test_can_be_cancelled():
    frames = [speech_frame(FRAME_SAMPLES)] * 100
    recorder = build_recorder()

    utterance = recorder.record(frame_reader(frames), should_stop = lambda: True)

    assert utterance.end_reason == END_REASON_CANCELLED
    assert utterance.audio.size == 0

def test_resets_detector_between_recordings():
    recorder = build_recorder()
    frames = [speech_frame(FRAME_SAMPLES)] * 3 + [silent_frame(FRAME_SAMPLES)] * 20

    first = recorder.record(frame_reader(frames))
    second = recorder.record(frame_reader(frames))

    assert first.end_reason == END_REASON_SILENCE
    assert second.end_reason == END_REASON_SILENCE
    assert first.audio.size == second.audio.size
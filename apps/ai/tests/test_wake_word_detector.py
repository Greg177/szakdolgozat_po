import numpy as np
import pytest

from one_ai.audio.constants import FRAME_SAMPLES
from one_ai.wakeword.detector import WakeWordDetector
from tests.helpers import FakeOpenWakeWordModel

def build_detector(scores, threshold = 0.5, patience = 1, rearm_sec = 2.0):
    fake = FakeOpenWakeWordModel(scores = scores)
    detector = WakeWordDetector(
        threshold = threshold,
        patience = patience,
        rearm_sec = rearm_sec,
        open_wake_word_model = fake,
    )
    return detector, fake

def frame():
    return np.zeros(FRAME_SAMPLES, dtype = np.int16)

def test_below_threshold_is_not_a_detection():
    detector, _ = build_detector([0.1, 0.4, 0.49])

    assert all(detector.process(frame()) is None for _ in range(3))

def test_score_at_threshold_triggers():
    detector, _ = build_detector([0.5])

    detection = detector.process(frame())

    assert detection is not None
    assert detection.score == pytest.approx(0.5)
    assert detection.model_name == "one"

def test_rearm_window_supresses_repeat_detections():
    detector, _ = build_detector([0.9, 0.95, 0.99], rearm_sec = 60.0)

    assert detector.process(frame()) is not None
    assert detector.process(frame()) is None
    assert detector.process(frame()) is None

def test_detection_resets_underlying_model():
    detector, fake = build_detector([0.9])

    detector.process(frame())

    assert fake.reset_calls == 1

def test_patience_requires_consecutive_frames():
    detector, _ = build_detector([0.9, 0.1, 0.9, 0.9], patience = 2)

    assert detector.process(frame()) is None
    assert detector.process(frame()) is None
    assert detector.process(frame()) is None
    assert detector.process(frame()) is not None

def test_unknown_pretrained_model_name_fails_fast():
    with pytest.raises(ValueError, match = "Ismeretlen ebresztoszo modell"):
        WakeWordDetector(model = "nincs_ilyen_model")